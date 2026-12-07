"""Task management MCP tools (create, get, update, delete, search, list)."""

from __future__ import annotations

from typing import Any

from services.clickup_client import ClickUpClient
from services.validation import normalize_priority, parse_date_to_ms, quote_id, require_non_empty
from utils.errors import InvalidInputError, NotFoundError
from utils.response import ok_response, prune_task


async def _resolve_team_id(client: ClickUpClient, team_id: str | None) -> str:
    if team_id is not None and str(team_id).strip():
        return quote_id(team_id, "team_id")
    res = await client.request("GET", "/team")
    teams = res.get("teams") or []
    if not teams:
        raise NotFoundError("No ClickUp workspaces found for this API token.")
    return quote_id(str(teams[0]["id"]), "team_id")


async def get_tasks(client: ClickUpClient, *, list_id: str, include_closed: bool = False, page: int = 0) -> dict[str, Any]:
    lid = quote_id(list_id, "list_id")
    res = await client.request(
        "GET",
        f"/list/{lid}/task",
        params={"include_closed": str(include_closed).lower(), "subtasks": "true", "page": page},
    )
    tasks = [prune_task(t) for t in res.get("tasks", [])]
    return ok_response(count=len(tasks), page=page, last_page=bool(res.get("last_page", True)), tasks=tasks)


async def search_tasks(
    client: ClickUpClient,
    *,
    team_id: str | None = None,
    query: str | None = None,
    include_closed: bool = False,
    page: int = 0,
    assignees: list[int] | None = None,
    statuses: list[str] | None = None,
    tags: list[str] | None = None,
    list_ids: list[str] | None = None,
    space_ids: list[str] | None = None,
    due_date_gt: str | int | None = None,
    due_date_lt: str | int | None = None,
    order_by: str | None = None,
    reverse: bool = False,
) -> dict[str, Any]:
    tid = await _resolve_team_id(client, team_id)
    params: dict[str, Any] = {
        "include_closed": str(include_closed).lower(),
        "subtasks": "true",
        "page": page,
    }
    if assignees:
        params["assignees[]"] = assignees
    if statuses:
        params["statuses[]"] = statuses
    if tags:
        params["tags[]"] = tags
    if list_ids:
        params["list_ids[]"] = list_ids
    if space_ids:
        params["space_ids[]"] = space_ids
    if due_date_gt is not None:
        params["due_date_gt"] = parse_date_to_ms(due_date_gt)
    if due_date_lt is not None:
        params["due_date_lt"] = parse_date_to_ms(due_date_lt)
    if order_by:
        params["order_by"] = order_by
    if reverse:
        params["reverse"] = "true"

    res = await client.request("GET", f"/team/{tid}/task", params=params)
    raw_tasks = res.get("tasks", [])
    if query and query.strip():
        needle = query.strip().lower()
        raw_tasks = [
            t
            for t in raw_tasks
            if needle in (t.get("name") or "").lower()
            or needle in (t.get("description") or "").lower()
            or needle in (t.get("custom_id") or "").lower()
        ]
    tasks = [prune_task(t) for t in raw_tasks]
    return ok_response(count=len(tasks), page=page, last_page=bool(res.get("last_page", True)), tasks=tasks)


async def get_task(
    client: ClickUpClient,
    *,
    task_id: str,
    custom_task_ids: bool = False,
    team_id: str | None = None,
) -> dict[str, Any]:
    tid = quote_id(task_id, "task_id")
    params: dict[str, Any] = {"include_subtasks": "true"}
    if custom_task_ids:
        params["custom_task_ids"] = "true"
        params["team_id"] = await _resolve_team_id(client, team_id)
    res = await client.request("GET", f"/task/{tid}", params=params)
    return ok_response(
        task=prune_task(res),
        description=res.get("markdown_description") or res.get("description") or "",
        custom_fields=[
            {"id": cf.get("id"), "name": cf.get("name"), "type": cf.get("type"), "value": cf.get("value")}
            for cf in (res.get("custom_fields") or [])
            if isinstance(cf, dict) and cf.get("value") is not None
        ],
        checklists=[
            {"id": cl.get("id"), "name": cl.get("name"), "resolved": cl.get("resolved"), "unresolved": cl.get("unresolved")}
            for cl in (res.get("checklists") or [])
            if isinstance(cl, dict)
        ],
    )


