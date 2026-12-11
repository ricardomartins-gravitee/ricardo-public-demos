"""MCP Client with elicitation support and automatic reconnection."""
import asyncio
import json
import os
import uuid
from typing import Any, Awaitable, Callable, Dict, List, Optional
from contextlib import AsyncExitStack

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client as mcp_http_client
from mcp.types import ElicitRequestParams, ElicitResult
from mcp.shared.context import RequestContext
from dotenv import load_dotenv

from agent.api_key import with_api_key
from agent.logger import get_mcp_logger

UNKNOWN_TOOL = "unknown tool"
CALL_TOOL = "tools/call"

load_dotenv()
logger = get_mcp_logger(__name__)

try:
    import httpx
    HAS_HTTPX = True
except ImportError:
    HAS_HTTPX = False


def _parse_sse_response(text: str) -> Optional[dict]:
    """Extract JSON-RPC result from an SSE stream body."""
    for line in text.splitlines():
        if line.startswith("data:"):
            payload = line[len("data:"):].strip()
            if not payload:
                continue
            try:
                return json.loads(payload)
            except json.JSONDecodeError:
                continue
    return None


def _missing_tool(status: int, body: str) -> bool:
    """True when this MCP server does not have the tool.

    Gravitee's MCP entrypoint throws "tool not found" and the API reactor
    publishes that as HTTP 500 with a generic Internal Server Error body.
    That is a miss, so the next configured server can be tried. A session
    retry on the same server cancels the call before the next server runs.
    """
    lowered = body.lower()
    if "tool not found" in lowered or UNKNOWN_TOOL in lowered:
        return True
    compact = "".join(lowered.split())
    return status == 500 and '"message":"internalservererror"' in compact


MCP_HTTP_URLS_DEFAULT = os.getenv("MCP_HTTP_URLS", os.getenv("MCP_HTTP_URL", ""))
MCP_RETRY_INTERVAL = int(os.getenv("MCP_RETRY_INTERVAL", "5"))


class ToolError(Exception):
    """Raised when an MCP tool call fails (HTTP error or isError result)."""

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code

ElicitationCallbackT = Callable[[Dict[str, Any]], Awaitable[Dict[str, Any]]]


