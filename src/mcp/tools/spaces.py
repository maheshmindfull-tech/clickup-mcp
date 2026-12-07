"""Space management MCP tools."""

from __future__ import annotations

from typing import Any

from services.clickup_client import ClickUpClient
from services.validation import quote_id, require_non_empty
from utils.errors import NotFoundError
from utils.response import ok_response


async def _default_team_id(client: ClickUpClient, team_id: str | None) -> str:
    if team_id is not None and str(team_id).strip():
        return quote_id(team_id, "team_id")
    res = await client.request("GET", "/team")
    teams = res.get("teams") or []
    if not teams:
        raise NotFoundError("No ClickUp workspaces found for this API token.")
    return quote_id(str(teams[0]["id"]), "team_id")


async def list_spaces(client: ClickUpClient, *, team_id: str | None = None) -> dict[str, Any]:
    tid = await _default_team_id(client, team_id)
    res = await client.request("GET", f"/team/{tid}/space", params={"archived": "false"})
    spaces = [{"id": s.get("id"), "name": s.get("name"), "private": s.get("private")} for s in res.get("spaces", [])]
    return ok_response(count=len(spaces), spaces=spaces)


async def create_space(client: ClickUpClient, *, name: str, team_id: str | None = None) -> dict[str, Any]:
    tid = await _default_team_id(client, team_id)
    space_name = require_non_empty(name, "name")
    res = await client.request("POST", f"/team/{tid}/space", json_body={"name": space_name, "multiple_assignees": True})
    return ok_response(space={"id": res.get("id"), "name": res.get("name")})


async def update_space(client: ClickUpClient, *, space_id: str, name: str) -> dict[str, Any]:
    sid = quote_id(space_id, "space_id")
    res = await client.request("PUT", f"/space/{sid}", json_body={"name": require_non_empty(name, "name")})
    return ok_response(space={"id": res.get("id"), "name": res.get("name")})


async def delete_space(client: ClickUpClient, *, space_id: str) -> dict[str, Any]:
    sid = quote_id(space_id, "space_id")
    await client.request("DELETE", f"/space/{sid}")
    return ok_response(deleted=True, space_id=space_id.strip())


async def get_workspace_hierarchy(client: ClickUpClient, *, team_id: str | None = None) -> dict[str, Any]:
    """Return Spaces -> Folders -> Lists hierarchy for a workspace in one call."""
    tid = await _default_team_id(client, team_id)
    spaces_res = await client.request("GET", f"/team/{tid}/space", params={"archived": "false"})
    hierarchy = []
    for sp in spaces_res.get("spaces", []):
        sid = quote_id(str(sp.get("id")), "space_id")
        folders_res = await client.request("GET", f"/space/{sid}/folder", params={"archived": "false"})
        folderless_res = await client.request("GET", f"/space/{sid}/list", params={"archived": "false"})
        folders = []
        for fld in folders_res.get("folders", []):
            fid = quote_id(str(fld.get("id")), "folder_id")
            flists_res = await client.request("GET", f"/folder/{fid}/list", params={"archived": "false"})
            folders.append(
                {
                    "id": fld.get("id"),
                    "name": fld.get("name"),
                    "lists": [{"id": lst.get("id"), "name": lst.get("name")} for lst in flists_res.get("lists", [])],
                }
            )
        hierarchy.append(
            {
                "id": sp.get("id"),
                "name": sp.get("name"),
                "folders": folders,
                "folderless_lists": [
                    {"id": lst.get("id"), "name": lst.get("name")} for lst in folderless_res.get("lists", [])
                ],
            }
        )
    return ok_response(team_id=tid, count=len(hierarchy), spaces=hierarchy)
