# Using the MANGOS MCP Server

## Run locally
```bash
pip install -r requirements.txt
python -m mcp_server.server
```

## Register in Claude Desktop
Add to `claude_desktop_config.json`:
```json
{
  "mcpServers": {
    "mangos-rag": {
      "command": "python",
      "args": ["-m", "mcp_server.server"],
      "cwd": "/absolute/path/to/this/repo"
    }
  }
}
```
Restart Claude Desktop; the tools `search_knowledge_base` and `get_document`
become available to the model.

## Tools
| Tool | Args | Returns |
|---|---|---|
| `search_knowledge_base` | `query: str, top_k: int=3` | ranked passages with citations + score |
| `get_document` | `doc_id: str` | full document text + metadata |

## Production
Swap `mcp_server/retrieval.Retriever` for an Azure AI Search / OpenSearch client.
The tool signatures don't change — only the backend.
