"""MCP server exposing a RAG knowledge base as tools, resources and a prompt.

Tools
    search_knowledge_base(query, top_k=3, doc_id=None)  ranked passages with sources
    get_document(passage_id)                             full passage text and metadata
    list_documents()                                     documents in the knowledge base
    ask_manuals(question)                                grounded answer from a RAG chat API
                                                         (only when RAG_API_URL is set)
Resources
    kb://documents                                       document list (JSON)
    kb://passages/{passage_id}                           one passage (JSON)
Prompt
    cite_from_manuals(question)                          instructs the host model to search
                                                         first and cite every claim

Transports
    python -m mcp_server                                 stdio (desktop and IDE hosts)
    python -m mcp_server --transport http --port 8765    streamable HTTP at /mcp,
                                                         bearer-token protected when
                                                         MCP_AUTH_TOKEN is set
"""

from __future__ import annotations

import argparse
import json
import logging
import os

import requests
from mcp.server.fastmcp import FastMCP

from mcp_server.auth import StaticTokenVerifier, auth_settings
from mcp_server.retrieval import make_retriever

log = logging.getLogger("mcp_server")


def build_server(host: str = "127.0.0.1", port: int = 8765, require_auth: bool = False) -> FastMCP:
    retriever = make_retriever()
    rag_api = os.getenv("RAG_API_URL", "")
    auth_kwargs = {}
    if require_auth:
        auth_kwargs = {"token_verifier": StaticTokenVerifier.from_env(), "auth": auth_settings(host, port)}

    mcp = FastMCP(
        "manuals-rag",
        instructions="Search utility equipment manuals and cite the returned sources. Do not answer from memory.",
        host=host,
        port=port,
        **auth_kwargs,
    )

    @mcp.tool()
    def search_knowledge_base(query: str, top_k: int = 3, doc_id: str | None = None) -> list[dict]:
        """Search the manuals. Returns passages with a source (document, page), a
        relevance score and a snippet. Use doc_id (e.g. "CE-DT-100") to restrict
        the search to one document."""
        if not query.strip():
            return []
        return retriever.search(query, top_k=top_k, doc_filter=doc_id)

    @mcp.tool()
    def get_document(passage_id: str) -> dict:
        """Return the full text and metadata of a passage returned by search_knowledge_base."""
        doc = retriever.get(passage_id)
        return doc if doc is not None else {"error": f"passage '{passage_id}' not found"}

    @mcp.tool()
    def list_documents() -> list[dict]:
        """List the documents in the knowledge base with their passage counts."""
        return retriever.list_documents()

    if rag_api:

        @mcp.tool()
        def ask_manuals(question: str) -> dict:
            """Ask the RAG service for a grounded answer with citations, safety
            notices and an escalation flag. It declines when the manuals do not
            contain the answer."""
            r = requests.post(rag_api, json={"question": question}, timeout=60)
            r.raise_for_status()
            body = r.json()
            return {k: body.get(k) for k in ("answer", "citations", "abstained", "escalate", "safety_notice")}

    @mcp.resource("kb://documents", mime_type="application/json")
    def documents_resource() -> str:
        return json.dumps(retriever.list_documents())

    @mcp.resource("kb://passages/{passage_id}", mime_type="application/json")
    def passage_resource(passage_id: str) -> str:
        return json.dumps(retriever.get(passage_id) or {"error": "not found"})

    @mcp.prompt()
    def cite_from_manuals(question: str) -> str:
        """Prompt template: search first, answer only from results, cite sources."""
        return (
            f"Question: {question}\n\n"
            "1. Call search_knowledge_base with the key terms of the question.\n"
            "2. Answer only from the returned passages and cite each claim as (source).\n"
            "3. Repeat any WARNING text from the passages.\n"
            "4. If nothing relevant is returned, say the manuals do not cover it."
        )

    return mcp


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="mcp_server", description="RAG knowledge base over MCP")
    ap.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args(argv)
    if args.transport == "stdio":
        build_server().run("stdio")
    else:
        require_auth = bool(os.getenv("MCP_AUTH_TOKEN"))
        if not require_auth:
            log.warning("MCP_AUTH_TOKEN is not set: the HTTP endpoint is unauthenticated (local use only)")
        build_server(args.host, args.port, require_auth).run("streamable-http")


if __name__ == "__main__":
    main()