class MCPClient:
    """Single MCP server connection with elicitation support and auto-reconnect."""

    def __init__(self, mcp_url: str, retry_interval: int = MCP_RETRY_INTERVAL,
                 elicitation_callback: Optional[ElicitationCallbackT] = None):
        self.session: Optional[ClientSession] = None
        self.exit_stack = AsyncExitStack()
        self.mcp_http_url = with_api_key(mcp_url, os.getenv("DESK_API_KEY", ""))
        self.retry_interval = retry_interval
        self.is_connected = False
        self._elicitation_callback = elicitation_callback

    def _create_sdk_elicitation_callback(self):
        outer_callback = self._elicitation_callback

        async def handler(context: RequestContext, params: ElicitRequestParams) -> ElicitResult:
            logger.info(f"Elicitation received: {params.message[:80]}...")
            params_dict = params.model_dump(exclude_none=True)
            mode = params_dict.get("mode", "form")

            elicitation_data: Dict[str, Any] = {"mode": mode, "message": params.message}
            if mode == "form":
                elicitation_data["requestedSchema"] = params.requestedSchema
            elif mode == "url":
                elicitation_data["url"] = params_dict.get("url", "")
                elicitation_data["elicitationId"] = params_dict.get("elicitationId", str(uuid.uuid4()))

            if outer_callback:
                try:
                    response = await outer_callback(elicitation_data)
                    return ElicitResult(action=response.get("action", "cancel"), content=response.get("content"))
                except Exception as e:
                    logger.error(f"Elicitation callback error: {e}")
                    return ElicitResult(action="cancel", content=None)
            return ElicitResult(action="decline", content=None)

        return handler

    async def connect(self, max_retries: Optional[int] = None):
        retry_count = 0
        while True:
            try:
                http_transport = await self.exit_stack.enter_async_context(
                    mcp_http_client(self.mcp_http_url)
                )
                try:
                    read_stream, write_stream, _ = http_transport
                except Exception:
                    read_stream, write_stream = http_transport

                elicitation_cb = self._create_sdk_elicitation_callback() if self._elicitation_callback else None
                self.session = await self.exit_stack.enter_async_context(
                    ClientSession(read_stream, write_stream, elicitation_callback=elicitation_cb)
                )
                await self.session.initialize()
                self.is_connected = True
                logger.info(f"Connected to {self.mcp_http_url}")
                break
            except Exception as e:
                retry_count += 1
                if max_retries is not None and retry_count >= max_retries:
                    logger.error(f"Failed to connect to {self.mcp_http_url} after {max_retries} attempts")
                    raise
                logger.warning(f"Connection to {self.mcp_http_url} failed: {e}. Retrying in {self.retry_interval}s...")
                try:
                    await self.exit_stack.aclose()
                except Exception:
                    pass
                self.exit_stack = AsyncExitStack()
                self.session = None
                self.is_connected = False
                await asyncio.sleep(self.retry_interval)

    async def reconnect(self):
        """Tear down the broken session and establish a fresh connection."""
        logger.warning(f"Reconnecting to {self.mcp_http_url}…")
        try:
            await self.exit_stack.aclose()
        except Exception as error:
            logger.warning("Previous MCP session did not close cleanly: %s", error)
        self.exit_stack = AsyncExitStack()
        self.session = None
        self.is_connected = False
        await self.connect(max_retries=3)

    async def _direct(self, method, params, headers, timeout):
        """Read a complete JSON or SSE reply before interpreting the JSON-RPC result."""
        request = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", **headers}
        async with httpx.AsyncClient(timeout=httpx.Timeout(timeout)) as client:
            async with client.stream("POST", self.mcp_http_url.rstrip('/'), json=request, headers=headers) as response:
                if response.status_code in (401, 403):
                    raise ToolError(f"HTTP {response.status_code}", response.status_code)
                body = (await response.aread()).decode("utf-8", errors="replace")
                result = self._reply(method, response.status_code, response.headers.get("content-type", ""), body)
                return result, dict(response.headers)

    @staticmethod
    def _reply(method, status, content_type, body):
        if status != 200:
            if method == CALL_TOOL and _missing_tool(status, body):
                raise ToolError(UNKNOWN_TOOL, status)
            raise RuntimeError(f"HTTP {status}")
        data = _parse_sse_response(body) if "text/event-stream" in content_type else json.loads(body)
        if not isinstance(data, dict):
            raise RuntimeError("No JSON-RPC result")
        if "error" not in data:
            return data.get("result", {})
        message = data["error"].get("message", "Unknown error")
        if method == CALL_TOOL and _missing_tool(status, message):
            raise ToolError(UNKNOWN_TOOL)
        raise RuntimeError(message)

    def _connected_session(self):
        if not self.session or not self.is_connected:
            raise RuntimeError("Not connected")
        return self.session

    async def list_tools(self, extra_headers: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
        """List tools with auth headers via direct HTTP, or MCP session as fallback."""
        if HAS_HTTPX and extra_headers:
            try:
                result, _ = await self._direct("tools/list", {}, extra_headers, 30.0)
                return [{
                    "type": "function",
                    "function": {
                        "name": tool["name"],
                        "description": tool.get("description", ""),
                        "parameters": tool.get("inputSchema", {}),
                    },
                } for tool in result.get("tools", [])]
            except ToolError:
                raise
            except (httpx.HTTPError, RuntimeError, ValueError) as error:
                logger.warning("Direct HTTP list_tools failed, falling back to session: %s", error)

        # MCP session fallback with auto-reconnect
        for attempt in range(2):
            try:
                tools_response = await self._connected_session().list_tools()
                return [{
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description,
                        "parameters": tool.inputSchema,
                    },
                } for tool in tools_response.tools]
            except Exception as e:
                if attempt == 0:
                    logger.warning(f"list_tools failed ({type(e).__name__}: {e}), reconnecting…")
                    await self.reconnect()
                else:
                    raise RuntimeError(f"list_tools failed after reconnect: {e}") from e

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any],
                        extra_headers: Optional[Dict[str, str]] = None) -> tuple[Any, Dict[str, str]]:
        """Call a tool via direct HTTP (with headers) or MCP session (with auto-reconnect)."""
        logger.info(f"Calling tool: {tool_name}")

        if HAS_HTTPX and extra_headers:
            try:
                return await self._direct(CALL_TOOL, {"name": tool_name, "arguments": arguments}, extra_headers, 60.0)
            except ToolError:
                raise
            except (httpx.HTTPError, RuntimeError, ValueError) as error:
                logger.warning("Direct HTTP failed, falling back to session: %s", error)

        return await self._call_via_session(tool_name, arguments)

    async def _call_via_session(self, tool_name, arguments):
        """Call through the connected MCP session, which supports elicitation callbacks."""
        for attempt in range(2):
            try:
                result = await self._connected_session().call_tool(tool_name, arguments)
                return self._session_result(result), {}
            except ToolError:
                raise
            except Exception as e:
                if _missing_tool(0, str(e)):
                    logger.info(f"Tool {tool_name} is not on {self.mcp_http_url}")
                    raise ToolError(UNKNOWN_TOOL) from e
                if attempt == 0:
                    logger.warning(f"call_tool session failed ({type(e).__name__}: {e}), reconnecting…")
                    await self.reconnect()
                else:
                    raise RuntimeError(f"call_tool failed after reconnect: {e}") from e

    @staticmethod
    def _session_result(result):
        content = [
            {"type": item.type, "text": item.text if hasattr(item, "text") else str(item)}
            for item in result.content or ()
        ]
        return {"content": content, "isError": getattr(result, "isError", False)}

    async def cleanup(self):
        try:
            await self.exit_stack.aclose()
            self.is_connected = False
        except Exception as e:
            logger.error(f"Cleanup error: {e}")


