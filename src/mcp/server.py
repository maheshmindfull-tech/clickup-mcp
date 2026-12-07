"""MCP Server initialization, tool registry, and JSON-RPC 2.0 Streamable HTTP handler."""

from __future__ import annotations

import json
from typing import Any, Awaitable, Callable

from mcp.tools import (
    checklists,
    comments,
    docs,
    folders,
    lists,
    spaces,
    tags_fields,
    tasks,
    time_tracking,
    users,
)
from services.clickup_client import ClickUpClient
from services.validation import validate_tool_arguments
from utils.errors import ClickUpMCPError

ToolHandler = Callable[..., Awaitable[dict[str, Any]]]

_READ_ONLY = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True}
_WRITE_IDEMPOTENT = {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True}
_WRITE_NON_IDEMPOTENT = {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False}
_DESTRUCTIVE = {"readOnlyHint": False, "destructiveHint": True, "idempotentHint": True}

TOOL_REGISTRY: dict[str, dict[str, Any]] = {
    "get_tasks": {
        "description": "Get tasks from a ClickUp List.",
        "annotations": _READ_ONLY,
        "inputSchema": {
            "type": "object",
            "properties": {
                "list_id": {"type": "string"},
                "include_closed": {"type": "boolean", "default": False},
                "page": {"type": "integer", "default": 0},
            },
            "required": ["list_id"],
        },
        "handler": tasks.get_tasks,
    },
    "search_tasks": {
        "description": "Search and filter tasks across a ClickUp workspace.",
        "annotations": _READ_ONLY,
        "inputSchema": {
            "type": "object",
            "properties": {
                "team_id": {"type": "string"},
                "query": {"type": "string", "description": "Case-insensitive keyword filter on name, description, or custom_id"},
                "include_closed": {"type": "boolean", "default": False},
                "page": {"type": "integer", "default": 0},
                "assignees": {"type": "array", "items": {"type": "integer"}},
                "statuses": {"type": "array", "items": {"type": "string"}},
                "tags": {"type": "array", "items": {"type": "string"}},
                "list_ids": {"type": "array", "items": {"type": "string"}},
                "space_ids": {"type": "array", "items": {"type": "string"}},
                "due_date_gt": {"type": ["string", "integer"]},
                "due_date_lt": {"type": ["string", "integer"]},
                "order_by": {"type": "string"},
                "reverse": {"type": "boolean", "default": False},
            },
        },
        "handler": tasks.search_tasks,
    },
    "get_task": {
        "description": "Get full details for a ClickUp task by ID (or custom task ID).",
        "annotations": _READ_ONLY,
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string"},
                "custom_task_ids": {"type": "boolean", "default": False},
                "team_id": {"type": "string"},
            },
            "required": ["task_id"],
        },
        "handler": tasks.get_task,
    },
    "create_task": {
        "description": "Create a new ClickUp task (or subtask via parent) in a List.",
        "annotations": _WRITE_NON_IDEMPOTENT,
        "inputSchema": {
            "type": "object",
            "properties": {
                "list_id": {"type": "string"},
                "name": {"type": "string"},
                "description": {"type": "string"},
                "status": {"type": "string"},
                "priority": {"type": ["string", "integer"]},
                "due_date": {"type": ["string", "integer"], "description": "ISO date, YYYY-MM-DD, or epoch ms"},
                "start_date": {"type": ["string", "integer"], "description": "ISO date, YYYY-MM-DD, or epoch ms"},
                "time_estimate": {"type": "integer", "description": "Estimated time in milliseconds"},
                "assignees": {"type": "array", "items": {"type": "integer"}},
                "tags": {"type": "array", "items": {"type": "string"}},
                "parent": {"type": "string", "description": "Parent task ID to create a subtask"},
            },
            "required": ["list_id", "name"],
        },
        "handler": tasks.create_task,
    },
    "update_task": {
        "description": "Update an existing ClickUp task.",
        "annotations": _WRITE_IDEMPOTENT,
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string"},
                "name": {"type": "string"},
                "description": {"type": "string"},
                "status": {"type": "string"},
                "priority": {"type": ["string", "integer"]},
                "due_date": {"type": ["string", "integer"]},
                "start_date": {"type": ["string", "integer"]},
                "time_estimate": {"type": "integer"},
                "parent": {"type": "string"},
            },
            "required": ["task_id"],
        },
        "handler": tasks.update_task,
    },
    "delete_task": {
        "description": "Delete a ClickUp task by ID.",
        "annotations": _DESTRUCTIVE,
        "inputSchema": {
            "type": "object",
            "properties": {"task_id": {"type": "string"}},
            "required": ["task_id"],
        },
        "handler": tasks.delete_task,
    },
    "add_task_to_list": {
        "description": "Add an existing task to an additional List.",
        "annotations": _WRITE_IDEMPOTENT,
        "inputSchema": {
            "type": "object",
            "properties": {"list_id": {"type": "string"}, "task_id": {"type": "string"}},
            "required": ["list_id", "task_id"],
        },
        "handler": tasks.add_task_to_list,
    },
    "remove_task_from_list": {
        "description": "Remove a task from a secondary List.",
        "annotations": _DESTRUCTIVE,
        "inputSchema": {
            "type": "object",
            "properties": {"list_id": {"type": "string"}, "task_id": {"type": "string"}},
            "required": ["list_id", "task_id"],
        },
        "handler": tasks.remove_task_from_list,
    },
    "list_workspaces": {
        "description": "List authorized ClickUp workspaces (teams).",
        "annotations": _READ_ONLY,
        "inputSchema": {"type": "object", "properties": {}},
        "handler": users.list_workspaces,
    },
    "list_members": {
        "description": "List workspace members with IDs, names, emails, and roles.",
        "annotations": _READ_ONLY,
        "inputSchema": {
            "type": "object",
            "properties": {"team_id": {"type": "string"}},
        },
        "handler": users.list_members,
    },
    "manage_task_assignees": {
        "description": "Add or remove assignees (user IDs) on a ClickUp task.",
        "annotations": _WRITE_IDEMPOTENT,
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string"},
                "add": {"type": "array", "items": {"type": "integer"}},
                "remove": {"type": "array", "items": {"type": "integer"}},
            },
            "required": ["task_id"],
        },
        "handler": users.manage_task_assignees,
    },
    "list_spaces": {
        "description": "List Spaces in a ClickUp workspace.",
        "annotations": _READ_ONLY,
        "inputSchema": {"type": "object", "properties": {"team_id": {"type": "string"}}},
        "handler": spaces.list_spaces,
    },
    "get_workspace_hierarchy": {
        "description": "Get the full Spaces -> Folders -> Lists hierarchy for a workspace in one call.",
        "annotations": _READ_ONLY,
        "inputSchema": {"type": "object", "properties": {"team_id": {"type": "string"}}},
        "handler": spaces.get_workspace_hierarchy,
    },
    "create_space": {
        "description": "Create a new Space in a ClickUp workspace.",
        "annotations": _WRITE_NON_IDEMPOTENT,
        "inputSchema": {
            "type": "object",
            "properties": {"name": {"type": "string"}, "team_id": {"type": "string"}},
            "required": ["name"],
        },
        "handler": spaces.create_space,
    },
    "update_space": {
        "description": "Rename an existing Space.",
        "annotations": _WRITE_IDEMPOTENT,
        "inputSchema": {
            "type": "object",
            "properties": {"space_id": {"type": "string"}, "name": {"type": "string"}},
            "required": ["space_id", "name"],
        },
        "handler": spaces.update_space,
    },
    "delete_space": {
        "description": "Delete a Space by ID.",
        "annotations": _DESTRUCTIVE,
        "inputSchema": {
            "type": "object",
            "properties": {"space_id": {"type": "string"}},
            "required": ["space_id"],
        },
        "handler": spaces.delete_space,
    },
    "list_folders": {
        "description": "List Folders in a Space.",
        "annotations": _READ_ONLY,
        "inputSchema": {
            "type": "object",
            "properties": {"space_id": {"type": "string"}},
            "required": ["space_id"],
        },
        "handler": folders.list_folders,
    },
    "create_folder": {
        "description": "Create a Folder inside a Space.",
        "annotations": _WRITE_NON_IDEMPOTENT,
        "inputSchema": {
            "type": "object",
            "properties": {"space_id": {"type": "string"}, "name": {"type": "string"}},
            "required": ["space_id", "name"],
        },
        "handler": folders.create_folder,
    },
    "update_folder": {
        "description": "Rename a Folder.",
        "annotations": _WRITE_IDEMPOTENT,
        "inputSchema": {
            "type": "object",
            "properties": {"folder_id": {"type": "string"}, "name": {"type": "string"}},
            "required": ["folder_id", "name"],
        },
        "handler": folders.update_folder,
    },
    "delete_folder": {
        "description": "Delete a Folder by ID.",
        "annotations": _DESTRUCTIVE,
        "inputSchema": {
            "type": "object",
            "properties": {"folder_id": {"type": "string"}},
            "required": ["folder_id"],
        },
        "handler": folders.delete_folder,
    },
    "list_lists": {
        "description": "List Lists in a Folder or Space.",
        "annotations": _READ_ONLY,
        "inputSchema": {
            "type": "object",
            "properties": {"folder_id": {"type": "string"}, "space_id": {"type": "string"}},
        },
        "handler": lists.list_lists,
    },
    "create_list": {
        "description": "Create a List inside a Folder or Space.",
        "annotations": _WRITE_NON_IDEMPOTENT,
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "folder_id": {"type": "string"},
                "space_id": {"type": "string"},
            },
            "required": ["name"],
        },
        "handler": lists.create_list,
    },
    "update_list": {
        "description": "Rename a List.",
        "annotations": _WRITE_IDEMPOTENT,
        "inputSchema": {
            "type": "object",
            "properties": {"list_id": {"type": "string"}, "name": {"type": "string"}},
            "required": ["list_id", "name"],
        },
        "handler": lists.update_list,
    },
    "delete_list": {
        "description": "Delete a List by ID.",
        "annotations": _DESTRUCTIVE,
        "inputSchema": {
            "type": "object",
            "properties": {"list_id": {"type": "string"}},
            "required": ["list_id"],
        },
        "handler": lists.delete_list,
    },
    "get_comments": {
        "description": "Get comments on a task.",
        "annotations": _READ_ONLY,
        "inputSchema": {
            "type": "object",
            "properties": {"task_id": {"type": "string"}},
            "required": ["task_id"],
        },
        "handler": comments.get_comments,
    },
    "create_comment": {
        "description": "Add a comment to a task.",
        "annotations": _WRITE_NON_IDEMPOTENT,
        "inputSchema": {
            "type": "object",
            "properties": {"task_id": {"type": "string"}, "comment_text": {"type": "string"}},
            "required": ["task_id", "comment_text"],
        },
        "handler": comments.create_comment,
    },
    "update_comment": {
        "description": "Update an existing comment's text or resolved state.",
        "annotations": _WRITE_IDEMPOTENT,
        "inputSchema": {
            "type": "object",
            "properties": {
                "comment_id": {"type": "string"},
                "comment_text": {"type": "string"},
                "resolved": {"type": "boolean"},
            },
            "required": ["comment_id", "comment_text"],
        },
        "handler": comments.update_comment,
    },
    "delete_comment": {
        "description": "Delete a comment by ID.",
        "annotations": _DESTRUCTIVE,
        "inputSchema": {
            "type": "object",
            "properties": {"comment_id": {"type": "string"}},
            "required": ["comment_id"],
        },
        "handler": comments.delete_comment,
    },
    "create_checklist": {
        "description": "Create a checklist on a ClickUp task.",
        "annotations": _WRITE_NON_IDEMPOTENT,
        "inputSchema": {
            "type": "object",
            "properties": {"task_id": {"type": "string"}, "name": {"type": "string"}},
            "required": ["task_id", "name"],
        },
        "handler": checklists.create_checklist,
    },
    "create_checklist_item": {
        "description": "Add an item to a ClickUp checklist.",
        "annotations": _WRITE_NON_IDEMPOTENT,
        "inputSchema": {
            "type": "object",
            "properties": {
                "checklist_id": {"type": "string"},
                "name": {"type": "string"},
                "assignee": {"type": "integer"},
            },
            "required": ["checklist_id", "name"],
        },
        "handler": checklists.create_checklist_item,
    },
    "update_checklist_item": {
        "description": "Update or resolve/unresolve a checklist item.",
        "annotations": _WRITE_IDEMPOTENT,
        "inputSchema": {
            "type": "object",
            "properties": {
                "checklist_id": {"type": "string"},
                "checklist_item_id": {"type": "string"},
                "name": {"type": "string"},
                "resolved": {"type": "boolean"},
                "assignee": {"type": "integer"},
            },
            "required": ["checklist_id", "checklist_item_id"],
        },
        "handler": checklists.update_checklist_item,
    },
    "delete_checklist": {
        "description": "Delete a checklist by ID.",
        "annotations": _DESTRUCTIVE,
        "inputSchema": {
            "type": "object",
            "properties": {"checklist_id": {"type": "string"}},
            "required": ["checklist_id"],
        },
        "handler": checklists.delete_checklist,
    },
    "list_space_tags": {
        "description": "List all tags defined in a Space.",
        "annotations": _READ_ONLY,
        "inputSchema": {
            "type": "object",
            "properties": {"space_id": {"type": "string"}},
            "required": ["space_id"],
        },
        "handler": tags_fields.list_space_tags,
    },
    "add_tag_to_task": {
        "description": "Add a tag to a task.",
        "annotations": _WRITE_IDEMPOTENT,
        "inputSchema": {
            "type": "object",
            "properties": {"task_id": {"type": "string"}, "tag_name": {"type": "string"}},
            "required": ["task_id", "tag_name"],
        },
        "handler": tags_fields.add_tag_to_task,
    },
    "remove_tag_from_task": {
        "description": "Remove a tag from a task.",
        "annotations": _DESTRUCTIVE,
        "inputSchema": {
            "type": "object",
            "properties": {"task_id": {"type": "string"}, "tag_name": {"type": "string"}},
            "required": ["task_id", "tag_name"],
        },
        "handler": tags_fields.remove_tag_from_task,
    },
    "get_list_custom_fields": {
        "description": "Get accessible Custom Fields for a List.",
        "annotations": _READ_ONLY,
        "inputSchema": {
            "type": "object",
            "properties": {"list_id": {"type": "string"}},
            "required": ["list_id"],
        },
        "handler": tags_fields.get_list_custom_fields,
    },
    "set_custom_field_value": {
        "description": "Set a Custom Field value on a task.",
        "annotations": _WRITE_IDEMPOTENT,
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string"},
                "field_id": {"type": "string"},
                "value": {},
            },
            "required": ["task_id", "field_id", "value"],
        },
        "handler": tags_fields.set_custom_field_value,
    },
    "get_time_entries": {
        "description": "Get time tracking entries in a workspace.",
        "annotations": _READ_ONLY,
        "inputSchema": {
            "type": "object",
            "properties": {
                "team_id": {"type": "string"},
                "assignee": {"type": "integer"},
                "start_date": {"type": ["string", "integer"]},
                "end_date": {"type": ["string", "integer"]},
            },
        },
        "handler": time_tracking.get_time_entries,
    },
    "create_time_entry": {
        "description": "Create a manual time tracking entry.",
        "annotations": _WRITE_NON_IDEMPOTENT,
        "inputSchema": {
            "type": "object",
            "properties": {
                "duration_ms": {"type": "integer", "description": "Duration in milliseconds"},
                "team_id": {"type": "string"},
                "task_id": {"type": "string"},
                "start_date": {"type": ["string", "integer"]},
                "description": {"type": "string"},
            },
            "required": ["duration_ms"],
        },
        "handler": time_tracking.create_time_entry,
    },
    "start_time_entry": {
        "description": "Start a running timer in a workspace (optionally linked to a task).",
        "annotations": _WRITE_NON_IDEMPOTENT,
        "inputSchema": {
            "type": "object",
            "properties": {
                "team_id": {"type": "string"},
                "task_id": {"type": "string"},
                "description": {"type": "string"},
            },
        },
        "handler": time_tracking.start_time_entry,
    },
    "stop_time_entry": {
        "description": "Stop the currently running timer in a workspace.",
        "annotations": _WRITE_IDEMPOTENT,
        "inputSchema": {
            "type": "object",
            "properties": {"team_id": {"type": "string"}},
        },
        "handler": time_tracking.stop_time_entry,
    },
    "delete_time_entry": {
        "description": "Delete a time tracking entry by ID.",
        "annotations": _DESTRUCTIVE,
        "inputSchema": {
            "type": "object",
            "properties": {"timer_id": {"type": "string"}, "team_id": {"type": "string"}},
            "required": ["timer_id"],
        },
        "handler": time_tracking.delete_time_entry,
    },
    "search_docs": {
        "description": "Search ClickUp Docs (v3 API) in a workspace.",
        "annotations": _READ_ONLY,
        "inputSchema": {
            "type": "object",
            "properties": {"workspace_id": {"type": "string"}, "query": {"type": "string"}},
        },
        "handler": docs.search_docs,
    },
    "get_doc": {
        "description": "Get metadata for a ClickUp Doc (v3 API).",
        "annotations": _READ_ONLY,
        "inputSchema": {
            "type": "object",
            "properties": {"doc_id": {"type": "string"}, "workspace_id": {"type": "string"}},
            "required": ["doc_id"],
        },
        "handler": docs.get_doc,
    },
    "get_doc_pages": {
        "description": "Get all pages inside a ClickUp Doc (v3 API).",
        "annotations": _READ_ONLY,
        "inputSchema": {
            "type": "object",
            "properties": {"doc_id": {"type": "string"}, "workspace_id": {"type": "string"}},
            "required": ["doc_id"],
        },
        "handler": docs.get_doc_pages,
    },
    "create_doc": {
        "description": "Create a new ClickUp Doc (v3 API).",
        "annotations": _WRITE_NON_IDEMPOTENT,
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "workspace_id": {"type": "string"},
                "parent_id": {"type": "string"},
                "parent_type": {"type": "integer"},
            },
            "required": ["name"],
        },
        "handler": docs.create_doc,
    },
}

