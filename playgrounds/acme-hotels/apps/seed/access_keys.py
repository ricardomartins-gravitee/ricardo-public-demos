"""Puts each desk's key on the MCP proxy subscription the seed cannot stamp itself.

Agent access for an MCP proxy subscribes the application and does not take a custom key. Each desk
sends a known key, so this renews that subscription's key once it exists. POST on the api-keys
collection is not a method this platform offers, so that write is not sent. A key that is already
there is left as it is. A removal does not run this.
"""

import base64
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

SUBSCRIPTION = "ACME Hotels Booking Desk → ACME Hotels MCP (Booking desk)"
LOYALTY_SUBSCRIPTION = "ACME Hotels Loyalty Desk → ACME Hotels Loyalty MCP (Loyalty desk)"
STATE = Path(os.environ.get("STATE_DIR", "/state")) / "created.json"


def subscription(records, name=SUBSCRIPTION):
    """One desk's MCP proxy subscription, when the seed recorded exactly one of that name."""
    found = [
        row for row in records
        if row.get("product") == "aim-agents" and row.get("kind") == "subscription"
        and row.get("name") == name and row.get("id") and row.get("api")
    ]
    if len(found) != 1:
        return None
    return found[0]


def listed_keys(payload):
    """The key values on a subscription, whether the list is paged or bare."""
    rows = payload.get("data") if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        return []
    return [row.get("key") or row.get("apiKey") or "" for row in rows if isinstance(row, dict)]


def key_write(api, subscription):
    """Where a custom key is written. The collection POST is not sent: this platform answers 405 to it."""
    return f"/apis/{api}/subscriptions/{subscription}/api-keys/_renew"


def stamp(records, key, keys_of, add, name=SUBSCRIPTION):
    """Renews the key when the subscription does not already hold it.

    Returns the subscription and whether the desk's key is on it. The subscription is none when the
    seed did not record it. A write the platform does not allow leaves the subscription and reports
    the key as not written.
    """
    found = subscription(records, name)
    if found is None or not key:
        return None, False
    if key in listed_keys(keys_of(found)):
        return found, True
    placed = add(found, key)
    return found, placed is not False


def main():
    if not STATE.is_file():
        raise SystemExit(f"The seed record is not at {STATE}")
    records = json.loads(STATE.read_text(encoding="utf-8"))
    base = os.environ["APIM_MANAGEMENT_URL"].rstrip("/")
    org = os.environ.get("APIM_ORG", "DEFAULT")
    env = os.environ.get("APIM_ENV", "DEFAULT")
    token = base64.b64encode(f"{os.environ['APIM_USERNAME']}:{os.environ['APIM_PASSWORD']}".encode()).decode()
    root = f"{base}/management/v2/organizations/{org}/environments/{env}"

    def call(method, path, body=None, key=""):
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(
            root + path,
            data=data,
            headers={"Authorization": f"Basic {token}", "Content-Type": "application/json", "Accept": "application/json"},
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                raw = response.read().decode()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as error:
            detail = error.read().decode(errors="replace")
            if method == "POST" and error.code == 405:
                return False
            if method == "POST" and error.code in (400, 409) and ("already" in detail.lower() or (key and key in detail)):
                return None
            raise SystemExit(f"API Management {method} {path} failed: {error.code} {detail[:180]}")

    missing = []
    for name, env_name in ((SUBSCRIPTION, "DESK_API_KEY"), (LOYALTY_SUBSCRIPTION, "LOYALTY_MCP_KEY")):
        key = os.environ.get(env_name, "")
        if not key:
            raise SystemExit(f"{env_name} is not set")

        def keys_of(found, key=key):
            return call("GET", f"/apis/{found['api']}/subscriptions/{found['id']}/api-keys", key=key) or []

        def add(found, wanted, key=key):
            return call("POST", key_write(found["api"], found["id"]), {"customApiKey": wanted}, key)

        found, placed = stamp(records, key, keys_of, add, name)
        if found is None:
            missing.append(name)
            continue
        if not placed:
            print(f"The platform does not allow a key write on {name}; the subscription stays", flush=True)
            continue
        print(f"The key is on {name}", flush=True)
    if missing:
        raise SystemExit("The seed did not record " + "; ".join(missing))


if __name__ == "__main__":
    main()