class MCPMultiClient:
    """Manages multiple MCP server connections with auto-reconnect."""

    def __init__(self, mcp_urls: Optional[List[str] | str] = None,
                 retry_interval: int = MCP_RETRY_INTERVAL,
                 elicitation_callback: Optional[ElicitationCallbackT] = None):
        if mcp_urls is None or mcp_urls == "":
            urls_str = MCP_HTTP_URLS_DEFAULT
        elif isinstance(mcp_urls, str):
            urls_str = mcp_urls
        else:
            urls_str = None

        if urls_str:
            self.mcp_urls = [url.strip() for url in urls_str.split(',')]
        else:
            self.mcp_urls = mcp_urls if isinstance(mcp_urls, list) else []
        self.clients: Dict[str, MCPClient] = {}
        self.retry_interval = retry_interval
        self._elicitation_callback = elicitation_callback
        logger.info(f"MCPMultiClient: {len(self.mcp_urls)} server(s)")

    async def connect_all(self, max_retries: Optional[int] = None, connection_timeout: int = 30):
        for url in self.mcp_urls:
            client = MCPClient(url, self.retry_interval, self._elicitation_callback)
            try:
                await asyncio.wait_for(client.connect(max_retries=max_retries), timeout=connection_timeout)
                self.clients[url] = client
            except (asyncio.CancelledError, Exception) as e:
                logger.error(f"Failed to connect to {url}: {e}")
                try:
                    await client.cleanup()
                except Exception:
                    pass

        if not self.clients:
            raise RuntimeError("Failed to connect to any MCP servers")
        logger.info(f"Connected to {len(self.clients)}/{len(self.mcp_urls)} MCP server(s)")

    async def list_all_tools(self, extra_headers: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
        all_tools = []
        for url, client in self.clients.items():
            try:
                all_tools.extend(await client.list_tools(extra_headers))
            except Exception as e:
                logger.error(f"Failed to list tools from {url} (even after reconnect): {e}")
        return all_tools

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any],
                        extra_headers: Optional[Dict[str, str]] = None) -> tuple[Any, Dict[str, str]]:
        last_error = None
        for url, client in self.clients.items():
            try:
                return await client.call_tool(tool_name, arguments, extra_headers)
            except ToolError as e:
                if UNKNOWN_TOOL in str(e).lower():
                    last_error = e
                    continue
                raise
            except Exception as e:
                last_error = e
                continue
        raise RuntimeError(f"Tool {tool_name} failed on all servers: {last_error}")

    async def cleanup(self):
        for client in self.clients.values():
            try:
                await client.cleanup()
            except Exception:
                pass
        self.clients.clear()
