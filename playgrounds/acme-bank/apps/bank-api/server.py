"""ACME Bank's HTTP API.

The public routes are the branches and the exchange rates. They have no customer, they ask for no token, and their
OpenAPI document is what Gravitee publishes as the keyless Open API and turns into tools.

The account routes are a separate app. Compose runs them in their own container, which the keyless API does not
target and which has no host port: the MCP server calls them on the container network and forwards the caller's
bearer token. Access Management says whether that token is live, and the route then allows a customer only their
own accounts. ROUTES chooses which app this process serves (public, accounts, or both). The default is both, so a
container started on its own still has every route.
Configuration: HTTP_PORT (default 8000). Uvicorn's access log is the log: one line per request.
"""
import hmac
import json
import os
from datetime import date
from pathlib import Path

import uvicorn
from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

import auth
import ledger
import public_data

LEDGER = ledger.Bank(date.today())

OPENAPI = json.loads((Path(__file__).parent / "openapi.json").read_text())


def error(status, code, message, headers=None):
    return JSONResponse({"error": code, "message": message}, status_code=status, headers=headers)


def supported():
    return ", ".join(public_data.EUR_RATES)


def health(request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok"})


def openapi(request: Request) -> JSONResponse:
    return JSONResponse(OPENAPI)


def list_branches(request: Request) -> JSONResponse:
    city = request.query_params.get("city", "").strip().lower()
    branches = [branch for branch in public_data.BRANCHES if not city or branch["city"].lower() == city]
    return JSONResponse({"count": len(branches), "branches": branches})


def get_branch(request: Request) -> JSONResponse:
    branch_id = request.path_params["id"]
    for branch in public_data.BRANCHES:
        if branch["id"] == branch_id:
            return JSONResponse(branch)
    return error(404, "not_found", f"No branch has the id {branch_id}.")


def list_rates(request: Request) -> JSONResponse:
    base = request.query_params.get("base", "EUR").strip().upper()
    if base not in public_data.EUR_RATES:
        return error(400, "unsupported_currency", f"Unsupported currency {base}. Supported: {supported()}.")
    rates = {quote: public_data.rate(base, quote) for quote in public_data.EUR_RATES if quote != base}
    return JSONResponse({"base": base, "date": public_data.RATE_DATE, "rates": rates})


def get_rate(request: Request) -> JSONResponse:
    base, quote = (request.path_params[name].strip().upper() for name in ("base", "quote"))
    for code in (base, quote):
        if code not in public_data.EUR_RATES:
            return error(404, "unsupported_currency", f"Unsupported currency {code}. Supported: {supported()}.")
    return JSONResponse({"base": base, "quote": quote, "rate": public_data.rate(base, quote),
                         "date": public_data.RATE_DATE})


def http_error(request: Request, exc: HTTPException) -> JSONResponse:
    """A route that does not exist or a method that is not allowed answers in the same shape as the other errors."""
    return error(exc.status_code, "not_found" if exc.status_code == 404 else "error", exc.detail, exc.headers)


def ledger_error(failure):
    missing = str(failure).startswith("Unknown")
    return error(404 if missing else 400, "not_found" if missing else "invalid", str(failure))


def account_call(header, action, ids, call):
    try:
        auth.guard(header, action, **ids)
        return JSONResponse(call())
    except auth.Denied as denied:
        return error(denied.status, denied.code, denied.message)
    except ledger.LedgerError as failure:
        return ledger_error(failure)


def list_customer_accounts(request: Request) -> JSONResponse:
    customer_id = request.query_params.get("customer_id", "")
    return account_call(request.headers.get("authorization", ""), "list_accounts",
                        {"customer_id": customer_id}, lambda: LEDGER.list_accounts(customer_id))


def account_balance(request: Request) -> JSONResponse:
    account_id = request.path_params["id"]
    return account_call(request.headers.get("authorization", ""), "balance",
                        {"account_id": account_id}, lambda: LEDGER.get_balance(account_id))


def account_transactions(request: Request) -> JSONResponse:
    account_id = request.path_params["id"]
    limit = request.query_params.get("limit", "10")
    try:
        limit = int(limit)
    except ValueError:
        return error(400, "invalid", "limit must be a whole number.")
    category = request.query_params.get("category")
    return account_call(request.headers.get("authorization", ""), "transactions",
                        {"account_id": account_id}, lambda: LEDGER.list_transactions(account_id, limit, category))


async def transfer(request: Request) -> JSONResponse:
    try:
        payload = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError):
        return error(400, "invalid", "The body must be a JSON object.")
    if not isinstance(payload, dict):
        return error(400, "invalid", "The body must be a JSON object.")
    amount = payload.get("amount")
    if isinstance(amount, bool) or not isinstance(amount, (int, float)):
        return error(400, "invalid", "An amount is a JSON number.")
    return account_call(request.headers.get("authorization", ""), "transfer",
                        {"account_id": str(payload.get("from_account") or "")},
                        lambda: LEDGER.transfer(str(payload.get("from_account") or ""),
                                                str(payload.get("to_account") or ""),
                                                amount, str(payload.get("reference") or "")))


