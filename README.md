# DigiMali - AI-Powered Prepaid Electricity Vending

A merchant-facing web application that lets an authorised merchant interact with
DigiMali capabilities in natural language. The application exposes a genuine
Model Context Protocol (MCP) server with five tools over Streamable HTTP and
calls the DigiMali REST API through an MCP client.

## Integration flow

```
Web app → Django backend / AI agent → MCP client → DigiMali MCP server
        → DigiMali REST API (development endpoint)
```

## Architecture

See [docs/architecture.md](docs/architecture.md).

## Database schema

See [docs/schema.md](docs/schema.md).

## Requirements

- Python 3.12+
- Docker and Docker Compose
- DigiMali sandbox credentials: email, password, API token, user/merchant ID,
  wallet ID

## Installation

```bash
git clone https://github.com/manzezulu/digimali.git
cd digimali
cp .env.example .env
```

Then edit `.env` and fill in the values (see Configuration below).

## Configuration

`.env` keys:

| Key | Description | Example |
|---|---|---|
| `DIGIMALI_API_URL` | DigiMali development endpoint | `https://stage-api.digimali.co.za` |
| `DIGIMALI_API_KEY` | API token (raw value, no `Token ` prefix) | `tk-...` |
| `DIGIMALI_EMAIL` | Registered account email | `merchant@example.com` |
| `DIGIMALI_PASSWORD` | Account password | `...` |
| `DIGIMALI_USER_ID` | Merchant identifier (UUID) | `c468e496-...` |
| `DIGIMALI_WALLET_ID` | Wallet identifier | `...` |
| `DIGIMALI_ENV` | `sandbox` (live) or `mock` (tests) | `sandbox` |
| `DJANGO_SECRET_KEY` | Django secret key | random string |
| `DJANGO_DEBUG` | Django debug flag | `True` |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated allowed hosts | `localhost,127.0.0.1` |
| `MCP_SERVER_URL` | MCP server URL | `http://localhost:8001/mcp` |

**Important:** `.env` is git-ignored. Never commit it. `.env.example` contains
the same keys with empty values and is committed.

`MCP_SERVER_URL` is set to `http://localhost:8001/mcp` in `.env` for local
development. `docker-compose.yml` overrides it to `http://mcp:8001/mcp` for the
`web` container so the Django app reaches the MCP server by Compose service name.

## Running

```bash
docker compose up -d --build
```

Then seed the sandbox merchant and wallet:

```bash
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_sandbox
```

The command prints:

```
Merchant ID:     <merchant-id>
Merchant secret: <merchant-secret>
Open: http://localhost:8000/merchants/<merchant-id>/?secret=<merchant-secret>
```

Open the printed URL. The secret authenticates the merchant and is stored in the
Django session for subsequent requests.

- **Dashboard**: `http://localhost:8000/merchants/<merchant-id>/?secret=<merchant-secret>`
- **MCP server**: `http://localhost:8001/mcp` - connect with MCP Inspector
  (Streamable HTTP)

## Running locally without Docker (optional)

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_sandbox
python manage.py runserver 8000
```

In a second terminal, start the MCP server:

```bash
python -m mcp_server.server
```

`.env` already has `MCP_SERVER_URL=http://localhost:8001/mcp` for this case.

## Testing

```bash
docker compose exec web pytest -v
```

Tests use `DIGIMALI_ENV=mock` (the `MockDigiMaliClient`) so they never hit the
real DigiMali API. See [docs/decisions.md](docs/decisions.md) for the test
strategy.

## API and MCP tool documentation

- [MCP tools](docs/mcp_tools.md) - the five tools, arguments, and examples
- [REST API](docs/api.md) - the Django endpoints

## Design decisions

See [docs/decisions.md](docs/decisions.md).

## Security notes

- Credentials live only in `.env` (git-ignored).
- `get_merchant_profile` redacts `tokens[].token` before returning.
- `purchase_electricity` requires explicit confirmation (`confirmed=True`) and
  is protected by a one-use idempotency key (`PurchaseKey`).
- The dashboard and chat require `X-Merchant-Secret` matching the merchant's
  `api_secret`.
- `git log --all -- .env` is empty; the only token-like string in tests is
  the mock placeholder `"tk-test"`.
