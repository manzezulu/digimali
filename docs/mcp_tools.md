# MCP Tools

All tools are exposed over **Streamable HTTP** at `http://localhost:8001/mcp`.
Authentication to DigiMali is handled internally by `digimali_client` (token
from `.env`; email+password body for profile). Tools return JSON strings.

Connect with **MCP Inspector**: Streamable HTTP → `http://localhost:8001/mcp`
→ toggle on → five tools listed.

---

## `get_merchant_profile`

Retrieve merchant account information for the authenticated user.

- **Arguments:** none
- **Upstream:** `POST /api/v1/fetch-profile` (email + password in body, no
  token header)
- **Returns:** JSON string with `email`, `first_name`, `last_name`, `wallets`,
  `tokens` (token values redacted to `***REDACTED***`)
- **Errors:** `DigiMaliError` on 4xx/5xx

## `get_wallet_balance`

Retrieve the real-time wallet balance.

- **Arguments:** none
- **Upstream:** `GET /api/v1/balance/` (token header)
- **Returns:** JSON string with `balance`, `last_updated_time`,
  `opening_balance`, `threshold`

## `get_transaction_history`

Retrieve and filter historical electricity transactions.

- **Arguments:**
  - `page` (int, default 0)
  - `page_size` (int, default 5, max 10)
  - `start_date_time` (str, optional, ISO 8601)
  - `end_date_time` (str, optional, ISO 8601)
  - `txn_type` (str, optional: `fbe`, `reg`, or `mct`)
- **Upstream:** `GET /api/v1/meter/vend` (token header)
- **Returns:** JSON string with `count`, `next`, `previous`, `results[]`
- **Note:** if no date range is provided, the client defaults to the last 30
  days (DigiMali requires `date` OR `start_date_time`+`end_date_time`).

## `validate_purchase`

Determine whether a proposed purchase can proceed (composite check: meter and
customer validation + balance).

- **Arguments:**
  - `amount` (float, > 0)
  - `meter_no` (str, exactly 11 digits)
- **Upstream:** `POST /api/v1/meter/merchant-confirm-customer` (token header)
  + `GET /api/v1/balance/`
- **Returns:** JSON string with `approved` (bool), `reason`, `balance`,
  `bounds: {min, max}`
- **Note:** `merchant-confirm-customer` is a vendor-only endpoint (403 if not
  a vendor). The sandbox account is a vendor.

## `purchase_electricity`

Execute an authorised and confirmed sandbox purchase.

- **Arguments:**
  - `amount` (float, > 0)
  - `meter_no` (str, exactly 11 digits)
  - `merchant_id` (str, UUID)
  - `confirmed` (bool, default `False` - must be `True` to execute)
- **Upstream:** `POST /api/v1/meter/vend` (token header), body
  `{"amt": amount, "merchant_id": merchant_id, "meter_no": meter_no}`
- **Returns:** JSON string with the vend result (`id`, `status`, `tokens[]`,
  etc.)
- **Security:** without `confirmed=True`, the tool raises
  `ValueError("Purchase must be explicitly confirmed")` and no purchase is
  made.
- **Errors:** 402 raises `DigiMaliInsufficientBalance`; other 4xx/5xx raise
  `DigiMaliError`.

---

## Example: Inspector call for `get_wallet_balance`

```
Tool:   get_wallet_balance
Args:   {}
Result: {
  "balance": 996800.0,
  "last_updated_time": "2026-07-22T07:44:17+02:00",
  "opening_balance": 0.0,
  "threshold": 0.0
}
```
