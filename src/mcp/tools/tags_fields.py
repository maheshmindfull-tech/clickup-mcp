"""Tags and Custom Fields MCP tools."""

from __future__ import annotations

from typing import Any

from services.clickup_client import ClickUpClient
from services.validation import quote_id
from utils.response import ok_response


async def list_space_tags(client: ClickUpClient, *, space_id: str) -> dict[str, Any]:
    sid = quote_id(space_id, "space_id")
    res = await client.request("GET", f"/space/{sid}/tag")
    tags = [
        {"name": t.get("name"), "tag_fg": t.get("tag_fg"), "tag_bg": t.get("tag_bg")}
        for t in res.get("tags", [])
    ]
    return ok_response(count=len(tags), tags=tags)


async def add_tag_to_task(client: ClickUpClient, *, task_id: str, tag_name: str) -> dict[str, Any]:
    tid = quote_id(task_id, "task_id")
    tag = quote_id(tag_name, "tag_name")
    await client.request("POST", f"/task/{tid}/tag/{tag}")
    return ok_response(added=True, task_id=task_id.strip(), tag_name=tag_name.strip())


async def remove_tag_from_task(client: ClickUpClient, *, task_id: str, tag_name: str) -> dict[str, Any]:
    tid = quote_id(task_id, "task_id")
    tag = quote_id(tag_name, "tag_name")
    await client.request("DELETE", f"/task/{tid}/tag/{tag}")
    return ok_response(removed=True, task_id=task_id.strip(), tag_name=tag_name.strip())


async def get_list_custom_fields(client: ClickUpClient, *, list_id: str) -> dict[str, Any]:
    lid = quote_id(list_id, "list_id")
    res = await client.request("GET", f"/list/{lid}/field")
    fields = [
        {
            "id": f.get("id"),
            "name": f.get("name"),
            "type": f.get("type"),
            "required": f.get("required"),
            "type_config": f.get("type_config"),
        }
        for f in res.get("fields", [])
    ]
    return ok_response(count=len(fields), fields=fields)


async def set_custom_field_value(
    client: ClickUpClient,
    *,
    task_id: str,
    field_id: str,
    value: Any,
) -> dict[str, Any]:
    tid = quote_id(task_id, "task_id")
    fid = quote_id(field_id, "field_id")
    await client.request("POST", f"/task/{tid}/field/{fid}", json_body={"value": value})
    return ok_response(updated=True, task_id=task_id.strip(), field_id=field_id.strip(), value=value)
