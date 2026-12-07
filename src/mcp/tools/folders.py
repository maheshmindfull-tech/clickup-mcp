"""Folder management MCP tools."""

from __future__ import annotations

from typing import Any

from services.clickup_client import ClickUpClient
from services.validation import quote_id, require_non_empty
from utils.response import ok_response


async def list_folders(client: ClickUpClient, *, space_id: str) -> dict[str, Any]:
    sid = quote_id(space_id, "space_id")
    res = await client.request("GET", f"/space/{sid}/folder", params={"archived": "false"})
    folders = [{"id": f.get("id"), "name": f.get("name")} for f in res.get("folders", [])]
    return ok_response(count=len(folders), folders=folders)


async def create_folder(client: ClickUpClient, *, space_id: str, name: str) -> dict[str, Any]:
    sid = quote_id(space_id, "space_id")
    res = await client.request("POST", f"/space/{sid}/folder", json_body={"name": require_non_empty(name, "name")})
    return ok_response(folder={"id": res.get("id"), "name": res.get("name")})


async def update_folder(client: ClickUpClient, *, folder_id: str, name: str) -> dict[str, Any]:
    fid = quote_id(folder_id, "folder_id")
    res = await client.request("PUT", f"/folder/{fid}", json_body={"name": require_non_empty(name, "name")})
    return ok_response(folder={"id": res.get("id"), "name": res.get("name")})


async def delete_folder(client: ClickUpClient, *, folder_id: str) -> dict[str, Any]:
    fid = quote_id(folder_id, "folder_id")
    await client.request("DELETE", f"/folder/{fid}")
    return ok_response(deleted=True, folder_id=folder_id.strip())