PROMPT_REGISTRY: dict[str, dict[str, Any]] = {
    "daily_standup": {
        "description": "Summarize open, due-soon, and recently updated tasks for a daily standup.",
        "arguments": [{"name": "team_id", "description": "Optional workspace ID", "required": False}],
        "template": "Use `list_workspaces`, `get_workspace_hierarchy`, and `search_tasks` (with `team_id={team_id}`) to summarize tasks due today, overdue tasks, and tasks currently in progress.",
    },
    "sprint_triage": {
        "description": "Review unassigned or high-priority tasks in a List.",
        "arguments": [{"name": "list_id", "description": "ClickUp List ID", "required": True}],
        "template": "Use `get_tasks(list_id='{list_id}')` and `list_members` to identify unassigned or urgent/high-priority tasks and suggest owners.",
    },
}


async def _run_with_client(client: Any, handler: ToolHandler, arguments: dict[str, Any]) -> dict[str, Any]:
    if hasattr(client, "__aenter__") and hasattr(client, "__aexit__"):
        async with client:
            return await handler(client, **arguments)
    return await handler(client, **arguments)


async def handle_mcp_request(payload: dict[str, Any], *, clickup_token: str) -> dict[str, Any] | None:
    """Dispatch an incoming MCP JSON-RPC 2.0 request. Returns None for notifications."""
    has_id = "id" in payload and payload.get("id") is not None
    req_id = payload.get("id")
    method = payload.get("method", "")
    params = payload.get("params") or {}

    if method.startswith("notifications/") or (not has_id and method == "initialized"):
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": params.get("protocolVersion", "2025-03-26"),
                "capabilities": {"tools": {}, "prompts": {}, "resources": {}},
                "serverInfo": {"name": "clickup-mcp-server", "version": "0.2.0"},
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        tools_list = [
            {
                "name": name,
                "description": spec["description"],
                "inputSchema": spec["inputSchema"],
                "annotations": spec.get("annotations", {}),
            }
            for name, spec in TOOL_REGISTRY.items()
        ]
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": tools_list}}

    if method == "prompts/list":
        prompts_list = [
            {
                "name": name,
                "description": spec["description"],
                "arguments": spec["arguments"],
            }
            for name, spec in PROMPT_REGISTRY.items()
        ]
        return {"jsonrpc": "2.0", "id": req_id, "result": {"prompts": prompts_list}}

    if method == "prompts/get":
        prompt_name = params.get("name", "")
        spec = PROMPT_REGISTRY.get(prompt_name)
        if not spec:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": f"Unknown prompt: {prompt_name}"},
            }
        prompt_args = params.get("arguments") or {}
        text = spec["template"].format(
            team_id=prompt_args.get("team_id", "default"),
            list_id=prompt_args.get("list_id", ""),
        )
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "description": spec["description"],
                "messages": [{"role": "user", "content": {"type": "text", "text": text}}],
            },
        }

    if method == "resources/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "resources": [
                    {
                        "uri": "clickup://workspaces",
                        "name": "ClickUp Workspaces",
                        "description": "Authorized ClickUp workspaces for the configured token.",
                        "mimeType": "application/json",
                    }
                ]
            },
        }

    if method == "resources/read":
        uri = params.get("uri", "")
        if uri == "clickup://workspaces":
            try:
                client = ClickUpClient(clickup_token)
                data = await _run_with_client(client, users.list_workspaces, {})
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "contents": [
                            {"uri": uri, "mimeType": "application/json", "text": json.dumps(data)}
                        ]
                    },
                }
            except ClickUpMCPError as exc:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32000, "message": exc.message, "data": exc.to_dict()},
                }
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32602, "message": f"Unknown resource URI: {uri}"},
        }

    if method == "tools/call":
        tool_name = params.get("name", "")
        spec = TOOL_REGISTRY.get(tool_name)
        if not spec:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Unknown tool: {tool_name}"},
            }
        try:
            validated_args = validate_tool_arguments(params.get("arguments"), spec["inputSchema"])
            client = ClickUpClient(clickup_token)
            result = await _run_with_client(client, spec["handler"], validated_args)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(result)}],
                    "isError": False,
                },
            }
        except ClickUpMCPError as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(exc.to_dict())}],
                    "isError": True,
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }
