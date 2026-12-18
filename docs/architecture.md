# Architecture

## Pattern

Layered architecture (presentation → business → persistence → database) with
the MCP server as an external service over Streamable HTTP. Each layer is independently testable, and
the MCP server and DigiMali API are independent services with defined
interfaces.

## Integration flow

```
Web app → Django backend / AI agent → MCP client → DigiMali MCP server
        → DigiMali REST API (development)
```

## Components

| Component | Path | Responsibility |
|---|---|---|
| Django project | `mysite/` | Settings, root URLs, WSGI |
| Merchants app | `merchants/` | Merchant, Wallet, Transaction models; DRF views; seed command |
| Vending app | `vending/` | Purchase and PurchaseKey models; purchase service; confirmation gate |
| Agent app | `agent/` | `choose_tool`, `summarise`, `handle_message`, MCP client, dashboard/chat views |
| MCP server | `mcp_server/` | FastMCP server, five tools, JSON-string returns, token redaction |
| DigiMali client | `digimali_client/` | HTTP client, auth, error handling, mock mode, date defaults |
| Templates | `templates/` | Dashboard UI |
| Tests | `tests/` | Client, models, logic, views, MCP tools, auth, constraints, config |

## Layers

| Layer | In DigiMali |
|---|---|
| Presentation | Dashboard + chat UI (Django templates + Bootstrap 5) |
| Business | Django views, DRF serializers, AI agent orchestration, purchase logic |
| Persistence | Django models / ORM |
| Database | SQLite (local) / PostgreSQL (deployed) |
| External service | MCP client → MCP server → DigiMali REST API |

## Block diagram

```
┌──────────────────────────────────────────────┐
│              DIGIMALI WEB APP                │
│  PRESENTATION: Dashboard │ Chat UI           │
│  BUSINESS: Django views/DRF │ Agent │ Purchase logic │
│  PERSISTENCE: Django models (ORM)            │
│  DATABASE: SQLite (local) / PostgreSQL       │
└──────────────────────┬───────────────────────┘
                       │
                       ▼
┌──────────────────┐  Streamable HTTP  ┌──────────────────────────┐
│   MCP CLIENT     │◄─────────────────►│  MCP SERVER (port 8001)  │
└──────────────────┘                   │  5 tools                 │
                                       └────────────┬─────────────┘
                                                    │ HTTPS + Token
                                                    ▼
                                       ┌──────────────────────────┐
                                       │  DIGIMALI REST API       │
                                       │  stage-api.digimali.co.za│
                                       └──────────────────────────┘
```

## Request flow (chat)

1. Browser sends `POST /merchants/<merchant_id>/chat/` with `message` and
   `X-Merchant-Secret`.
2. `agent/views.py:chat` checks the merchant secret, handles the confirmation
   gate and calls `handle_message`.
3. `agent/service.py:handle_message` lists tools via the MCP client, calls
   `choose_tool` (rule-based mapper), optionally enforces the confirmation gate,
   and calls `MCPToolClient.call_tool`.
4. `agent/mcp_client.py` opens a Streamable HTTP session to
   `MCP_SERVER_URL/mcp` and sends a `tools/call` JSON-RPC request.
5. `mcp_server/tools.py` runs the selected tool, which calls
   `digimali_client.get_client()`.
6. `digimali_client/client.py` calls the DigiMali REST API with
   `Authorization: Token <token>` (or email+password body for `fetch-profile`).
7. The response travels back through the same chain; `summarise` formats it
   into readable text and `chat` returns JSON to the browser.

## Key design points

- **MCP server is a separate service** (`mcp` in Docker Compose) - it can be
  tested and demonstrated independently with MCP Inspector.
- **DigiMali client is the only place that knows the upstream API.** Auth,
  error handling, timeouts, environment switching, and date defaults live
  there.
- **Confirmation gate lives in the service layer** (`vending/services.py` and
  the `chat` view), not only in the MCP tool. Defence in depth.
- **Idempotency:** a one-use `PurchaseKey` (DB unique constraint) + session
  `pop`.
- **Authorisation:** `X-Merchant-Secret` matching `Merchant.api_secret`,
  stored in session after the first query-string load.

## Deployment topology

`docker-compose.yml` runs two services:

- `web` - Django on port 8000 (`python manage.py runserver 0.0.0.0:8000`)
- `mcp` - MCP server on port 8001 (`python -m mcp_server.server`)

Both load `.env` and mount the repository as `/code`.
`web` overrides `MCP_SERVER_URL` to `http://mcp:8001/mcp`.
