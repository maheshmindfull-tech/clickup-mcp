"""Structured error types for ClickUp API and MCP handling."""

from __future__ import annotations

from typing import Any


class ClickUpMCPError(Exception):
    """Base error for ClickUp MCP operations."""

    error_code = "CLICKUP_MCP_ERROR"

    def __init__(self, message: str, *, details: Any = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"ok": False, "error_code": self.error_code, "message": self.message}
        if self.details is not None:
            payload["details"] = self.details
        return payload


class InvalidInputError(ClickUpMCPError):
    error_code = "INVALID_INPUT"


class PermissionDeniedError(ClickUpMCPError):
    error_code = "PERMISSION_DENIED"


class RateLimitError(ClickUpMCPError):
    error_code = "RATE_LIMITED"


class NotFoundError(ClickUpMCPError):
    error_code = "NOT_FOUND"


class UpstreamAPIError(ClickUpMCPError):
    error_code = "CLICKUP_API_ERROR"
