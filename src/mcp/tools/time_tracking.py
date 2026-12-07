"""Time tracking MCP tools."""

from __future__ import annotations

import time
from typing import Any

from services.clickup_client import ClickUpClient
from services.validation import parse_date_to_ms, quote_id
from utils.errors import InvalidInputError, NotFoundError
from utils.response import ms_to_iso, ok_response


async def _resolve_team_id(client: ClickUpClient, team_id: str | None) -> str:
    if team_id is not None and str(team_id).strip():
        return quote_id(team_id, "team_id")
    res = await client.request("GET", "/team")
    teams = res.get("teams") or []
    if not teams:
        raise NotFoundError("No ClickUp workspaces found for this API token.")
    return quote_id(str(teams[0]["id"]), "team_id")


def _prune_time_entry(entry: dict[str, Any]) -> dict[str, Any]:
    task = entry.get("task") or {}
    user = entry.get("user") or {}
    return {
        "id": entry.get("id"),
        "task": {"id": task.get("id"), "name": task.get("name")} if task.get("id") else None,
        "user": {"id": user.get("id"), "username": user.get("username")} if user.get("id") else None,
        "start": ms_to_iso(entry.get("start")),
        "end": ms_to_iso(entry.get("end")),
        "duration_ms": int(entry["duration"]) if str(entry.get("duration", "")).lstrip("-").isdigit() else entry.get("duration"),
        "description": entry.get("description") or "",
    }


async def get_time_entries(
    client: ClickUpClient,
    *,
    team_id: str | None = None,
    assignee: int | None = None,
    start_date: str | int | None = None,
    end_date: str | int | None = None,
) -> dict[str, Any]:
    tid = await _resolve_team_id(client, team_id)
    params: dict[str, Any] = {}
    if assignee is not None:
        params["assignee"] = assignee
    if start_date is not None:
        params["start_date"] = parse_date_to_ms(start_date)
    if end_date is not None:
        params["end_date"] = parse_date_to_ms(end_date)
    res = await client.request("GET", f"/team/{tid}/time_entries", params=params)
    entries = [_prune_time_entry(e) for e in res.get("data", []) if isinstance(e, dict)]
    return ok_response(count=len(entries), time_entries=entries)


async def create_time_entry(
    client: ClickUpClient,
    *,
    duration_ms: int,
    team_id: str | None = None,
    task_id: str | None = None,
    start_date: str | int | None = None,
    description: str | None = None,
) -> dict[str, Any]:
    if duration_ms <= 0:
        raise InvalidInputError("'duration_ms' must be a positive integer.")
    tid = await _resolve_team_id(client, team_id)
    start_ms = parse_date_to_ms(start_date) if start_date is not None else int(time.time() * 1000)
    body: dict[str, Any] = {"start": start_ms, "duration": duration_ms}
    if task_id is not None and task_id.strip():
        body["tid"] = task_id.strip()
    if description is not None:
        body["description"] = description
    res = await client.request("POST", f"/team/{tid}/time_entries", json_body=body)
    data = res.get("data") or res
    return ok_response(time_entry=_prune_time_entry(data) if isinstance(data, dict) else data)


async def start_time_entry(
    client: ClickUpClient,
    *,
    team_id: str | None = None,
    task_id: str | None = None,
    description: str | None = None,
) -> dict[str, Any]:
    tid = await _resolve_team_id(client, team_id)
    body: dict[str, Any] = {}
    if task_id is not None and task_id.strip():
        body["tid"] = task_id.strip()
    if description is not None:
        body["description"] = description
    res = await client.request("POST", f"/team/{tid}/time_entries/start", json_body=body)
    data = res.get("data") or res
    return ok_response(time_entry=_prune_time_entry(data) if isinstance(data, dict) else data)


async def stop_time_entry(client: ClickUpClient, *, team_id: str | None = None) -> dict[str, Any]:
    tid = await _resolve_team_id(client, team_id)
    res = await client.request("POST", f"/team/{tid}/time_entries/stop")
    data = res.get("data") or res
    return ok_response(time_entry=_prune_time_entry(data) if isinstance(data, dict) else data)


async def delete_time_entry(client: ClickUpClient, *, timer_id: str, team_id: str | None = None) -> dict[str, Any]:
    tid = await _resolve_team_id(client, team_id)
    entry_id = quote_id(timer_id, "timer_id")
    await client.request("DELETE", f"/team/{tid}/time_entries/{entry_id}")
    return ok_response(deleted=True, timer_id=timer_id.strip())
