"""MANGOS MCP Server — exposes RAG retrieval as Model Context Protocol tools.

Any MCP host (Claude Desktop, IDE agents, custom orchestrators) can call these
tools. Run locally:

    pip install -r requirements.txt
    python -m mcp_server.server        # stdio transport

See USAGE.md to register it in Claude Desktop.
"""
from __future__ import annotations
from mcp.server.fastmcp import FastMCP
from mcp_server.retrieval import Retriever

mcp = FastMCP("mangos-rag")
_retriever = Retriever.from_data_dir()


@mcp.tool()
def search_knowledge_base(query: str, top_k: int = 3) -> list[dict]:
    """Search the knowledge base; returns the most relevant passages with
    a citation (doc_id, title, source) and a relevance score."""
    return _retriever.search(query, top_k=top_k)


@mcp.tool()
def get_document(doc_id: str) -> dict:
    """Return the full text and metadata for a document id."""
    return _retriever.get(doc_id)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
