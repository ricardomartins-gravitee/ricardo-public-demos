"""The guest buttons on the ACME Hotels website sign-in page.

Access Management keeps one login page per application. This uploads that page for the
website only. The domain, and the concierge, booking desk and loyalty desk, are left alone.
"""

import base64
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlencode

WEBSITE = "acme-hotels"
DOMAIN = "acme-hotels"
ROOT = "/management/organizations/DEFAULT/environments/DEFAULT"


def login_page(password):
    """The Gravitee login page, with this playground's password filled into the guest buttons."""
    path = Path(os.environ.get("HOTELS_LOGIN_TEMPLATE", Path(__file__).with_name("login.html")))
    raw = path.read_text(encoding="utf-8")
    page = raw.replace("__DEMO_PASSWORD_JSON__", json.dumps(password).replace("<", "\\u003c"))
    if "__DEMO_PASSWORD" in page:
        raise SystemExit("The sign-in page still has a password placeholder")
    return page


def rows(payload):
    if isinstance(payload, dict):
        return payload.get("data") or []
    return payload or []


def install(call, page):
    """Upload the page to the website application. Returns 'updated' or 'unchanged'."""
    domains = rows(call("GET", f"{ROOT}/domains"))
    domain = next((row for row in domains if row.get("name") == DOMAIN), None)
    if domain is None:
        raise SystemExit("The acme-hotels domain is not there")
    domain_path = f"{ROOT}/domains/{domain['id']}"
    website = None
    for app in rows(call("GET", f"{domain_path}/applications?size=100")):
        detail = call("GET", f"{domain_path}/applications/{app['id']}")
        client = ((detail.get("settings") or {}).get("oauth") or {}).get("clientId")
        if client != WEBSITE:
            continue
        website = detail
        break
    if website is None:
        raise SystemExit("The ACME Hotels website application is not there")
    path = f"{domain_path}/applications/{website['id']}/forms"
    current = call("GET", path + "?" + urlencode({"template": "LOGIN"}))
    if not isinstance(current, dict):
        current = {}
    if current.get("enabled") and current.get("content") == page:
        return "unchanged"
    body = {"enabled": True, "template": "LOGIN", "content": page, "assets": ""}
    if current.get("id"):
        call("PUT", path + "/" + current["id"], {key: value for key, value in body.items() if key != "template"})
    else:
        call("POST", path, body)
    return "updated"


def main():
    base = os.environ["AM_MANAGEMENT_URL"].rstrip("/")
    basic = base64.b64encode(f"{os.environ['AM_USERNAME']}:{os.environ['AM_PASSWORD']}".encode()).decode()
    password = os.environ.get("DEMO_PASSWORD")
    if not password:
        raise SystemExit("DEMO_PASSWORD is not set")

    def raw(method, path, body=None, bearer=None):
        headers = {"Authorization": f"Bearer {bearer}" if bearer else f"Basic {basic}", "Content-Type": "application/json"}
        if body is not None:
            data = json.dumps(body).encode()
        else:
            data = b"" if method == "POST" else None
        request = urllib.request.Request(base + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = response.read().decode()
                return json.loads(payload) if payload else {}
        except urllib.error.HTTPError as error:
            detail = error.read().decode()[:180]
            raise SystemExit(f"Access Management {method} {path} failed: {error.code} {detail}")

    token = raw("POST", "/management/auth/token")["access_token"]

    def call(method, path, body=None):
        return raw(method, path, body, token)

    print(f"ACME Hotels website sign-in page {install(call, login_page(password))}", flush=True)


if __name__ == "__main__":
    main()
