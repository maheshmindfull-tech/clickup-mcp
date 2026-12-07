"""Input validation helpers before executing ClickUp API calls."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote

from utils.errors import InvalidInputError

PRIORITY_MAP = {"urgent": 1, "high": 2, "normal": 3, "low": 4}


def require_non_empty(value: Any, field_name: str) -> str:
    if value is None or isinstance(value, bool):
        raise InvalidInputError(f"'{field_name}' is required and cannot be empty.")
    cleaned = str(value).strip()
    if not cleaned:
        raise InvalidInputError(f"'{field_name}' is required and cannot be empty.")
    return cleaned


def quote_id(value: Any, field_name: str) -> str:
    """Validate a resource ID is non-empty and URL-encode it for path interpolation."""
    return quote(require_non_empty(value, field_name), safe="")


def normalize_priority(priority: str | int | None) -> int | None:
    if priority is None or priority == "":
        return None
    if isinstance(priority, bool):
        raise InvalidInputError("Invalid priority boolean. Expected urgent, high, normal, or low (or 1..4).")
    if isinstance(priority, int):
        if priority in (1, 2, 3, 4):
            return priority
        raise InvalidInputError(f"Invalid priority integer '{priority}'. Expected 1..4.")
    cleaned = str(priority).strip().lower()
    if cleaned in PRIORITY_MAP:
        return PRIORITY_MAP[cleaned]
    if cleaned.isdigit() and int(cleaned) in (1, 2, 3, 4):
        return int(cleaned)
    raise InvalidInputError(f"Invalid priority '{priority}'. Expected urgent, high, normal, or low.")


def parse_date_to_ms(value: str | int | None) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise InvalidInputError("Invalid date boolean. Expected YYYY-MM-DD, ISO-8601, or epoch milliseconds.")
    if isinstance(value, int):
        return value * 1000 if abs(value) < 10_000_000_000 else value
    raw = str(value).strip()
    if raw.lstrip("-").isdigit() and raw not in ("", "-"):
        num = int(raw)
        return num * 1000 if abs(num) < 10_000_000_000 else num
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return int(dt.timestamp() * 1000)
    except ValueError as exc:
        raise InvalidInputError(f"Invalid ISO date '{value}'. Expected YYYY-MM-DD or ISO-8601.") from exc


def _matches_json_type(value: Any, expected_type: str) -> bool:
    if expected_type == "string":
        return isinstance(value, str)
    if expected_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected_type == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected_type == "boolean":
        return isinstance(value, bool)
    if expected_type == "array":
        return isinstance(value, list)
    if expected_type == "object":
        return isinstance(value, dict)
    return True


def validate_tool_arguments(arguments: Any, schema: dict[str, Any]) -> dict[str, Any]:
    """Validate MCP tool call arguments against the tool's JSON inputSchema."""
    if arguments is None:
        args: dict[str, Any] = {}
    elif isinstance(arguments, dict):
        args = arguments
    else:
        raise InvalidInputError("Tool 'arguments' must be a JSON object.")

    props = schema.get("properties") or {}
    unknown = set(args.keys()) - set(props.keys())
    if unknown:
        raise InvalidInputError(f"Unknown argument(s): {', '.join(sorted(unknown))}.")

    for req in schema.get("required") or []:
        if req not in args or args[req] is None:
            raise InvalidInputError(f"Missing required argument '{req}'.")

    for key, val in args.items():
        if val is None:
            continue
        prop_schema = props.get(key) or {}
        expected_type = prop_schema.get("type")
        if isinstance(expected_type, str) and not _matches_json_type(val, expected_type):
            raise InvalidInputError(f"Argument '{key}' must be of type '{expected_type}'.")
        elif isinstance(expected_type, list) and not any(_matches_json_type(val, t) for t in expected_type):
            raise InvalidInputError(f"Argument '{key}' must match one of types {expected_type}.")
        if expected_type == "array" and "items" in prop_schema:
            item_type = prop_schema["items"].get("type")
            if item_type and any(not _matches_json_type(item, item_type) for item in val):
                raise InvalidInputError(f"All items in '{key}' must be of type '{item_type}'.")

    return args
