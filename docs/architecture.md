# Architecture

## Pattern

Layered architecture (presentation → business → persistence → database) with
the MCP server as an external service over Streamable HTTP. Each layer is
independently testable, and `mcp_server` and the DigiMali REST API are
independent services with defined interfaces.

## Integration flow

```
browser
  → django_backend (agent.service.handle_message)
  → mcp_client
  → mcp_server
  → digimali_client
  → digimali_rest_api (development)
```

## Components

| Component | Path | Responsibility |
|---|---|---|
| `mysite` | `mysite/` | Django project: settings, root URLs, WSGI |
| `merchants` | `merchants/` | Merchant, Wallet, Transaction models; DRF views; seed command |
| `vending` | `vending/` | Purchase and PurchaseKey models; purchase service; confirmation gate |
| `agent` | `agent/` | `choose_tool`, `summarise`, `handle_message`, `mcp_client`, dashboard/chat views |
| `mcp_server` | `mcp_server/` | FastMCP server, five tools, JSON-string returns, token redaction |
| `digimali_client` | `digimali_client/` | HTTP client, auth, error handling, mock mode, date defaults |
| `templates` | `templates/` | Dashboard UI |
| `tests` | `tests/` | Client, models, logic, views, MCP tools, auth, constraints, config |

## Layers

| Layer | In DigiMali |
|---|---|
| Presentation | `dashboard` + `chat_ui` (Django templates + Bootstrap 5) |
| Business | Django views, DRF serializers, `agent` orchestration, `purchase_logic` |
| Persistence | `django_orm` (Django models / ORM) |
| Database | SQLite (local) / PostgreSQL (deployed) |
| External service | `mcp_client` → `mcp_server` → `digimali_rest_api` |

## Block diagram

```
┌────────────────────────────────────────────────────────────────┐
│ digimali_web_app (django, port 8000)                           │
├────────────────────────────────────────────────────────────────┤
│ presentation : dashboard | chat_ui                             │
│ business     : views (drf) | agent | purchase_logic            │
│ persistence  : django_orm (models)                             │
│ database     : sqlite (local) | postgresql (deployed)          │
├────────────────────────────────────────────────────────────────┤
│ mcp_client   : agent/mcp_client.py                             │
└────────────────────────────────────────────────────────────────┘
                                 │
                                 │ streamable http (/mcp)
                                 ▼
┌────────────────────────────────────────────────────────────────┐
│ mcp_server (port 8001, fastmcp, 5 tools)                       │
├────────────────────────────────────────────────────────────────┤
│ tools.py → digimali_client (auth, errors, mock mode)           │
└────────────────────────────────────────────────────────────────┘
                                 │
                                 │ https + token
                                 ▼
┌────────────────────────────────────────────────────────────────┐
│ digimali_rest_api (external)                                   │
│ stage-api.digimali.co.za                                       │
└────────────────────────────────────────────────────────────────┘
```

## Use case diagram

```mermaid
flowchart LR
  merchant(["Merchant"])
  digimali_api(["DigiMali API"])

  subgraph digimali_web_app
    uc_dashboard(["View dashboard"])
    uc_chat(["Chat with agent"])
    uc_wallet(["View wallet activity"])
    uc_buy(["Buy vending item"])
    uc_confirm(["Confirm purchase"])
    uc_profile(["View merchant profile"])
  end

  merchant --- uc_dashboard
  merchant --- uc_chat
  merchant --- uc_wallet
  merchant --- uc_buy
  merchant --- uc_profile

  uc_buy -. include .-> uc_confirm

  uc_wallet --- digimali_api
  uc_buy --- digimali_api
  uc_profile --- digimali_api
```

## Schema diagram

> Only `Merchant.api_secret` and the unique `PurchaseKey.key` come from the
> design notes. Other fields are assumptions, so check them against the Django
> models in `merchants/models.py` and `vending/models.py`.

```mermaid
erDiagram
  MERCHANT ||--|| WALLET : owns
  WALLET ||--o{ TRANSACTION : records
  MERCHANT ||--o{ PURCHASE : makes
  PURCHASE ||--o| PURCHASE_KEY : guarded_by

  MERCHANT {
    int id PK
    string name
    string api_secret UK
    datetime created_at
  }
  WALLET {
    int id PK
    int merchant_id FK
    decimal balance
  }
  TRANSACTION {
    int id PK
    int wallet_id FK
    decimal amount
    string tx_type
    datetime created_at
  }
  PURCHASE {
    int id PK
    int merchant_id FK
    string product
    decimal amount
    string status
    datetime created_at
  }
  PURCHASE_KEY {
    int id PK
    int purchase_id FK
    string key UK
    boolean used
  }
```

## Sequence diagram (chat)

```mermaid
sequenceDiagram
  autonumber
  participant browser
  participant agent
  participant mcp_client
  participant mcp_server
  participant digimali_client
  participant digimali_rest_api

  browser->>agent: POST /merchants/id/chat with X-Merchant-Secret
  agent->>agent: verify secret, choose_tool
  alt purchase tool and not confirmed
    agent-->>browser: ask merchant to confirm
  else allowed
    agent->>mcp_client: call_tool
    mcp_client->>mcp_server: tools/call (streamable http)
    mcp_server->>digimali_client: get_client and run tool
    digimali_client->>digimali_rest_api: HTTPS with Authorization Token
    digimali_rest_api-->>digimali_client: JSON response
    digimali_client-->>mcp_server: parsed result
    mcp_server-->>mcp_client: JSON string, token redacted
    mcp_client-->>agent: tool result
    agent->>agent: summarise
    agent-->>browser: JSON reply
  end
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

- **`mcp_server` is a separate service** (`mcp` in Docker Compose). It can be
  tested and demonstrated independently with MCP Inspector.
- **`digimali_client` is the only place that knows the upstream API.** Auth,
  error handling, timeouts, environment switching, and date defaults live
  there.
- **The confirmation gate lives in the service layer** (`vending/services.py`
  and the `chat` view), not only in the MCP tool. Defence in depth.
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
