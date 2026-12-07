# ClickUp MCP Server (Cloudflare Python Workers)

Serverless ClickUp MCP Server built for **Cloudflare Python Workers** (Free plan compatible, **no Docker**, **no VPS**), exposing a remote `/mcp` Streamable HTTP endpoint for ChatGPT Plus and other MCP clients.

## Architecture

- `src/entry.py` — Cloudflare `WorkerEntrypoint` (`/health` and `/mcp`)
- `src/mcp/server.py` — MCP JSON-RPC 2.0 router (`initialize`, `tools/list`, `tools/call`) and tool registry
- `src/mcp/tools/` — Modular ClickUp tools (`tasks.py`, `users.py`, `spaces.py`, `folders.py`, `lists.py`, `comments.py`)
- `src/services/` — `clickup_client.py` (v2/v3 HTTPX client + retries), `auth.py`, `validation.py`
- `src/utils/` — `errors.py`, `response.py`

## Prerequisites

1. Python 3.12+
2. Node.js 20+
3. [`uv`](https://docs.astral.sh/uv/) (`powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`)

## Local Development & Deployment (Without Docker)

```powershell
# 1. Install dependencies & sync Worker environment
uv sync

# 2. Run unit tests
uv run pytest

# 3. Local Cloudflare Worker dev server
uv run pywrangler dev

# 4. Configure secrets in Cloudflare
npx wrangler secret put CLICKUP_API_TOKEN
npx wrangler secret put MCP_AUTH_TOKEN

# 5. Deploy to Cloudflare Workers
uv run pywrangler deploy
```
