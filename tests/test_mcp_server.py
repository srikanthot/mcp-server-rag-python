"""MCP server: tools, resources and prompt over an in-memory session, and
bearer-token protection on the streamable-HTTP transport."""

import asyncio
import json

import pytest
from mcp.shared.memory import create_connected_server_and_client_session
from starlette.testclient import TestClient

from mcp_server.auth import StaticTokenVerifier
from mcp_server.retrieval import Retriever
from mcp_server.server import build_server

TOKEN = "test-token-0123456789"


def run(coro):
    return asyncio.run(coro)


async def _session_call(fn):
    server = build_server()
    async with create_connected_server_and_client_session(server._mcp_server) as client:
        return await fn(client)


def test_tools_are_listed():
    async def fn(c):
        return sorted(t.name for t in (await c.list_tools()).tools)

    assert run(_session_call(fn)) == ["get_document", "list_documents", "search_knowledge_base"]


def test_search_returns_cited_passages():
    async def fn(c):
        res = await c.call_tool("search_knowledge_base", {"query": "Bay-O-Net fuse 500 kVA", "top_k": 3})
        return json.loads(res.content[0].text)

    first = run(_session_call(fn))
    assert "C12 (40 A)" in first["snippet"] and first["source"].startswith("CE-DT-100")


def test_doc_filter_and_get_document():
    async def fn(c):
        hits = await c.call_tool("search_knowledge_base", {"query": "pickup setting", "doc_id": "CE-SR-210"})
        items = [json.loads(x.text) for x in hits.content]
        doc = await c.call_tool("get_document", {"passage_id": items[0]["doc_id"]})
        return items, json.loads(doc.content[0].text)

    items, doc = run(_session_call(fn))
    assert all(i["source"].startswith("CE-SR-210") for i in items)
    assert doc["doc_id"] == "CE-SR-210" and doc["text"]


def test_resources_and_prompt():
    async def fn(c):
        docs = await c.read_resource("kb://documents")
        prompt = await c.get_prompt("cite_from_manuals", {"question": "fuse for 750 kVA?"})
        return json.loads(docs.contents[0].text), prompt.messages[0].content.text

    docs, prompt = run(_session_call(fn))
    assert {d["doc_id"] for d in docs} == {"CE-DT-100", "CE-SR-210", "CE-FS-050"}
    assert "search_knowledge_base" in prompt


def test_ask_tool_only_with_rag_api(monkeypatch):
    monkeypatch.setenv("RAG_API_URL", "http://localhost:9/chat")

    async def fn(c):
        return [t.name for t in (await c.list_tools()).tools]

    assert "ask_manuals" in run(_session_call(fn))


def test_retriever_edge_cases():
    r = Retriever.from_path()
    assert r.search("") == [] and r.get("missing") is None
    with pytest.raises(ValueError):
        Retriever([])


def test_static_token_verifier():
    v = StaticTokenVerifier(TOKEN)
    assert run(v.verify_token(TOKEN)).scopes == ["kb.read"]
    assert run(v.verify_token("wrong")) is None
    with pytest.raises(ValueError):
        StaticTokenVerifier("short")


def test_http_transport_requires_bearer_token(monkeypatch):
    monkeypatch.setenv("MCP_AUTH_TOKEN", TOKEN)
    app = build_server(require_auth=True).streamable_http_app()
    init = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}},
    }
    headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    with TestClient(app, base_url="http://127.0.0.1:8765") as client:
        assert client.post("/mcp", json=init, headers=headers).status_code == 401
        ok = client.post("/mcp", json=init, headers={**headers, "Authorization": f"Bearer {TOKEN}"})
        assert ok.status_code == 200


def test_stdio_transport_end_to_end():
    """Spawn `python -m mcp_server` and talk to it over stdio like a real host."""
    import sys

    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def fn():
        params = StdioServerParameters(command=sys.executable, args=["-m", "mcp_server"])
        async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
            await session.initialize()
            res = await session.call_tool("search_knowledge_base", {"query": "51P pickup", "top_k": 1})
            return json.loads(res.content[0].text)

    hit = run(fn())
    assert "600 A primary" in hit["snippet"]


def test_ask_manuals_calls_the_rag_api(monkeypatch):
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.dumps(
                {
                    "answer": "Use C12 [1].",
                    "citations": [{"citation": "CE-DT-100 p.3"}],
                    "abstained": False,
                    "escalate": False,
                    "safety_notice": None,
                    "trace": {},
                }
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("RAG_API_URL", f"http://127.0.0.1:{srv.server_port}/chat")
    try:

        async def fn(c):
            res = await c.call_tool("ask_manuals", {"question": "fuse for 500 kVA?"})
            return json.loads(res.content[0].text)

        out = run(_session_call(fn))
        assert out["answer"] == "Use C12 [1]." and "trace" not in out
    finally:
        srv.shutdown()
