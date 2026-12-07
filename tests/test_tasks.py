"""Unit tests for task tools, validation, and MCP server dispatch."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import json
import pytest

from mcp.server import handle_mcp_request
from services.validation import normalize_priority, parse_date_to_ms
from utils.errors import InvalidInputError


class FakeClickUpClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict | None]] = []

    async def request(self, method: str, path: str, *, params=None, json_body=None, **_kwargs):
        self.calls.append((method, path, json_body))
        if method == "POST" and path.endswith("/task"):
            return {
                "id": "t_101",
                "name": json_body["name"],
                "status": {"status": "to do"},
                "priority": {"id": "2", "priority": "high"},
                "assignees": [],
                "list": {"id": "l_1", "name": "Sprint"},
                "url": "https://app.clickup.com/t/t_101",
            }
        return {"tasks": []}


def test_validation_helpers():
    assert normalize_priority("high") == 2
    assert normalize_priority("urgent") == 1
    assert parse_date_to_ms("2026-12-10") is not None
    with pytest.raises(InvalidInputError):
        normalize_priority("critical")


async def test_mcp_initialize_and_tools_list():
    init_res = await handle_mcp_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"}, clickup_token="pk_test")
    assert init_res["result"]["serverInfo"]["name"] == "clickup-mcp-server"

    list_res = await handle_mcp_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, clickup_token="pk_test")
    names = [t["name"] for t in list_res["result"]["tools"]]
    assert "create_task" in names
    assert "manage_task_assignees" in names


async def test_create_task_tool(monkeypatch):
    fake = FakeClickUpClient()
    monkeypatch.setattr("mcp.server.ClickUpClient", lambda _tok: fake)

    res = await handle_mcp_request(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "create_task",
                "arguments": {"list_id": "l_1", "name": "Reel Edit", "priority": "high"},
            },
        },
        clickup_token="pk_test",
    )
    assert res["result"]["isError"] is False
    payload = json.loads(res["result"]["content"][0]["text"])
    assert payload["ok"] is True
    assert payload["task"]["id"] == "t_101"
    assert payload["task"]["priority"] == "high"
