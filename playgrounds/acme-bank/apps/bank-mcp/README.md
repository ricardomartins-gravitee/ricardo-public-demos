# acme-bank-plus-mcp

## What it is

The MCP server of ACME Bank: accounts, cards, transfers and public banking information, as tools an AI agent can
call. It is built with the official `mcp` SDK. Account tools do not keep the accounts. They call the account API
with the bearer token on the request, and that API decides who the caller is. Public tools (rates, a loan, branches)
are answered here. Compose does not publish a host port: the gateway, the web app and the direct assistant reach it
on the container network. The one route that is not MCP, `POST /admin/reset`, asks for a token and then asks the
account API to put the ledger back (see Admin route).

- MCP over Streamable HTTP at `/` (stateless, JSON answers), protocol versions 2026-07-28 and 2025-11-25
- `GET /health` answers `{"status": "ok"}`
- `POST /admin/reset` puts the data back to its start (see Data), for whoever sends the `X-Admin-Token` header
- Server name `ACME Bank MCP`: the catalog derives the slug `acme-bank-mcp` from it, and every authorization id
  (`MCPServer::acme-bank-mcp`, `acme-bank-mcp.<tool>`) from the slug. Renaming the server renames them all.

## Tools

| Tool | Arguments | What it does |
|---|---|---|
| `list_accounts` | `customer_id` | Accounts of a customer, from the account API |
| `get_balance` | `account_id` | Balance of one account, from the account API |
| `list_transactions` | `account_id`, `limit` (10), `category` | Latest transactions, from the account API |
| `transfer_funds` | `from_account`, `to_account`, `amount`, `reference` | Moves EUR between two accounts, on the account API |
| `freeze_card` | `card_id`, `reason` | Freezes a card, on the account API |
| `get_exchange_rate` | `base` (the currency the amount is in), `quote`, `amount` | Rate between two of EUR, USD, GBP, CHF, JPY, CAD, SEK, and `converted`: the `amount` in `base` as an amount in `quote`, to two decimals (1 for the plain rate) |
| `simulate_loan` | `amount`, `years`, `annual_rate_percent` (4.2) | Monthly payment and total cost |
| `find_branches` | `city` | Branches of a city with address and opening hours |

Prompts: `summarize_spending(account_id, month)`, `dispute_charge(transaction_id)`.
Resources: `acme://policies/fees` and `acme://policies/card-security`, in Markdown. Their text, `policies.py`, is
also what the playground's two knowledge documents say, character for character: a test of the seeder compares them,
so a change goes into all three.

The tool descriptions are tuned: they say what a small local model needs to pick the right tool and to fill its
arguments (a default it cannot see, how to name a currency pair, when to call `list_accounts` first). They give an id
as an example (`ACC-1001`) and leave the id arguments without a description of their own in the schema: a model given
the id format alone, or a schema that describes each id, asks the customer which account they meant instead of calling
a tool. The tests pin the text the model reads. After a change, chat the guide's example questions with Ace and the
guard rails on, then take the new digests.

**Money arguments are strict**: `amount` must be a JSON number above zero. `"12000"` is refused, where the SDK would
otherwise read it as 12000.0 while a gateway rule that reads the raw request sees a string. The account API enforces
funds, never limits: the limits (EUR 10,000 for anyone, EUR 500 for an agent acting for a customer) belong to the gateway.

**The exchange tool does the sum.** A small model that is given only a rate multiplies it badly, so
`get_exchange_rate` takes the amount and answers `converted`. The amount is required (1 for the plain rate): a model
leaves an optional argument out. For 2,500 EUR in USD the answer is:

```json
{"base": "EUR", "quote": "USD", "rate": 1.0842, "converted": 2710.5, "date": "2026-10-01"}
```

It converts with the exact rate, not the one rounded to four decimals that it shows. The gateway's policies judge an
`amount` only for `transfer_funds`, so this tool changes no decision.

## Who may reach it by which name

Compose does not publish a host port. A call still needs a `Host` from `ALLOWED_HOSTS` (`421` otherwise: the DNS
rebinding trick, a hostile name that points at this machine, sends its own name), an `Origin` from the same names when
a browser sends one (`403`), and a JSON body (`400` for the plain text a page can send without asking the browser's
leave). The Compose file adds the service's own name, `acme-bank-plus-mcp`, which is how the gateway and the other
containers reach it; give your own host name in `ALLOWED_HOSTS` when the gateway reaches it by another. Who the caller
is is the account API's question, asked with the bearer token on the request. `/health` and the admin route are not
MCP: `/admin/reset` has its token.

## Admin route

`POST /admin/reset` is not MCP: it answers `403` unless the `X-Admin-Token` header equals `ADMIN_TOKEN`, and always when
the server has no token. A token that passes is sent on to the account API, which holds the ledger and checks it again.
If that API does not reset, this route answers `502`. The gateway's MCP proxy answers `404` to every path but its root
(its first flow, `Only the MCP endpoint`), so a signed-in customer cannot reach the route through it. The bank's web
app (acme-bank-plus-web) is the one that holds the token, and it calls this route on the container network. A refused
call is logged, without the token it carried.

## Data

The accounts, cards and balances live in the account API. This server does not keep them. The starting data, and what
`POST /admin/reset` restores, is described in the [account API](../bank-api/README.md). Rates, loans and branches are
answered here, from `public_data.py`.

## Environment

| Variable | Meaning | Default |
|---|---|---|
| `HTTP_PORT` | Port the server listens on, on every interface | `8000` |
| `ALLOWED_HOSTS` | Names the server is reached by, comma separated, without port: the `Host` of a call, and the `Origin` of a browser's | `localhost,127.0.0.1,[::1]` |
| `ACCOUNTS_URL` | The account API. Account tools forward the caller's bearer token there | `http://acme-bank-plus-accounts:8000` |
| `ADMIN_TOKEN` | What `POST /admin/reset` asks for in `X-Admin-Token`, then forwards; without it the route refuses every call | none |

## Run

```bash
docker build -q -t acme-bank-plus-mcp . && docker run --rm -e ACCOUNTS_URL=http://host.docker.internal:8001 -p 127.0.0.1:8000:8000 acme-bank-plus-mcp   # MCP at http://localhost:8000/
```

The playground itself does not publish this port. The line above is for running the process on its own, against an
account API you can reach.

The log has one line per MCP request, naming the tool, the prompt or the resource and how it went, never its arguments:
`tools/call get_balance -> ok in 1 ms (protocol 2026-07-28)`.

## Tests

`make test-apps` from the repository root runs the tests of every app in its image. For this app alone, from this folder:

```bash
docker build -q -t bank-mcp-test . && docker run --rm --entrypoint python bank-mcp-test -m unittest discover -s tests -t .
```

Without Docker, in a Python 3.15 virtual environment with the pins of `requirements.txt`:
`python -m unittest discover -s tests -t .` from this folder.
