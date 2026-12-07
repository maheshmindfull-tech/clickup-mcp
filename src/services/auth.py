"""Authentication helpers for incoming MCP requests."""

from __future__ import annotations

import hmac


class AuthError(Exception):
    """Raised when incoming Bearer authentication fails."""


def validate_bearer_token(
    auth_header: str | None,
    expected_token: str | None,
    *,
    allow_unauthenticated: bool = False,
) -> None:
    """Validate Authorization: Bearer <token> when MCP_AUTH_TOKEN is configured."""
    expected = (expected_token or "").strip()
    if not expected:
        if allow_unauthenticated:
            return
        raise AuthError("MCP_AUTH_TOKEN is not configured on the server.")
    if not auth_header:
        raise AuthError("Missing or invalid Authorization header (expected Bearer token).")
    scheme, sep, token = auth_header.strip().partition(" ")
    if not sep or scheme.lower() != "bearer" or not token.strip():
        raise AuthError("Missing or invalid Authorization header (expected Bearer token).")
    provided = token.strip()
    if not hmac.compare_digest(provided, expected):
        raise AuthError("Invalid MCP Bearer token.")
