"""A small MCP client for the gateway's tool endpoint.

One call opens a session, sends initialize, then tools/call. The tool result is the
JSON text the server returns. The API key stays on this process.
"""

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class McpError(Exception):
    """The tool endpoint refused the call or returned a result this desk cannot read."""


class McpClient:
    def __init__(self, url, api_key, opener=None):
        self.url = url
        self.api_key = api_key
        self.opener = opener or urlopen

    def call(self, name, arguments):
        started = self._send("initialize", {
            "protocolVersion": "2025-11-25",
            "capabilities": {},
            "clientInfo": {"name": "acme-clinic-desk", "version": "0.1.0"},
        }, None)
        session = started.get("session")
        self._send("notifications/initialized", {}, session, notify=True)
        answered = self._send("tools/call", {"name": name, "arguments": arguments}, session)
        if "error" in answered:
            message = (answered.get("error") or {}).get("message") or "the tool endpoint refused the call"
            raise McpError(message)
        result = answered.get("result") or {}
        if result.get("isError"):
            raise McpError(f"The tool {name} returned an error.")
        content = result.get("content") or []
        if not content or "text" not in content[0]:
            raise McpError(f"The tool {name} returned no text.")
        try:
            return json.loads(content[0]["text"])
        except json.JSONDecodeError as error:
            raise McpError(f"The tool {name} returned text that is not JSON.") from error

    def _send(self, method, params, session, notify=False):
        payload = {"jsonrpc": "2.0", "method": method, "params": params}
        if not notify:
            payload["id"] = 1
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "X-Gravitee-Api-Key": self.api_key,
        }
        if session:
            headers["Mcp-Session-Id"] = session
        request = Request(self.url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
        try:
            response = self.opener(request, timeout=20)
        except HTTPError as error:
            raise McpError(f"The tool endpoint answered {error.code}.") from error
        except URLError as error:
            raise McpError("The tool endpoint could not be reached.") from error
        if notify:
            return {}
        body = _decode(response.read().decode("utf-8"))
        header = ""
        if hasattr(response, "headers") and response.headers is not None:
            header = response.headers.get("Mcp-Session-Id") or ""
        if method == "initialize":
            return {"session": header}
        return body


def _decode(raw):
    text = raw.strip()
    if not text:
        raise McpError("The tool endpoint returned an empty body.")
    if text.startswith("{"):
        return json.loads(text)
    data = [line[5:].strip() for line in text.splitlines() if line.startswith("data:")]
    if not data:
        raise McpError("The tool endpoint returned no JSON.")
    return json.loads(data[-1])
