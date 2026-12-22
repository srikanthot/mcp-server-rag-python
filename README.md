# MCP Server for RAG

[![ci](https://github.com/srikanthot/mcp-server-rag-python/actions/workflows/ci.yml/badge.svg)](https://github.com/srikanthot/mcp-server-rag-python/actions/workflows/ci.yml)
![protocol](https://img.shields.io/badge/protocol-MCP-6E56CF) ![python](https://img.shields.io/badge/python-3.10%2B-blue) ![license](https://img.shields.io/badge/license-MIT-lightgrey)

A [Model Context Protocol](https://modelcontextprotocol.io) server that exposes a RAG knowledge base to any MCP host (desktop assistants, IDE agents, custom orchestrators) as **tools, resources and a prompt**. The host's model can search the manuals, open a passage, list documents, or ask a grounded RAG service, the same way it calls any other tool.

```mermaid
flowchart LR
    HOST[MCP host<br/>desktop assistant · IDE agent · orchestrator] -->|stdio or streamable HTTP + bearer token| SRV[manuals-rag MCP server]
    SRV --> T1[search_knowledge_base]
    SRV --> T2[get_document]
    SRV --> T3[list_documents]
    SRV --> T4[ask_manuals]
    SRV --> R[resources: kb://documents, kb://passages/id]
    SRV --> P[prompt: cite_from_manuals]
    T1 & T2 & T3 --> KB{Retriever}
    KB -->|default| LOCAL[TF-IDF over bundled passages]
    KB -->|AZURE_SEARCH_*| AS[(Azure AI Search<br/>+ semantic ranker)]
    T4 --> API[RAG chat API<br/>grounded answer, citations, safety, escalation]
```

## Tools, resources, prompt

| Kind | Name | What it does |
|---|---|---|
| Tool | `search_knowledge_base(query, top_k=3, doc_id=None)` | Ranked passages with source (document, page), score and snippet; optionally limited to one document |
| Tool | `get_document(passage_id)` | Full passage text and metadata |
| Tool | `list_documents()` | Documents and passage counts |
| Tool | `ask_manuals(question)` | Calls a RAG chat API (`RAG_API_URL`) and returns its grounded answer, citations, safety notice and escalation flag; registered only when the URL is set |
| Resource | `kb://documents`, `kb://passages/{passage_id}` | Same data as read-only resources |
| Prompt | `cite_from_manuals(question)` | Tells the host model to search first, answer only from results, cite every claim and repeat warnings |

The bundled knowledge base is 45 passages from the fictional Contoso Energy equipment manuals used across this portfolio (fuse tables, relay settings, procedures, diagram labels). Point `KB_PATH` at your own JSON, or set `AZURE_SEARCH_ENDPOINT` and `AZURE_SEARCH_INDEX` to search an existing index (field names are configurable). `ask_manuals` is designed to front the [technical-manuals RAG service](https://github.com/srikanthot/agentic-rag-fastapi-azure-openai).

## Transports and auth

* **stdio** (default): `python -m mcp_server`, for hosts that launch the server as a subprocess.
* **Streamable HTTP**: `python -m mcp_server --transport http --port 8765`, endpoint `/mcp`. With `MCP_AUTH_TOKEN` set, every request needs `Authorization: Bearer <token>` and gets `401` otherwise. The server uses the MCP SDK's resource-server hook (`TokenVerifier`); the shipped verifier checks one shared secret in constant time. Replacing it with JWT validation against Microsoft Entra ID (or another OAuth 2.1 provider) does not change the server code.

## Quick start

```bash
git clone https://github.com/srikanthot/mcp-server-rag-python.git
cd mcp-server-rag-python
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

python -m mcp_server                                   # stdio
npx @modelcontextprotocol/inspector python -m mcp_server   # try the tools in a browser
```

Host registration examples and HTTP usage are in [mcp_server/USAGE.md](mcp_server/USAGE.md). Docker: `docker build -t mcp-rag . && docker run -e MCP_AUTH_TOKEN=... -p 8765:8765 mcp-rag`.

## Tests

10 tests, run in CI on Python 3.11 and 3.12:
* tools, resources and prompt through an in-memory MCP client session
* a real stdio round trip (`python -m mcp_server` as a subprocess)
* `ask_manuals` against a stub RAG API
* the HTTP transport refusing requests without the bearer token and accepting them with it

## Project layout

```
mcp_server/
  server.py      tools, resources, prompt, transports
  retrieval.py   local TF-IDF and Azure AI Search retrievers
  auth.py        bearer-token verifier and auth settings for HTTP
  data/          bundled knowledge base
tests/           MCP session, stdio, HTTP auth tests
```

The full chat application this server was first built next to (FastAPI agent backend with query rewriting, Next.js UI) now lives in [rag-chatbot-nextjs-fastapi-azure](https://github.com/srikanthot/rag-chatbot-nextjs-fastapi-azure).

## License

MIT
