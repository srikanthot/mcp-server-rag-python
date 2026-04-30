"""Lightweight, dependency-free TF-IDF retriever.

This is the retrieval backend the MCP tools call. It runs with zero external
services so the server is instantly demoable. For production, swap `Retriever`
for an Azure AI Search / OpenSearch client — the tool interface stays identical.
"""
from __future__ import annotations
import json, math, re
from pathlib import Path
from collections import Counter

_WORD = re.compile(r"[a-z0-9]+")


def _tok(text: str) -> list[str]:
    return _WORD.findall(text.lower())


class Retriever:
    def __init__(self, docs: list[dict]):
        self.docs = docs
        self._df: Counter = Counter()
        self._tf: list[Counter] = []
        for d in docs:
            toks = _tok(f"{d.get('title','')} {d.get('text','')}")
            tf = Counter(toks)
            self._tf.append(tf)
            for w in set(toks):
                self._df[w] += 1
        self.n = max(len(docs), 1)

    def _idf(self, w: str) -> float:
        return math.log((self.n + 1) / (self._df.get(w, 0) + 1)) + 1.0

    def _vec(self, tf: Counter) -> dict:
        return {w: (1 + math.log(c)) * self._idf(w) for w, c in tf.items()}

    def search(self, query: str, top_k: int = 3) -> list[dict]:
        q = self._vec(Counter(_tok(query)))
        qn = math.sqrt(sum(v * v for v in q.values())) or 1.0
        out = []
        for d, tf in zip(self.docs, self._tf):
            dv = self._vec(tf)
            dn = math.sqrt(sum(v * v for v in dv.values())) or 1.0
            dot = sum(q[w] * dv.get(w, 0.0) for w in q)
            out.append((dot / (qn * dn), d))
        out.sort(key=lambda x: -x[0])
        return [
            {
                "doc_id": d["id"],
                "title": d.get("title", ""),
                "source": d.get("source", ""),
                "score": round(s, 4),
                "snippet": d.get("text", "")[:300],
            }
            for s, d in out[:top_k]
            if s > 0
        ]

    def get(self, doc_id: str) -> dict:
        for d in self.docs:
            if d["id"] == doc_id:
                return d
        return {"error": f"document '{doc_id}' not found"}

    @classmethod
    def from_data_dir(cls, path: str | None = None) -> "Retriever":
        p = Path(path or Path(__file__).parent / "data" / "knowledge.json")
        return cls(json.loads(p.read_text(encoding="utf-8")))
