# Using the MCP server

## stdio (desktop assistants and IDE agents)

```bash
pip install -e .
python -m mcp_server            # waits for an MCP host on stdin/stdout
```

Register it with your MCP host. For VS Code (`.vscode/mcp.json`):

```json
{
  "servers": {
    "manuals-rag": {
      "type": "stdio",
      "command": "python",
      "args": ["-m", "mcp_server"],
      "cwd": "${workspaceFolder}"
    }
  }
}
```

Other hosts use the same command and arguments in their own configuration file.

## Streamable HTTP (shared or remote use)

```bash
export MCP_AUTH_TOKEN=$(python -c "import secrets; print(secrets.token_urlsafe(32))")
python -m mcp_server --transport http --port 8765     # endpoint: http://localhost:8765/mcp
```

Clients must send `Authorization: Bearer $MCP_AUTH_TOKEN`; requests without it get `401`.

## Inspect it

```bash
npx @modelcontextprotocol/inspector python -m mcp_server
```

## Tools

| Tool | Arguments | Returns |
|---|---|---|
| `search_knowledge_base` | `query`, `top_k=3`, `doc_id=None` | passages with source, score and snippet |
| `get_document` | `passage_id` | full passage text and metadata |
| `list_documents` | none | documents and passage counts |
| `ask_manuals` | `question` | grounded answer, citations, safety notice, escalation flag (only when `RAG_API_URL` is set) |

Resources: `kb://documents`, `kb://passages/{passage_id}`. Prompt: `cite_from_manuals(question)`.
