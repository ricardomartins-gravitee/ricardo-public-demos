"""A transfer the person confirms in the chat.

Ace's lessons call the MCP proxy, which does not hold a call. Human approval is on the toolkit, so this call goes
there, with the person's own token and no agent. The page shows one sentence in the same thread.
"""
import httpx

import hops
import mcp_rpc
from people import Persona
from upstream import message_of

TOOL = "transfer_funds"
# The rule gives two minutes. The page waits 150 s, so this read outlasts the hold and the tool that follows it.
HOLD = httpx.Timeout(10.0, read=140.0)
WAITING = "Waiting for a person to approve this transfer."
HELD = ("approv", "pending", "on hold", "waiting")


def euros(amount) -> str:
    number = int(amount) if isinstance(amount, float) and amount.is_integer() else amount
    return str(number)


def sentence(arguments: dict) -> str:
    """The confirmation, from the request: the toolkit's own counter is not part of it."""
    return f"Moved EUR {euros(arguments['amount'])} from {arguments['from_account']} to {arguments['to_account']}."


def _text(body: dict) -> str:
    result = body.get("result") if isinstance(body.get("result"), dict) else {}
    content = result.get("content")
    if isinstance(content, list) and content and isinstance(content[0], dict):
        return str(content[0].get("text") or "")
    return ""


def said(reply: mcp_rpc.McpReply, arguments: dict) -> tuple[str, str, str]:
    """(the sentence in the thread, the outcome of the hop, the hop's line)."""
    body = reply.body if isinstance(reply.body, dict) else {}
    result = body.get("result") if isinstance(body.get("result"), dict) else {}
    text = _text(body)
    blob = " ".join((text, str(body.get("message") or ""), message_of(body))).lower()
    if reply.status == 200 and result and not result.get("isError"):
        return sentence(arguments), "ok", "The toolkit answered."
    if any(word in blob for word in HELD):
        return WAITING, "ok", WAITING
    detail = message_of(body) or text or f"HTTP {reply.status}"
    outcome = hops.outcome_of(reply.status) if reply.status != 200 else "error"
    return detail, outcome, detail


async def move(http: httpx.AsyncClient, url: str, token: str, arguments: dict, person: Persona) -> dict:
    """The person's transfer on the toolkit, as a turn of the chat: one sentence and the hop of that call."""
    reply = await mcp_rpc.call(http, url, "tools/call", {"name": TOOL, "arguments": arguments}, token, timeout=HOLD)
    answer, outcome, detail = said(reply, arguments)
    row = hops.toolkit(person, TOOL, arguments, outcome, detail, status=reply.status, ms=reply.ms,
                       transaction_id=reply.transaction_id, request_id=reply.request_id)
    return {"answer": answer, "gateway": "on", "protected": True, "ms": reply.ms, "rows": [row]}
