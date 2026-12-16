# acme-bank-plus-api

## What it is

Two apps from one image. `ROUTES` chooses which one this process serves.

The **open API** is the branches and the exchange rates. It has no customer and asks for no token. Gravitee publishes
its OpenAPI document as the keyless Open API and turns those operations into tools. Compose runs this app as
`acme-bank-plus-api` (`ROUTES=public`) and publishes it on port 8113.

The **account API** is the accounts, the cards and the transfers. Compose runs it as `acme-bank-plus-accounts`
(`ROUTES=accounts`), on the container network only: the keyless gateway does not target it, and it has no host port.
The MCP server calls it and forwards the caller's bearer token. This process asks Access Management whether that
token is live, then allows a customer only their own accounts. A header is not an identity. Leaving `ROUTES` unset
serves both, for a container started on its own.

It is plain Starlette and uvicorn. Unlike the other apps, it does not check the `Host` of a call: the public data is
readable by anyone who can reach that process, and an account route refuses a caller whose token is not that customer.

`openapi.json` is written by hand, in OpenAPI 3.0.3 and not 3.1: Gravitee's tool generator drops the `type` of every
schema it reads from a 3.1 document, so the tools would lose their argument types. The four operation ids are the
names of the tools Gravitee generates, so they and the descriptions are written for a model: change them with care.
The tests keep the document and the routes saying the same thing (paths, parameters, status codes, response shapes).

The rate table and the branches (`public_data.py`) are the same, by value, as the ones of `acme-bank-plus-mcp`: `EUR` is the
pivot and every pair is derived from it. The two apps are separate images, so the numbers are written twice, and both
test suites check the same pairs and digests.

## Endpoints

| Operation | Request | Answer |
|---|---|---|
| `listBranches` | `GET /branches?city=` | `{count, branches[]}`; every branch when `city` is left out, none for an unknown city |
| `getBranch` | `GET /branches/{id}` | One branch; 404 for an unknown id |
| `listRates` | `GET /rates?base=` | `{base, date, rates{}}` of the base currency (EUR by default); 400 for an unsupported base |
| `getRate` | `GET /rates/{base}/{quote}` | `{base, quote, rate, date}`; 404 for an unsupported currency |

Also: `GET /health` answers `{"status": "ok"}` and `GET /openapi.json` serves the OpenAPI 3.0.3 document. Every error
is `{"error": <code>, "message": <text>}`.

The account routes are not in that document. Putting them there would publish them on the keyless plan.

| Request | Who | Answer |
|---|---|---|
| `GET /accounts?customer_id=` | The customer named there, or a teller | That customer's accounts |
| `GET /accounts/{id}` | The customer who owns it, or a teller | Balance of one account |
| `GET /accounts/{id}/transactions?limit&category` | The customer who owns it, or a teller | Latest transactions |
| `POST /transfers` | The customer who owns `from_account` | Moves EUR. The destination is whoever is paid |
| `POST /cards/{id}/freeze` | A teller, with a reason | Freezes the card |
| `POST /admin/reset` | `X-Admin-Token` equal to `ADMIN_TOKEN` | Balances, cards and the transfer counter back to the start |

A missing token is `401` "Sign in to use this." A token Access Management does not accept is `401` "The token is not
valid." Access Management down, or no client configured, is `503`. A customer asking for someone else's accounts is
`403` "A customer sees only their own accounts." A customer using an account the token does not list is `403` "A
customer uses only their own accounts." A customer freezing a card is `403` "Only a teller may freeze a card." A
teller transferring is `403` "A teller does not move a customer's money." Staff is `403` "Staff may not use a
customer's accounts." Amount limits stay on the gateway.

The same at every start. Transaction dates are counted back from the day the container started, and each account has
12 to 15 transactions in groceries, rent, salary, transport, restaurants, subscriptions and utilities (the savings
account has interest and transfers).

| Customer | Accounts | Card | Opening balance (EUR) |
|---|---|---|---|
| `C-1001` Alice Martin | `ACC-1001` checking | `CARD-1001` | 4,820.55 |
| | `ACC-1002` savings | | 15,300.00 |
| `C-2001` Bob Chen | `ACC-2001` checking | `CARD-2001` | 920.10 |
| `C-9001` Traffic Test | `ACC-9001` checking | `CARD-9001` | 25,000.00 |

`C-9001` is not a signed-in user. It is there for the traffic generator, which freezes `CARD-9001` and moves money
to and from `ACC-9001` so the story's cards stay active and its balances stay where the guide says they are. A teller
may read it. No user token owns it.

A transfer changes balances, not the transaction history. `POST /admin/reset` puts balances, cards and the
confirmation counter back; nothing else changes at runtime. The history is fixed data.

## Environment

| Variable | Meaning | Default |
|---|---|---|
| `HTTP_PORT` | Port the server listens on | `8000` |
| `HTTP_HOST` | Address to listen on. Compose sets `0.0.0.0` inside the container. | `127.0.0.1` |
| `ROUTES` | `public`, `accounts`, or both, comma separated | `public,accounts` |
| `AM_INTROSPECT_URL` | Where a bearer token is checked. Account routes need it | none |
| `AM_CLIENT_ID` | The Access Management client that may introspect a token | none |
| `AM_CLIENT_SECRET` | That client's secret | none |
| `ADMIN_TOKEN` | What `POST /admin/reset` asks for in `X-Admin-Token`; without it the route refuses every call | none |

## Run

```bash
docker build -q -t acme-bank-plus-api . && docker run --rm -e HTTP_HOST=0.0.0.0 -p 127.0.0.1:8000:8000 acme-bank-plus-api   # http://localhost:8000/openapi.json
```

Uvicorn's access log is the log: one line per request.

## Tests

`make test-apps` from the repository root runs the tests of every app in its image. For this app alone, from this folder:

```bash
docker build -q -t bank-api-test . && docker run --rm --entrypoint python bank-api-test -m unittest discover -s tests -t .
```

Without Docker, in a Python 3.15 virtual environment with the pins of `requirements.txt`:
`python -m unittest discover -s tests -t .` from this folder.

`httpx2` is in `requirements.txt` for the tests only: it is the client of Starlette's test client.
