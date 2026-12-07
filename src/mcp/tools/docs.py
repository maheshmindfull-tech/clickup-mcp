"""ClickUp v3 Docs MCP tools."""

from __future__ import annotations

from typing import Any

from services.clickup_client import ClickUpClient
from services.validation import quote_id, require_non_empty
from utils.errors import NotFoundError
from utils.response import ok_response


async def _resolve_workspace_id(client: ClickUpClient, workspace_id: str | None) -> str:
    if workspace_id is not None and str(workspace_id).strip():
        return quote_id(workspace_id, "workspace_id")
    res = await client.request("GET", "/team")
    teams = res.get("teams") or []
    if not teams:
        raise NotFoundError("No ClickUp workspaces found for this API token.")
    return quote_id(str(teams[0]["id"]), "workspace_id")


async def search_docs(
    client: ClickUpClient,
    *,
    workspace_id: str | None = None,
    query: str | None = None,
) -> dict[str, Any]:
    wid = await _resolve_workspace_id(client, workspace_id)
    params: dict[str, Any] = {}
    if query and query.strip():
        params["query"] = query.strip()
    res = await client.request("GET", f"/workspaces/{wid}/docs", api_version="v3", params=params)
    docs = [
        {"id": d.get("id"), "name": d.get("name"), "parent": d.get("parent"), "date_updated": d.get("date_updated")}
        for d in res.get("docs", [])
    ]
    return ok_response(count=len(docs), docs=docs)


async def get_doc(client: ClickUpClient, *, doc_id: str, workspace_id: str | None = None) -> dict[str, Any]:
    wid = await _resolve_workspace_id(client, workspace_id)
    did = quote_id(doc_id, "doc_id")
    res = await client.request("GET", f"/workspaces/{wid}/docs/{did}", api_version="v3")
    return ok_response(doc=res)


async def get_doc_pages(client: ClickUpClient, *, doc_id: str, workspace_id: str | None = None) -> dict[str, Any]:
    wid = await _resolve_workspace_id(client, workspace_id)
    did = quote_id(doc_id, "doc_id")
    res = await client.request("GET", f"/workspaces/{wid}/docs/{did}/pages", api_version="v3")
    pages = res if isinstance(res, list) else res.get("pages", [])
    return ok_response(count=len(pages), pages=pages)


async def create_doc(
    client: ClickUpClient,
    *,
    name: str,
    workspace_id: str | None = None,
    parent_id: str | None = None,
    parent_type: int | None = None,
) -> dict[str, Any]:
    wid = await _resolve_workspace_id(client, workspace_id)
    doc_name = require_non_empty(name, "name")
    body: dict[str, Any] = {"name": doc_name}
    if parent_id is not None and parent_id.strip():
        body["parent"] = {"id": parent_id.strip(), "type": parent_type if parent_type is not None else 12}
    res = await client.request("POST", f"/workspaces/{wid}/docs", api_version="v3", json_body=body)
    return ok_response(doc=res)
