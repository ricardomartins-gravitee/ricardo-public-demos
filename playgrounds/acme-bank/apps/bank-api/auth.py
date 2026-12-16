"""Who is calling the account API.

A header is not an identity. The bearer token is sent to Access Management's introspection endpoint, and the claims
are read only when AM says the token is active: a token AM rejects, or an AM that does not answer, never becomes a
customer. The rules are the ones the gateway's policies also state, so a call that never reaches the gateway is judged
the same way. Amount limits stay on the gateway.
"""
import base64
import hashlib
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

CACHE_LIMIT = 256
CACHE_SECONDS = 30


class Denied(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


class Caller:
    def __init__(self, role, customer_id, accounts):
        self.role = role
        self.customer_id = (customer_id or "").strip().upper()
        self.accounts = accounts

    @classmethod
    def from_claims(cls, claims):
        return cls(str(claims.get("role") or ""), claims.get("customer_id"), account_set(claims.get("accounts")))


def account_set(value):
    """The accounts claim as AM sends it: a list, or the same list written as one string."""
    if value is None:
        return set()
    if isinstance(value, str):
        value = value.split(",")
    if isinstance(value, (list, tuple)):
        return {str(item).strip().upper() for item in value if str(item).strip()}
    return set()


def bearer(header):
    scheme, _, token = (header or "").partition(" ")
    if scheme.lower() != "bearer":
        return ""
    return token.strip()


def permit(caller, action, customer_id="", account_id=""):
    """Raise when this person may not do this. A customer is their own id and their own accounts. A teller reads
    any customer and freezes cards, and does not move money. Staff may not use an account."""
    customer_id, account_id = customer_id.strip().upper(), account_id.strip().upper()
    if caller.role == "teller":
        if action == "transfer":
            raise Denied(403, "forbidden", "A teller does not move a customer's money.")
        if action == "freeze" or action in ("list_accounts", "balance", "transactions"):
            return
        raise Denied(403, "forbidden", "This token has no role the bank accepts.")
    if caller.role == "staff":
        raise Denied(403, "forbidden", "Staff may not use a customer's accounts.")
    if caller.role != "customer":
        raise Denied(403, "forbidden", "This token has no role the bank accepts.")
    if action == "freeze":
        raise Denied(403, "forbidden", "Only a teller may freeze a card.")
    if action == "list_accounts":
        if customer_id != caller.customer_id:
            raise Denied(403, "forbidden", "A customer sees only their own accounts.")
        return
    if action in ("balance", "transactions", "transfer"):
        if account_id not in caller.accounts:
            raise Denied(403, "forbidden", "A customer uses only their own accounts.")
        return
    raise Denied(403, "forbidden", "This token has no role the bank accepts.")


def guard(header, action, customer_id="", account_id=""):
    token = bearer(header)
    if not token:
        raise Denied(401, "unauthorized", "Sign in to use this.")
    permit(Caller.from_claims(introspect(token)), action, customer_id, account_id)


_cache = {}
_lock = threading.Lock()


def introspect(token):
    """The claims of a token AM currently accepts. Cached briefly so one chat does not ask AM for every tool."""
    key = hashlib.sha256(token.encode()).hexdigest()
    now = time.monotonic()
    with _lock:
        found = _cache.get(key)
        if found and found[0] > now:
            return found[1]
    claims = _ask(token)
    with _lock:
        if len(_cache) >= CACHE_LIMIT:
            _cache.clear()
        _cache[key] = (now + CACHE_SECONDS, claims)
    return claims


def clear_cache():
    with _lock:
        _cache.clear()


def _ask(token):
    url = os.environ.get("AM_INTROSPECT_URL", "")
    client_id = os.environ.get("AM_CLIENT_ID", "")
    client_secret = os.environ.get("AM_CLIENT_SECRET", "")
    if not url or not client_id or not client_secret:
        raise Denied(503, "unavailable", "The account API has no Access Management client.")
    basic = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    status, body = fetch(url, urllib.parse.urlencode({"token": token}).encode(), {
        "Authorization": f"Basic {basic}",
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json",
    })
    if status != 200 or not isinstance(body, dict):
        raise Denied(503, "unavailable", "Access Management did not accept the introspection.")
    if body.get("active") is not True:
        raise Denied(401, "unauthorized", "The token is not valid.")
    # AM checked the signature. Claims it leaves out of the introspection body are still in that token.
    payload = jwt_payload(token)
    claims = {}
    for source in (payload, body):
        for name in ("role", "customer_id", "accounts"):
            if source.get(name) not in (None, ""):
                claims[name] = source[name]
    return claims


def jwt_payload(token):
    """The payload of a JWT, read only after AM has called the token active. Not a check of its own."""
    try:
        body = token.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    except (IndexError, ValueError):
        return {}
    return claims if isinstance(claims, dict) else {}


def fetch(url, data, headers, timeout=5):
    """One POST. Split out so a test can answer for AM without opening a socket."""
    request = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as answer:
            return answer.status, _json(answer.read())
    except urllib.error.HTTPError as refusal:
        return refusal.code, _json(refusal.read())
    except OSError as failure:
        raise Denied(503, "unavailable", "Access Management did not answer.") from failure


def _json(raw):
    try:
        return json.loads(raw.decode())
    except (UnicodeDecodeError, ValueError):
        return {}
