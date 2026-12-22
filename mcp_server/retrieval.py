"""Retrieval backends behind the MCP tools.

* `Retriever`            TF-IDF over a JSON knowledge base, no external services
                         (default; the shipped knowledge base is passages from the
                         fictional Contoso Energy equipment manuals)
* `AzureSearchRetriever` Azure AI Search (keyword + semantic ranker) when
                         AZURE_SEARCH_ENDPOINT and AZURE_SEARCH_INDEX are set

Both return the same result shape, so the tools do not change.
"""

from __future__ import annotations

import json
import math
import os
import re
from collections import Counter
from pathlib import Path

_TOKEN = re.compile(r"[a-z0-9]+(?:[./-][a-z0-9]+)*")  # keeps "51p", "12.47", "lbs-2"
_STOP = set("a an the of to and or is are was were be in on at for with what which how do does i".split())
DEFAULT_KB = Path(__file__).parent / "data" / "knowledge.json"


def _tok(text: str) -> list[str]:
    return [t for t in _TOKEN.findall(text.lower()) if t not in _STOP]


def _result(doc: dict, score: float) -> dict:
    return {
        "doc_id": doc["id"],
        "title": doc.get("title", ""),
        "source": doc.get("source", ""),
        "score": round(score, 4),
        "snippet": doc.get("text", "")[:400],
    }


class Retriever:
    def __init__(self, docs: list[dict]):
        if not docs:
            raise ValueError("knowledge base is empty")
        self.docs = docs
        self._df: Counter = Counter()
        self._tf: list[Counter] = []
        for d in docs:
            tf = Counter(_tok(f"{d.get('title', '')} {d.get('text', '')}"))
            self._tf.append(tf)
            self._df.update(tf.keys())
        self.n = len(docs)
        self._vecs = [self._vec(tf) for tf in self._tf]
        self._norms = [math.sqrt(sum(v * v for v in vec.values())) or 1.0 for vec in self._vecs]

    def _idf(self, w: str) -> float:
        return math.log((self.n + 1) / (self._df.get(w, 0) + 1)) + 1.0

    def _vec(self, tf: Counter) -> dict[str, float]:
        return {w: (1 + math.log(c)) * self._idf(w) for w, c in tf.items()}

    def search(self, query: str, top_k: int = 3, doc_filter: str | None = None) -> list[dict]:
        q = self._vec(Counter(_tok(query)))
        if not q:
            return []
        qn = math.sqrt(sum(v * v for v in q.values()))
        scored = []
        for d, vec, norm in zip(self.docs, self._vecs, self._norms, strict=True):
            if doc_filter and d.get("doc_id") != doc_filter:
                continue
            s = sum(q[w] * vec.get(w, 0.0) for w in q) / (qn * norm)
            if s > 0:
                scored.append((s, d))
        scored.sort(key=lambda x: -x[0])
        return [_result(d, s) for s, d in scored[: max(1, min(top_k, 20))]]

    def get(self, doc_id: str) -> dict | None:
        return next((d for d in self.docs if d["id"] == doc_id), None)

    def list_documents(self) -> list[dict]:
        seen: dict[str, dict] = {}
        for d in self.docs:
            key = d.get("doc_id", d["id"])
            seen.setdefault(key, {"doc_id": key, "source": d.get("source", "").split(",")[0], "passages": 0})
            seen[key]["passages"] += 1
        return list(seen.values())

    @classmethod
    def from_path(cls, path: str | Path | None = None) -> Retriever:
        p = Path(path or os.getenv("KB_PATH") or DEFAULT_KB)
        return cls(json.loads(p.read_text(encoding="utf-8")))


class AzureSearchRetriever:
    """Keyword + semantic ranker query against an existing Azure AI Search index.

    Field names are configurable because indexes differ; defaults match the
    technical-manuals RAG index (chunk_id, content, doc_title, section, doc_id).
    """

    def __init__(self):
        from azure.core.credentials import AzureKeyCredential
        from azure.identity import DefaultAzureCredential
        from azure.search.documents import SearchClient

        key = os.getenv("AZURE_SEARCH_API_KEY", "")
        cred = AzureKeyCredential(key) if key else DefaultAzureCredential()
        self.client = SearchClient(os.environ["AZURE_SEARCH_ENDPOINT"], os.environ["AZURE_SEARCH_INDEX"], cred)
        self.f_id = os.getenv("KB_FIELD_ID", "chunk_id")
        self.f_text = os.getenv("KB_FIELD_TEXT", "content")
        self.f_title = os.getenv("KB_FIELD_TITLE", "section")
        self.f_doc = os.getenv("KB_FIELD_DOC", "doc_id")
        self.semantic = os.getenv("AZURE_SEARCH_SEMANTIC_CONFIG", "")

    def _map(self, r: dict) -> dict:
        return {
            "id": r[self.f_id],
            "title": r.get(self.f_title, ""),
            "source": r.get(self.f_doc, ""),
            "doc_id": r.get(self.f_doc, ""),
            "text": r.get(self.f_text, ""),
        }

    def search(self, query: str, top_k: int = 3, doc_filter: str | None = None) -> list[dict]:
        kwargs = {"query_type": "semantic", "semantic_configuration_name": self.semantic} if self.semantic else {}
        flt = f"{self.f_doc} eq '{doc_filter.replace(chr(39), '')}'" if doc_filter else None
        out = []
        for r in self.client.search(search_text=query, top=max(1, min(top_k, 20)), filter=flt, **kwargs):
            score = r.get("@search.reranker_score") or r.get("@search.score", 0.0)
            out.append(_result(self._map(r), float(score)))
        return out

    def get(self, doc_id: str) -> dict | None:
        try:
            return self._map(self.client.get_document(key=doc_id))
        except Exception:
            return None

    def list_documents(self) -> list[dict]:
        facets = self.client.search(search_text="*", facets=[self.f_doc], top=0).get_facets() or {}
        return [{"doc_id": f["value"], "passages": f["count"]} for f in facets.get(self.f_doc, [])]


def make_retriever():
    if os.getenv("AZURE_SEARCH_ENDPOINT") and os.getenv("AZURE_SEARCH_INDEX"):
        return AzureSearchRetriever()
    return Retriever.from_path()
