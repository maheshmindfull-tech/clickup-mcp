"""Unit tests for user/member tools and Bearer auth."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest

from mcp.tools import users
from services.auth import AuthError, validate_bearer_token


class FakeUserClient:
    async def request(self, method: str, path: str, *, json_body=None, **_kwargs):
        if method == "GET" and path == "/team":
            return {
                "teams": [
                    {
                        "id": "team_1",
                        "name": "Mindfull",
                        "members": [
                            {
                                "user": {
                                    "id": 258110745,
                                    "username": "Pooja Garudkar",
                                    "email": "mindfull.editor01@gmail.com",
                                    "role_key": "member",
                                }
                            }
                        ],
                    }
                ]
            }
        if method == "PUT" and path == "/task/t_1":
            return {
                "id": "t_1",
                "name": "Reel",
                "status": {"status": "to do"},
                "assignees": [{"id": 258110745, "username": "Pooja Garudkar", "email": "mindfull.editor01@gmail.com"}],
                "url": "https://app.clickup.com/t/t_1",
            }
        return {}


def test_bearer_auth():
    validate_bearer_token("Bearer secret123", "secret123")
    with pytest.raises(AuthError):
        validate_bearer_token("Bearer wrong", "secret123")
    with pytest.raises(AuthError):
        validate_bearer_token(None, "secret123")


async def test_list_members_and_assign():
    client = FakeUserClient()
    res = await users.list_members(client)
    assert res["ok"] is True
    assert res["members"][0]["username"] == "Pooja Garudkar"

    assigned = await users.manage_task_assignees(client, task_id="t_1", add=[258110745])
    assert assigned["ok"] is True
    assert assigned["task"]["assignees"][0]["id"] == 258110745
