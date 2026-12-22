"""Bearer-token protection for the streamable-HTTP transport.

The MCP Python SDK treats the server as an OAuth 2.1 *resource server*: every
request must carry `Authorization: Bearer <token>`, and a `TokenVerifier`
decides whether the token is valid. This module ships a static-token verifier
(one shared secret from MCP_AUTH_TOKEN, compared in constant time) for
private deployments. To accept tokens from an identity provider such as
Microsoft Entra ID, replace `verify_token` with JWT validation against the
provider's signing keys; the SDK wiring stays the same.
"""

from __future__ import annotations

import hmac
import os

from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings

SCOPE = "kb.read"


class StaticTokenVerifier:
    def __init__(self, token: str, scopes: list[str] | None = None):
        if not token or len(token) < 16:
            raise ValueError("MCP_AUTH_TOKEN must be at least 16 characters")
        self._token = token
        self._scopes = scopes or [SCOPE]

    @classmethod
    def from_env(cls) -> StaticTokenVerifier:
        return cls(os.environ.get("MCP_AUTH_TOKEN", ""))

    async def verify_token(self, token: str) -> AccessToken | None:
        if hmac.compare_digest(token.encode(), self._token.encode()):
            return AccessToken(token=token, client_id="static-token-client", scopes=self._scopes)
        return None


def auth_settings(host: str, port: int) -> AuthSettings:
    base = f"http://{host}:{port}"
    return AuthSettings(
        issuer_url=os.getenv("MCP_AUTH_ISSUER", base),
        resource_server_url=os.getenv("MCP_RESOURCE_URL", base),
        required_scopes=[SCOPE],
        validate_token_resource=False,  # a static token has no audience to check
    )
