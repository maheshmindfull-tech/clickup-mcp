"""Task comment MCP tools."""

from __future__ import annotations

from typing import Any

from services.clickup_client import ClickUpClient
from services.validation import quote_id, require_non_empty
from utils.response import ok_response


async def get_comments(client: ClickUpClient, *, task_id: str) -> dict[str, Any]:
    tid = quote_id(task_id, "task_id")
    res = await client.request("GET", f"/task/{tid}/comment")
    comments = [
        {
            "id": cm.get("id"),
            "comment_text": cm.get("comment_text"),
            "user": (cm.get("user") or {}).get("username"),
        }
        for cm in res.get("comments", [])
    ]
    return ok_response(count=len(comments), comments=comments)


async def create_comment(client: ClickUpClient, *, task_id: str, comment_text: str) -> dict[str, Any]:
    tid = quote_id(task_id, "task_id")
    text = require_non_empty(comment_text, "comment_text")
    res = await client.request("POST", f"/task/{tid}/comment", json_body={"comment_text": text})
    return ok_response(comment={"id": res.get("id"), "hist_id": res.get("hist_id")})


async def update_comment(
    client: ClickUpClient,
    *,
    comment_id: str,
    comment_text: str,
    resolved: bool | None = None,
) -> dict[str, Any]:
    cid = quote_id(comment_id, "comment_id")
    text = require_non_empty(comment_text, "comment_text")
    body: dict[str, Any] = {"comment_text": text}
    if resolved is not None:
        body["resolved"] = resolved
    await client.request("PUT", f"/comment/{cid}", json_body=body)
    return ok_response(updated=True, comment_id=comment_id.strip())


async def delete_comment(client: ClickUpClient, *, comment_id: str) -> dict[str, Any]:
    cid = quote_id(comment_id, "comment_id")
    await client.request("DELETE", f"/comment/{cid}")
    return ok_response(deleted=True, comment_id=comment_id.strip())
