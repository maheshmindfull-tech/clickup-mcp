"""Task checklist MCP tools."""

from __future__ import annotations

from typing import Any

from services.clickup_client import ClickUpClient
from services.validation import quote_id, require_non_empty
from utils.errors import InvalidInputError
from utils.response import ok_response


async def create_checklist(client: ClickUpClient, *, task_id: str, name: str) -> dict[str, Any]:
    tid = quote_id(task_id, "task_id")
    cl_name = require_non_empty(name, "name")
    res = await client.request("POST", f"/task/{tid}/checklist", json_body={"name": cl_name})
    cl = res.get("checklist") or res
    return ok_response(checklist={"id": cl.get("id"), "name": cl.get("name")})


async def create_checklist_item(
    client: ClickUpClient,
    *,
    checklist_id: str,
    name: str,
    assignee: int | None = None,
) -> dict[str, Any]:
    cid = quote_id(checklist_id, "checklist_id")
    item_name = require_non_empty(name, "name")
    body: dict[str, Any] = {"name": item_name}
    if assignee is not None:
        body["assignee"] = assignee
    res = await client.request("POST", f"/checklist/{cid}/checklist_item", json_body=body)
    return ok_response(checklist=res.get("checklist") or res)


async def update_checklist_item(
    client: ClickUpClient,
    *,
    checklist_id: str,
    checklist_item_id: str,
    name: str | None = None,
    resolved: bool | None = None,
    assignee: int | None = None,
) -> dict[str, Any]:
    cid = quote_id(checklist_id, "checklist_id")
    iid = quote_id(checklist_item_id, "checklist_item_id")
    body: dict[str, Any] = {}
    if name is not None:
        body["name"] = require_non_empty(name, "name")
    if resolved is not None:
        body["resolved"] = resolved
    if assignee is not None:
        body["assignee"] = assignee
    if not body:
        raise InvalidInputError("Provide at least one field ('name', 'resolved', or 'assignee') to update.")
    res = await client.request("PUT", f"/checklist/{cid}/checklist_item/{iid}", json_body=body)
    return ok_response(checklist=res.get("checklist") or res)


async def delete_checklist(client: ClickUpClient, *, checklist_id: str) -> dict[str, Any]:
    cid = quote_id(checklist_id, "checklist_id")
    await client.request("DELETE", f"/checklist/{cid}")
    return ok_response(deleted=True, checklist_id=checklist_id.strip())
