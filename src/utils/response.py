"""Response normalization and formatting helpers."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

PRIORITY_LABELS = {1: "urgent", 2: "high", 3: "normal", 4: "low"}


def ms_to_iso(ms_value: str | int | None) -> str | None:
    if ms_value is None or ms_value == "":
        return None
    try:
        ms_int = int(ms_value)
        return datetime.fromtimestamp(ms_int / 1000.0, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError, OverflowError, OSError):
        return str(ms_value)


def format_priority(priority_obj: Any) -> str | None:
    if not isinstance(priority_obj, dict):
        return None
    label = priority_obj.get("priority")
    if label:
        return str(label).lower()
    pid = priority_obj.get("id")
    if pid is not None:
        try:
            return PRIORITY_LABELS.get(int(pid))
        except (TypeError, ValueError):
            return None
    return None


def prune_task(task: dict[str, Any]) -> dict[str, Any]:
    """Return a clean, compact task summary for MCP clients."""
    status_obj = task.get("status")
    status_name = status_obj.get("status") if isinstance(status_obj, dict) else status_obj
    list_obj = task.get("list") or {}
    folder_obj = task.get("folder") or {}
    space_obj = task.get("space") or {}
    return {
        "id": task.get("id"),
        "custom_id": task.get("custom_id"),
        "name": task.get("name"),
        "parent": task.get("parent"),
        "status": status_name,
        "priority": format_priority(task.get("priority")),
        "tags": [t.get("name") for t in (task.get("tags") or []) if isinstance(t, dict) and t.get("name")],
        "assignees": [
            {"id": a.get("id"), "username": a.get("username"), "email": a.get("email")}
            for a in (task.get("assignees") or [])
            if isinstance(a, dict)
        ],
        "start_date": ms_to_iso(task.get("start_date")),
        "due_date": ms_to_iso(task.get("due_date")),
        "time_estimate": task.get("time_estimate"),
        "time_spent": task.get("time_spent"),
        "date_created": ms_to_iso(task.get("date_created")),
        "date_updated": ms_to_iso(task.get("date_updated")),
        "date_closed": ms_to_iso(task.get("date_closed")),
        "list": {"id": list_obj.get("id"), "name": list_obj.get("name")} if list_obj else None,
        "folder": {"id": folder_obj.get("id"), "name": folder_obj.get("name")} if folder_obj.get("id") else None,
        "space": {"id": space_obj.get("id")} if space_obj.get("id") else None,
        "url": task.get("url"),
    }


def ok_response(**data: Any) -> dict[str, Any]:
    return {"ok": True, **data}