async def freeze_card(request: Request) -> JSONResponse:
    try:
        payload = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError):
        payload = {}
    if not isinstance(payload, dict) or not str(payload.get("reason") or "").strip():
        return error(400, "invalid", "A freeze needs a reason.")
    card_id = request.path_params["id"]
    return account_call(request.headers.get("authorization", ""), "freeze", {},
                        lambda: LEDGER.freeze_card(card_id, str(payload["reason"])))


def admin_reset(request: Request) -> JSONResponse:
    """The web app resets the demo between two runs. The token is the same one the MCP server asks for, checked here
    as well, because this route is the ledger."""
    expected = os.environ.get("ADMIN_TOKEN", "")
    given = request.headers.get("x-admin-token", "")
    if not expected or not hmac.compare_digest(given.encode(), expected.encode()):
        return error(403, "forbidden", "The admin token is missing or wrong.")
    LEDGER.reset()
    return JSONResponse({"status": "reset"})


# No Host check, unlike bank-agent and bank-mcp. The public data is readable by anyone who can reach this process,
# and the account routes refuse a caller whose token is not that customer, whichever name the request used.
PUBLIC_ROUTES = [
    Route("/openapi.json", openapi),
    Route("/branches", list_branches),
    Route("/branches/{id}", get_branch),
    Route("/rates", list_rates),
    Route("/rates/{base}/{quote}", get_rate),
]

ACCOUNT_ROUTES = [
    Route("/accounts", list_customer_accounts),
    Route("/accounts/{id}", account_balance),
    Route("/accounts/{id}/transactions", account_transactions),
    Route("/transfers", transfer, methods=["POST"]),
    Route("/cards/{id}/freeze", freeze_card, methods=["POST"]),
    Route("/admin/reset", admin_reset, methods=["POST"]),
]


def build(which=None):
    """The app this process serves. `public` is the keyless API. `accounts` is what the MCP server calls.
    Leaving ROUTES unset serves both, for a container started on its own."""
    raw = which if which is not None else os.environ.get("ROUTES", "public,accounts")
    parts = {part.strip() for part in raw.split(",") if part.strip()} or {"public", "accounts"}
    routes = [Route("/health", health)]
    if "public" in parts:
        routes.extend(PUBLIC_ROUTES)
    if "accounts" in parts:
        routes.extend(ACCOUNT_ROUTES)
    return Starlette(routes=routes, exception_handlers={HTTPException: http_error})


# The object the public-route tests import. Compose sets ROUTES=public for that container.
app = build("public")

if __name__ == "__main__":
    uvicorn.run(build(), host=(os.getenv("HTTP_HOST") or "127.0.0.1"), port=int(os.environ.get("HTTP_PORT", "8000")))
