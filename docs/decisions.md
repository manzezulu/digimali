# Design Decisions

This document records the significant design decisions, the alternatives
considered, and the trade-offs.

## 1. Architecture: layered + MCP external service

**Chosen:** Layered architecture (presentation → business → persistence →
database) with the MCP server as an external service over Streamable HTTP.
**Alternative:** monolithic single-process app.
**Why:** the brief's integration flow has distinct responsibilities; the
layered pattern makes each layer independently testable; the MCP server and DigiMali API are independent
services with defined interfaces.
**Trade-off:** more files and indirection than a monolith.

## 2. Frontend: Django templates + Bootstrap

**Chosen:** Django templates with Bootstrap 5 (CDN) and a small custom CSS block.
**Alternative:** React SPA.
**Why:** the brief says a simple, functional UI is sufficient and end-to-end
behaviour matters more than styling; no separate build/deploy.
**Trade-off:** less interactive than React.

## 3. Database: SQLite local / PostgreSQL deployed

**Chosen:** SQLite for local development, PostgreSQL for deployment.
**Why:** brief suggests both; SQLite needs zero setup; PostgreSQL is
production-grade.
**Trade-off:** small SQL differences; test on PostgreSQL before production.

## 4. AI model: rule-based tool selection

**Chosen:** a rule-based `choose_tool` in `agent/service.py` that maps keywords
("balance", "transaction", "profile", "afford", "purchase") to tool name and
arguments.
**Alternative:** a hosted LLM.
**Why:** brief says "AI model: any"; a rule-based mapper is deterministic,
needs no API key, and cannot hallucinate a purchase. Every tool execution
still goes through the MCP client to the MCP server - which is what the brief
requires.
**Trade-off:** less "AI-like"; an LLM would replace only `choose_tool`, not
the MCP architecture or the client.

## 5. MCP transport: Streamable HTTP

**Chosen:** Streamable HTTP, `FastMCP(host="0.0.0.0", port=8001, stateless_http=True)`.
**Why:** mandated by the brief; allows the MCP server to be a network service
the Django app can reach by URL; `stateless_http=True` because the tools do
not require session continuity and it removes the SDK's SSE teardown log noise.
**Trade-off:** no per-session state - the tools do not need it.

## 6. MCP tools: five, JSON-string returns, token redaction

- Five tools: `get_merchant_profile`, `get_wallet_balance`,
  `get_transaction_history`, `validate_purchase`, `purchase_electricity`.
- Tools return JSON strings (via `_to_json`) because FastMCP validates the
  return value against the `-> str` annotation.
- `get_merchant_profile` redacts `tokens[].token` to `***REDACTED***` before
  returning - the agent does not need the raw token, and this prevents
  accidental exposure in chat transcripts and screenshots.

## 7. Credential handling

- All secrets in `.env` (git-ignored); `.env.example` committed with empty
  values.
- `git log --all -- .env` is empty; `git grep -n "tk-NZj"` is empty.
- `DIGIMALI_API_KEY` is the raw token (no `Token ` prefix); the client adds
  the prefix.
- `DIGIMALI_PASSWORD` is read only for `fetch-profile`; never stored.
- No logs of tokens or the `Authorization` header.

## 8. Authentication variants

- **Token header** `Authorization: Token <token>` for most endpoints (per
  DigiMali auth/endpoints docs).
- **Profile exception:** `POST /api/v1/fetch-profile` authenticates with
  email + password in the JSON body and **no token header** (per the profile
  docs page). The client follows the specific page.
- **Local app auth:** the dashboard and chat require `X-Merchant-Secret`
  matching `Merchant.api_secret`. The secret is provided once via
  `?secret=<secret>` and stored in the Django session.

## 9. Environment

- Development endpoint `https://stage-api.digimali.co.za` (confirmed in the
  auth/endpoints docs).
- `DIGIMALI_ENV=mock` switches the factory to `MockDigiMaliClient` for tests.
- `MCP_SERVER_URL` is `http://localhost:8001/mcp` in `.env`;
  `docker-compose.yml` overrides it to `http://mcp:8001/mcp` for the `web`
  container.
- `DJANGO_DEBUG` and `DJANGO_ALLOWED_HOSTS` are read from the environment.
- Django sessions use the default DB backend, so the pending purchase and
  merchant secret survive restarts and are visible across workers.

## 10. Transaction integrity: confirmation gate

- `purchase_electricity` accepts `confirmed: bool = False`; the MCP tool
  raises if `confirmed` is false, and `vending/services.py` enforces the same
  gate.
- `execute_purchase` uses `transaction.atomic()` around the Purchase +
  Transaction writes.
