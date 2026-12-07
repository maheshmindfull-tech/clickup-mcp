"""List management MCP tools."""

from __future__ import annotations

from typing import Any

from services.clickup_client import ClickUpClient
from services.validation import quote_id, require_non_empty
from utils.errors import InvalidInputError
from utils.response import ok_response


async def list_lists(
    client: ClickUpClient,
    *,
    folder_id: str | None = None,
    space_id: str | None = None,
) -> dict[str, Any]:
    if folder_id is not None and str(folder_id).strip():
        fid = quote_id(folder_id, "folder_id")
        res = await client.request("GET", f"/folder/{fid}/list", params={"archived": "false"})
    elif space_id is not None and str(space_id).strip():
        sid = quote_id(space_id, "space_id")
        res = await client.request("GET", f"/space/{sid}/list", params={"archived": "false"})
    else:
        raise InvalidInputError("Provide a non-empty 'folder_id' or 'space_id'.")
    lists = [{"id": lst.get("id"), "name": lst.get("name")} for lst in res.get("lists", [])]
    return ok_response(count=len(lists), lists=lists)


async def create_list(
    client: ClickUpClient,
    *,
    name: str,
    folder_id: str | None = None,
    space_id: str | None = None,
) -> dict[str, Any]:
    list_name = require_non_empty(name, "name")
    if folder_id is not None and str(folder_id).strip():
        fid = quote_id(folder_id, "folder_id")
        res = await client.request("POST", f"/folder/{fid}/list", json_body={"name": list_name})
    elif space_id is not None and str(space_id).strip():
        sid = quote_id(space_id, "space_id")
        res = await client.request("POST", f"/space/{sid}/list", json_body={"name": list_name})
    else:
        raise InvalidInputError("Provide a non-empty 'folder_id' or 'space_id'.")
    return ok_response(list={"id": res.get("id"), "name": res.get("name")})


async def update_list(client: ClickUpClient, *, list_id: str, name: str) -> dict[str, Any]:
    lid = quote_id(list_id, "list_id")
    res = await client.request("PUT", f"/list/{lid}", json_body={"name": require_non_empty(name, "name")})
    return ok_response(list={"id": res.get("id"), "name": res.get("name")})


async def delete_list(client: ClickUpClient, *, list_id: str) -> dict[str, Any]:
    lid = quote_id(list_id, "list_id")
    await client.request("DELETE", f"/list/{lid}")
    return ok_response(deleted=True, list_id=list_id.strip())
