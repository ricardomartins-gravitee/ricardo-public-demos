"""The account API, as the tools call it.

The MCP server holds no accounts of its own. A tool forwards the caller's bearer token and returns what the API
answers. The API, not this process, decides who that token is.
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

from mcp.server.mcpserver.exceptions import ToolError


def call(method, path, token, query=None, body=None, admin=None):
    """One call to the account API. A refusal becomes the tool error the model reads, with the API's own sentence."""
    url = os.environ.get("ACCOUNTS_URL", "http://acme-bank-plus-accounts:8000").rstrip("/") + path
    if query:
        url = f"{url}?{urllib.parse.urlencode({key: value for key, value in query.items() if value is not None})}"
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if admin is not None:
        headers["X-Admin-Token"] = admin
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=10) as answer:
            return json.loads(answer.read().decode())
    except urllib.error.HTTPError as refusal:
        raw = refusal.read()
        try:
            payload = json.loads(raw.decode())
        except (UnicodeDecodeError, ValueError):
            payload = {}
        message = payload.get("message") if isinstance(payload, dict) else None
        raise ToolError(message or f"The account API answered {refusal.code}.") from None
    except OSError:
        raise ToolError("The account API did not answer.") from None
