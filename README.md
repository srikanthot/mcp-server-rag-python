# MCP Server for RAG (Python)

> A multi-agent RAG backend **exposed over the Model Context Protocol (MCP)**, so any MCP host — Claude Desktop, IDE agents, custom orchestrators — can call your knowledge base as first-class tools.

![status](https://img.shields.io/badge/status-active%20build-orange) ![protocol](https://img.shields.io/badge/protocol-MCP-6E56CF) ![python](https://img.shields.io/badge/python-3.11-blue) ![license](https://img.shields.io/badge/license-MIT-lightgrey)


---

## Why this exists

MCP became the de-facto standard for connecting agents to tools. This repo turns a production RAG system into an MCP server, so an agent can `search_knowledge_base` and `get_document` the same way it calls any other tool — no bespoke integration.

## Architecture

```mermaid
flowchart LR
    HOST[MCP host<br/>Claude Desktop · IDE agent] -->|MCP: stdio / streamable-HTTP| SRV[MANGOS MCP Server]
    SRV --> T1[tool: search_knowledge_base]
    SRV --> T2[tool: get_document]
    T1 --> RAG[Agent-pattern RAG<br/>hybrid search · Azure OpenAI]
    T2 --> RAG
    RAG --> IDX[(Azure AI Search)]
```

## Status
- **Implemented:** agent-pattern RAG backend (FastAPI + Next.js UI), hybrid search, query rewriting, streaming, citations.
- **Headline addition (this repo's focus):** the MCP server layer — `search_knowledge_base` + `get_document` tools over stdio and streamable-HTTP, with OAuth 2.1 on the remote transport.

## Quickstart
```bash
cp .env.example .env
pip install -r backend/requirements.txt
# run the MCP server (stdio) and register it in your MCP host
python -m mcp_server
```

## Roadmap
- Tool schemas + resource endpoints; OAuth 2.1 for remote transport.
- Agent-trajectory eval (tool-call correctness).
- Publish to an MCP registry.

---
