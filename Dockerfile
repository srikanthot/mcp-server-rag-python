FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY mcp_server ./mcp_server
RUN pip install --no-cache-dir ".[azure]"
RUN useradd --create-home app && chown -R app /app
USER app
EXPOSE 8765
# MCP_AUTH_TOKEN must be provided at run time for the HTTP transport
CMD ["python", "-m", "mcp_server", "--transport", "http", "--host", "0.0.0.0", "--port", "8765"]