async def create_task(
    client: ClickUpClient,
    *,
    list_id: str,
    name: str,
    description: str | None = None,
    status: str | None = None,
    priority: str | int | None = None,
    due_date: str | int | None = None,
    start_date: str | int | None = None,
    time_estimate: int | None = None,
    assignees: list[int] | None = None,
    tags: list[str] | None = None,
    parent: str | None = None,
) -> dict[str, Any]:
    lid = quote_id(list_id, "list_id")
    task_name = require_non_empty(name, "name")
    body: dict[str, Any] = {"name": task_name}
    if description is not None:
        body["description"] = description
    if status is not None and status.strip():
        body["status"] = status.strip()
    if priority is not None:
        body["priority"] = normalize_priority(priority)
    if due_date is not None:
        body["due_date"] = parse_date_to_ms(due_date)
    if start_date is not None:
        body["start_date"] = parse_date_to_ms(start_date)
    if time_estimate is not None:
        body["time_estimate"] = time_estimate
    if assignees is not None:
        body["assignees"] = assignees
    if tags is not None:
        body["tags"] = tags
    if parent is not None and parent.strip():
        body["parent"] = parent.strip()
    res = await client.request("POST", f"/list/{lid}/task", json_body=body)
    return ok_response(task=prune_task(res))


async def update_task(
    client: ClickUpClient,
    *,
    task_id: str,
    name: str | None = None,
    description: str | None = None,
    status: str | None = None,
    priority: str | int | None = None,
    due_date: str | int | None = None,
    start_date: str | int | None = None,
    time_estimate: int | None = None,
    parent: str | None = None,
) -> dict[str, Any]:
    tid = quote_id(task_id, "task_id")
    body: dict[str, Any] = {}
    if name is not None:
        body["name"] = require_non_empty(name, "name")
    if description is not None:
        body["description"] = description
    if status is not None:
        body["status"] = require_non_empty(status, "status")
    if priority is not None:
        body["priority"] = normalize_priority(priority)
    if due_date is not None:
        body["due_date"] = parse_date_to_ms(due_date)
    if start_date is not None:
        body["start_date"] = parse_date_to_ms(start_date)
    if time_estimate is not None:
        body["time_estimate"] = time_estimate
    if parent is not None:
        body["parent"] = require_non_empty(parent, "parent")
    if not body:
        raise InvalidInputError("Provide at least one field to update.")
    res = await client.request("PUT", f"/task/{tid}", json_body=body)
    return ok_response(task=prune_task(res))


async def delete_task(client: ClickUpClient, *, task_id: str) -> dict[str, Any]:
    tid = quote_id(task_id, "task_id")
    await client.request("DELETE", f"/task/{tid}")
    return ok_response(deleted=True, task_id=task_id.strip())


async def add_task_to_list(client: ClickUpClient, *, list_id: str, task_id: str) -> dict[str, Any]:
    lid = quote_id(list_id, "list_id")
    tid = quote_id(task_id, "task_id")
    await client.request("POST", f"/list/{lid}/task/{tid}")
    return ok_response(added=True, list_id=list_id.strip(), task_id=task_id.strip())


async def remove_task_from_list(client: ClickUpClient, *, list_id: str, task_id: str) -> dict[str, Any]:
    lid = quote_id(list_id, "list_id")
    tid = quote_id(task_id, "task_id")
    await client.request("DELETE", f"/list/{lid}/task/{tid}")
    return ok_response(removed=True, list_id=list_id.strip(), task_id=task_id.strip())
