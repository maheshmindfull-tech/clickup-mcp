"""User, workspace, and task assignee management tools."""

from __future__ import annotations

from typing import Any

from services.clickup_client import ClickUpClient
from services.validation import quote_id
from utils.errors import InvalidInputError, NotFoundError
from utils.response import ok_response, prune_task


async def list_workspaces(client: ClickUpClient) -> dict[str, Any]:
    res = await client.request("GET", "/team")
    teams = [{"id": t.get("id"), "name": t.get("name")} for t in res.get("teams", [])]
    return ok_response(count=len(teams), workspaces=teams)


async def list_members(client: ClickUpClient, *, team_id: str | None = None) -> dict[str, Any]:
    res = await client.request("GET", "/team")
    teams = res.get("teams", [])
    if not teams:
        raise NotFoundError("No ClickUp workspaces found for this API token.")
    if team_id is not None and str(team_id).strip():
        cleaned_tid = str(team_id).strip()
        target = next((t for t in teams if str(t.get("id")) == cleaned_tid), None)
        if target is None:
            raise NotFoundError(f"Workspace '{cleaned_tid}' not found.")
    else:
        target = teams[0]
    members = []
    for m in target.get("members", []):
        u = m.get("user") or {}
        members.append(
            {
                "id": u.get("id"),
                "username": u.get("username"),
                "email": u.get("email"),
                "role_key": u.get("role_key"),
            }
        )
    return ok_response(count=len(members), team_id=target.get("id"), members=members)


async def manage_task_assignees(
    client: ClickUpClient,
    *,
    task_id: str,
    add: list[int] | None = None,
    remove: list[int] | None = None,
) -> dict[str, Any]:
    tid = quote_id(task_id, "task_id")
    if not add and not remove:
        raise InvalidInputError("Provide at least one user ID in 'add' or 'remove'.")
    res = await client.request(
        "PUT",
        f"/task/{tid}",
        json_body={"assignees": {"add": add or [], "rem": remove or []}},
    )
    return ok_response(task=prune_task(res))
