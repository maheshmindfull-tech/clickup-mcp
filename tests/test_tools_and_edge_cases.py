"""Unit tests for edge cases, validation, MCP protocol extras, and new ClickUp tools."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest

from mcp.server import handle_mcp_request
from mcp.tools import checklists, comments, docs, lists, spaces, tags_fields, tasks, time_tracking, users
from services.validation import normalize_priority, parse_date_to_ms, validate_tool_arguments
from utils.errors import InvalidInputError, NotFoundError
from utils.response import ms_to_iso


class _FakeClickUp:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str, dict | None, dict | None]] = []

    async def request(self, method: str, path: str, *, api_version: str = "v2", params=None, json_body=None, **_kw):
        self.calls.append((api_version, method, path, params, json_body))
        if path == "/team":
            return {"teams": [{"id": "team_1", "name": "Acme", "members": [{"user": {"id": 1, "username": "Ada"}}]}]}
        if path == "/team/team_1/task":
            return {
                "last_page": False,
                "tasks": [
                    {"id": "t1", "name": "Alpha Bug", "description": "Fix login", "status": {"status": "open"}},
                    {"id": "t2", "name": "Beta Doc", "description": "Write guide", "status": {"status": "open"}},
                ],
            }
        if path == "/team/team_1/space":
            return {"spaces": [{"id": "s1", "name": "Eng"}]}
        if path == "/space/s1/folder":
            return {"folders": [{"id": "f1", "name": "Sprint"}]}
        if path == "/space/s1/list":
            return {"lists": [{"id": "l0", "name": "Inbox"}]}
        if path == "/folder/f1/list":
            return {"lists": [{"id": "l1", "name": "Backlog"}]}
        if path == "/task/t1/checklist":
            return {"checklist": {"id": "cl_1", "name": json_body["name"]}}
        if path == "/workspaces/team_1/docs" and method == "GET":
            return {"docs": [{"id": "d1", "name": "Runbook"}]}
        if path == "/team/team_1/time_entries" and method == "POST":
            return {"data": {"id": "te_1", "duration": "60000", "start": "1700000000000"}}
        return {"id": "ok_1", "name": "ok"}


def test_validation_rejects_booleans_and_bad_tool_args():
    with pytest.raises(InvalidInputError):
        normalize_priority(True)
    with pytest.raises(InvalidInputError):
        parse_date_to_ms(False)

    assert ms_to_iso(999999999999999999999) == "999999999999999999999"

    schema = {"type": "object", "properties": {"task_id": {"type": "string"}}, "required": ["task_id"]}
    with pytest.raises(InvalidInputError):
        validate_tool_arguments({"task_id": "1", "extra": 123}, schema)
    with pytest.raises(InvalidInputError):
        validate_tool_arguments({"task_id": 123}, schema)
    with pytest.raises(InvalidInputError):
        validate_tool_arguments({}, schema)


async def test_lists_and_users_and_tasks_edge_cases():
    client = _FakeClickUp()

    with pytest.raises(InvalidInputError):
        await lists.list_lists(client)
    with pytest.raises(InvalidInputError):
        await lists.create_list(client, name="Test", space_id="   ")
    with pytest.raises(NotFoundError):
        await users.list_members(client, team_id="nonexistent")
    with pytest.raises(InvalidInputError):
        await tasks.update_task(client, task_id="t1")

    res = await tasks.search_tasks(client, query="alpha")
    assert res["count"] == 1
    assert res["tasks"][0]["id"] == "t1"
    assert res["last_page"] is False


async def test_new_tools_and_mcp_dispatch(monkeypatch):
    client = _FakeClickUp()
    monkeypatch.setattr("mcp.server.ClickUpClient", lambda _tok: client)

    hier = await spaces.get_workspace_hierarchy(client)
    assert hier["spaces"][0]["folders"][0]["lists"][0]["id"] == "l1"
    assert hier["spaces"][0]["folderless_lists"][0]["id"] == "l0"

    cl = await checklists.create_checklist(client, task_id="t1", name="QA")
    assert cl["checklist"]["id"] == "cl_1"

    await tags_fields.add_tag_to_task(client, task_id="t1", tag_name="urgent")
    await comments.update_comment(client, comment_id="c1", comment_text="Updated", resolved=True)
    te = await time_tracking.create_time_entry(client, duration_ms=60000, task_id="t1")
    assert te["time_entry"]["id"] == "te_1"

    d = await docs.search_docs(client, query="Runbook")
    assert d["docs"][0]["id"] == "d1"
    assert client.calls[-1][0] == "v3"

    # Unknown argument via MCP tools/call returns clean isError=True instead of 500
    bad_call = await handle_mcp_request(
        {
            "jsonrpc": "2.0",
            "id": 10,
            "method": "tools/call",
            "params": {"name": "get_task", "arguments": {"task_id": "t1", "unknown_arg": 1}},
        },
        clickup_token="pk_test",
    )
    assert bad_call["result"]["isError"] is True
    assert json.loads(bad_call["result"]["content"][0]["text"])["error_code"] == "INVALID_INPUT"

    prompts_res = await handle_mcp_request({"jsonrpc": "2.0", "id": 11, "method": "prompts/list"}, clickup_token="pk_test")
    assert any(p["name"] == "daily_standup" for p in prompts_res["result"]["prompts"])

    res_read = await handle_mcp_request(
        {"jsonrpc": "2.0", "id": 12, "method": "resources/read", "params": {"uri": "clickup://workspaces"}},
        clickup_token="pk_test",
    )
    assert "Acme" in res_read["result"]["contents"][0]["text"]
