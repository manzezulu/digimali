# REST API (Django)

Base URL: `http://localhost:8000`

All dashboard and chat endpoints require `X-Merchant-Secret` matching the
merchant's `api_secret` (or `?secret=` once, which is then stored in the
session). The DRF API endpoints are read-only helpers used by the dashboard.

---

## `GET /api/merchants/<merchant_id>/wallet/`

Returns the local wallet balance for the merchant.

**Response 200:**

```json
{"balance": "996800.00", "currency": "ZAR", "updated_at": "2026-12-18T09:31:00Z"}
```

**404:** wallet not found for that merchant.

---

## `GET /api/merchants/<merchant_id>/transactions/?limit=5`

Returns recent local transactions for the merchant.

**Response 200:** JSON array of
`{id, type, amount, meter_number, status, reference, created_at}`.

---

## `GET /api/merchants/<merchant_id>/profile/`

Calls DigiMali `POST /api/v1/fetch-profile` and returns the profile (tokens
redacted? the REST endpoint returns the upstream profile; the MCP tool redacts
tokens — see note).

**Response 200:** DigiMali profile JSON.
**502:** upstream `DigiMaliError`.

---

## `GET /merchants/<merchant_id>/`

Renders the dashboard template with:

- live wallet balance (refreshed from DigiMali; falls back to the local mirror)
- recent transactions (from DigiMali `GET /api/v1/meter/vend`, fallback to
  local `Transaction` rows)
- the chat form, Buy form, quick-action chips

Requires `X-Merchant-Secret` / `?secret=`.

---

## `POST /merchants/<merchant_id>/chat/`

Body: `message=<natural language prompt>` (`application/x-www-form-urlencoded`).
Header: `X-Merchant-Secret`.

**Response 200:**

```json
{"reply": "Your wallet balance is 996,800.00 ZAR."}
```

**Behaviour:**

- Normal message → agent selects an MCP tool, calls it via the MCP client, and
  summarises the result.
- Purchase intent → returns a confirmation prompt and stores the pending
  purchase (amount, meter_no, idempotency key) in the session.
- `confirm` / `yes` / `proceed` → claims the `PurchaseKey`, calls
  `purchase_electricity` with `confirmed=True`, records the local Purchase and
  Transaction, returns the vend result.
- `cancel` / `no` / `abort` → clears the pending purchase.
- Confirmation with nothing pending → *"There is no pending purchase to
  confirm."*
- A new purchase while one is pending → *"You already have a pending purchase.
  Reply 'confirm' to proceed or 'cancel' to discard it."*

**Errors:** 400 (missing message), 401 (bad/missing merchant secret), 404
(unknown merchant), 405 (non-POST).
