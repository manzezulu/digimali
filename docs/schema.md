# Database Schema

## Models

### Merchant (`merchants`)

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | PK |
| `merchant_id` | CharField(64) | `unique=True`; DigiMali identifier |
| `name` | CharField(255) | Display name |
| `email` | EmailField | Registered email |
| `api_secret` | CharField(64) | Per-merchant secret for dashboard/chat auth (generated at seed time) |
| `created_at` | DateTimeField | `auto_now_add=True` |

### Wallet (`merchants`)

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | PK |
| `merchant` | **OneToOneField → Merchant** | One wallet per merchant; `on_delete=CASCADE` |
| `balance` | DecimalField(12, 2) | Money; exact decimal |
| `currency` | CharField(3) | Default `"ZAR"` |
| `updated_at` | DateTimeField | `auto_now=True` |

Constraint: `wallet_balance_non_negative` - `balance >= 0`.

### Transaction (`merchants`)

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | PK |
| `merchant` | ForeignKey → Merchant | `on_delete=CASCADE` |
| `type` | CharField(16) | `credit`, `debit`, `purchase` |
| `amount` | DecimalField(12, 2) | Money |
| `meter_number` | CharField(64), nullable | |
| `status` | CharField(16) | `pending`, `confirmed`, `failed` |
| `reference` | CharField(128) | `unique=True`; index + duplicate prevention |
| `created_at` | DateTimeField | `auto_now_add=True` |

Meta: `ordering = ["-created_at"]`.

### Purchase (`vending`)

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | PK |
| `merchant` | ForeignKey → Merchant | `on_delete=CASCADE` |
| `meter_number` | CharField(64) | |
| `amount` | DecimalField(12, 2) | |
| `status` | CharField(16) | `pending`, `confirmed`, `failed` |
| `digimali_reference` | CharField(128) | `unique=True`, `null=True`, `blank=True`, `db_index=True`; upstream vend `id` |
| `created_at` | DateTimeField | `auto_now_add=True` |

Constraint: `purchase_status_valid` - `status ∈ {pending, confirmed, failed}`.

### PurchaseKey (`vending`)

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | PK |
| `key` | CharField(64) | `unique=True`; UUID per intended purchase |
| `merchant_id` | CharField(64) | Merchant identifier |
| `created_at` | DateTimeField | `auto_now_add=True` |

## Relationships

```
Merchant 1-1 Wallet
Merchant 1-* Transaction
Merchant 1-* Purchase
PurchaseKey (idempotency; not FK-linked to Merchant)
```

## Rationale

- **`DecimalField` for money** - floats have binary rounding errors
  (`0.1 + 0.2 ≠ 0.3`); `DecimalField` is exact.
- **`Wallet.merchant` is `OneToOneField`** - enforces one wallet per merchant at
  the DB level, preventing ambiguous lookups.
- **`Wallet.balance >= 0` check** - a local mirror of the DigiMali balance
  should never be negative; the constraint is belt-and-braces.
- **`Transaction.reference` unique** - creates an index for fast lookups and
  prevents duplicate ledger entries.
- **`Purchase.status` check** - makes illegal status values impossible at the
  DB level.
- **`Purchase.digimali_reference` nullable-unique + indexed** - the upstream
  vend `id` is unique when present, but a failed/mocked purchase may have no
  reference (NULL is allowed and multiple NULLs are distinct under unique in
  SQLite/PostgreSQL). The index speeds up reconciliation lookups.
- **`PurchaseKey.key` unique** - one-use idempotency key claimed atomically
  before the vend executes. A second confirm with the same key hits
  `IntegrityError` and is refused.
- **`Transaction` is an append-only ledger** - a lightweight form of event
  sourcing: entries are added, never updated.

## System of record

DigiMali is the **system of record** for the wallet balance and vends. The local
`Wallet` and `Transaction` tables are a **mirror/ledger**. The dashboard reads
the live balance and recent vends from DigiMali on each load, falling back to
local rows when the upstream is unavailable.
