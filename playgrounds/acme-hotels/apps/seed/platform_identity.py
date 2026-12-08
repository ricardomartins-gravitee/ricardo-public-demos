"""Detaches the desks from the provider this playground used to register, then deletes it.

The platform connection Gravitee Access Management is already the issuer. The seeder will not move an
identity it has linked, and it will not delete a provider whose file is gone, so a re-seed would stop
on the three desks and leave the extra provider. This runs first. The seed then links each client id
to the platform connection.
"""

import base64
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

EXTRA = "ACME Hotels Access Management"
STATE = Path(os.environ.get("STATE_DIR", "/state")) / "created.json"


def listed(payload):
    """The rows of a list, paged or bare."""
    if isinstance(payload, list):
        return [row for row in payload if isinstance(row, dict)]
    if not isinstance(payload, dict):
        return []
    for key in ("data", "content", "items"):
        rows = payload.get(key)
        if isinstance(rows, list):
            return [row for row in rows if isinstance(row, dict)]
    return []


def plan(providers, identities):
    """Agent ids to detach, and the extra provider to delete. Nothing when that provider is gone."""
    extra = next((row for row in providers if row.get("name") == EXTRA and row.get("id")), None)
    if extra is None:
        return [], None
    detach = []
    for row in identities:
        provider = row.get("provider") if isinstance(row.get("provider"), dict) else {}
        if provider.get("id") == extra["id"] or provider.get("name") == EXTRA:
            if row.get("agent"):
                detach.append(row["agent"])
    return detach, extra["id"]


def without_extra(records):
    """The seed record without the extra provider, which this run deletes."""
    return [
        row for row in records
        if not (row.get("kind") == "identity-provider" and row.get("name") == EXTRA)
    ]


def main():
    base = os.environ["APIM_MANAGEMENT_URL"].rstrip("/")
    org = os.environ.get("APIM_ORG", "DEFAULT")
    env = os.environ.get("APIM_ENV", "DEFAULT")
    user = os.environ["APIM_USERNAME"]
    password = os.environ["APIM_PASSWORD"]
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    root = f"{base}/gamma/organizations/{org}/environments/{env}/modules/aim"

    def call(method, path):
        request = urllib.request.Request(root + path, headers={"Authorization": f"Basic {token}"}, method=method)
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                raw = response.read().decode()
                return response.status, json.loads(raw) if raw else None
        except urllib.error.HTTPError as error:
            detail = error.read().decode(errors="replace")
            if error.code in (204, 404):
                return error.code, None
            raise SystemExit(f"API Management {method} {path} failed: {error.code} {detail[:180]}")

    status, body = call("GET", "/catalog/agent-identity-providers?page=1&perPage=200")
    if status == 404:
        return
    identities = []
    status, agents = call("GET", "/catalog/agents?page=1&perPage=200")
    for agent in listed(agents):
        if not agent.get("id"):
            continue
        code, identity = call("GET", f"/catalog/agents/{agent['id']}/identity")
        if code == 200 and isinstance(identity, dict):
            identities.append({"agent": agent["id"], "provider": identity.get("provider")})
    detach, provider = plan(listed(body), identities)
    for agent in detach:
        call("DELETE", f"/catalog/agents/{agent}/identity")
    if provider:
        call("DELETE", f"/catalog/agent-identity-providers/{provider}")
        print(f"Removed {EXTRA}: the platform connection is Gravitee Access Management", flush=True)
    if STATE.is_file() and provider:
        records = json.loads(STATE.read_text(encoding="utf-8"))
        kept = without_extra(records)
        if kept != records:
            STATE.write_text(json.dumps(kept, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