- The `Purchase` status lifecycle is `pending → confirmed/failed`.
- `Purchase.digimali_reference` is set to the upstream `id` from the vend
  response.

## 11. Idempotency: PurchaseKey + session pop

- When the agent returns a confirmation prompt, `chat` stores
  `{"amount", "meter_no", "key"}` in the session (`key = str(uuid.uuid4())`).
- On `confirm`, `PurchaseKey.objects.create(key=...)` is called inside a
  transaction **before** the vend. The unique constraint on `PurchaseKey.key`
  means a second attempt with the same key raises `IntegrityError`, which is
  caught and returns "already processed".
- The session `pending_purchase` is popped on confirm, so a second `confirm`
  finds nothing pending and returns "There is no pending purchase to confirm."
- **Why both:** session pop covers the single-browser flow; the DB unique
  constraint covers concurrent tabs, retries, and lost responses.
- **Not covered:** a direct MCP tool call with `confirmed=True` from the
  Inspector is an authorised vendor call and will vend - that is expected.
- **Recovery:** `track_vend(merchant_id)` (`GET /api/v1/track/{merchant_id}`)
  is the documented recovery path for an in-flight vend.

## 12. Partial failure (A12)

The vend executes on DigiMali (the system of record); the local
Purchase/Transaction write happens after. If the local write fails (disk,
crash), the vend is still recorded upstream. The dashboard reads
`GET /api/v1/meter/vend` on each load, so the vend reappears from the upstream
ledger. The local DB is a mirror, not the source of truth.

## 13. Advisory vs authoritative validation (A14)

`validate_purchase` uses `merchant-confirm-customer`'s `min_vend_config` /
`max_vend_config`. That endpoint reported `min=20000, max=50` for meter
`02378989876` (min > max - a sandbox data anomaly). The vend endpoint
(`POST /api/v1/meter/vend`) does not enforce those bounds and accepted R200.
`validate_purchase` is advisory; the vend endpoint is authoritative. The
service treats the vend response as final.

## 14. 30-day default date window

DigiMali's `GET /api/v1/meter/vend` requires either `date` OR
`start_date_time` + `end_date_time` (confirmed by a 400 from the API). When
the caller provides neither, the client defaults to the last 30 days so
"show me my recent transactions" works out of the box.

## 15. Data constraints

- `Wallet.merchant` is `OneToOneField` - one wallet per merchant (DB-level).
- `Wallet.balance >= 0` `CheckConstraint`.
- `Purchase.status ∈ {pending, confirmed, failed}` `CheckConstraint`.
- `Purchase.digimali_reference` is nullable-unique + indexed.
- `Transaction.reference` is unique.
- `PurchaseKey.key` is unique.
- Django 6.1 uses `CheckConstraint(condition=...)` (not `check=`, which was
  removed in Django 6.0).

## 16. Authorisation (cross-merchant access)

- `merchant_auth_required` decorator validates `X-Merchant-Secret` (header),
  `?secret=` (query), or `request.session["merchant_secret"]` against
  `Merchant.api_secret`.
- Unauthenticated → 401; unknown merchant → 404.
- The secret is generated at seed time with `secrets.token_urlsafe(32)` and
  backfilled for existing merchants.
- The template embeds `merchant_secret` in the rendered JS for the merchant's
  own session; `fetch` sends `X-Merchant-Secret`.
- **Trade-off:** acceptable for the sandbox (served over the authenticated
  session to the merchant's browser). Production would map
  `django.contrib.auth.User` to `Merchant` via `OneToOneField` and use
  `@login_required` + ownership check.

## 17. Testing strategy

- **Unit:** `digimali_client` (auth header, 402/403/204, validation, date
  defaults, profile body auth, mock mode).
- **Integration:** models (Decimal, unique reference), purchase logic
  (confirmation gate, zero/negative), wallet view, MCP tool registration,
  auth, constraints.
- **Mock mode:** tests set `DIGIMALI_ENV=mock` so they never hit the real API.
- **Manual:** MCP Inspector (five tools), five acceptance prompts in chat,
  DB check after purchase.
- **Known benign log:** `anyio.ClosedResourceError` in the MCP SSE writer -
  the SDK's teardown race after the request already returned 200 OK. Removed
  in practice by `stateless_http=True`.

## 18. What is not implemented (optional extensions from the brief)

Multi-tenant architecture, MCP OAuth, async transactions, caching,
observability, MCP resources/prompts/interactive apps, AWS/IaC/CI-CD. The
brief explicitly deprioritises these. They are next steps, not gaps.
