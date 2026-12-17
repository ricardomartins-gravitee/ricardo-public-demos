"""Authorization desk. The buttons call the chart through the gateway, or draft a packet from tools.

The page never sees an API key. A draft calls getChart and getPayerRule on the MCP studio.
It does not call the chart API itself, and it does not hold the packet.
"""

import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request as HttpRequest
from starlette.responses import HTMLResponse, JSONResponse
from starlette.routing import Route

from mcp_client import McpClient, McpError
from packet import draft

PAGE = open(os.path.join(os.path.dirname(__file__), "page.html"), encoding="utf-8").read()
FRAMES = "frame-ancestors 'self' http://localhost:9000 http://127.0.0.1:9000"
HOSTS = {"acme-clinic-desk", "localhost", "127.0.0.1"}
ORIGINS = {"http://localhost:8171", "http://127.0.0.1:8171"}

DRAFTS = {
    "draft-maya": "maya-chen",
    "draft-owen": "owen-brooks",
}


def gateway():
    return os.environ.get("ACME_CLINIC_GATEWAY_URL", "http://apim-gateway:8082").rstrip("/")


def backend():
    return os.environ.get("ACME_CLINIC_BACKEND_URL", "http://acme-clinic-chart:8000").rstrip("/")


def calls():
    chart = f"{gateway()}/acme-clinic/v1/patients/maya-chen/chart"
    results = f"{gateway()}/acme-clinic/v1/patients/maya-chen/results"
    packets = f"{gateway()}/acme-clinic/v1/packets"
    hold = {"patient": "maya-chen", "order": "ORD-1042"}
    return {
        "chart-no-key": {"method": "GET", "url": chart},
        "chart-clinic": {"method": "GET", "url": chart, "key": "ACME_CLINIC_CLINIC_KEY"},
        "chart-direct": {"method": "GET", "url": f"{backend()}/v1/patients/maya-chen/chart"},
        "chart-patient": {"method": "GET", "url": chart, "key": "ACME_CLINIC_PATIENT_KEY"},
        "result-patient": {"method": "GET", "url": results, "key": "ACME_CLINIC_PATIENT_KEY"},
        "hold-clinic": {"method": "POST", "url": packets, "key": "ACME_CLINIC_CLINIC_KEY", "body": hold},
        "hold-patient": {"method": "POST", "url": packets, "key": "ACME_CLINIC_PATIENT_KEY", "body": hold},
    }


def perform(call_id, opener=None):
    spec = calls()[call_id]
    headers = {"Accept": "application/json"}
    data = None
    if spec.get("body") is not None:
        data = json.dumps(spec["body"]).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if spec.get("key"):
        headers["X-Gravitee-Api-Key"] = os.environ.get(spec["key"], "")
    request = Request(spec["url"], data=data, headers=headers, method=spec["method"])
    send = opener or urlopen
    try:
        response = send(request, timeout=20)
        raw = response.read().decode("utf-8")
        status = getattr(response, "status", 200)
    except HTTPError as error:
        raw = error.read().decode("utf-8")
        status = error.code
    except URLError:
        return {"id": call_id, "status": 0, "body": {"error": "unreachable", "message": "The call could not be made."}}
    try:
        body = json.loads(raw) if raw else None
    except json.JSONDecodeError:
        body = {"text": raw[:500]}
    return {"id": call_id, "status": status, "body": body}


def draft_for(action, client=None):
    patient_id = DRAFTS[action]
    if client is None:
        client = McpClient(
            os.environ.get("ACME_CLINIC_MCP_URL", f"{gateway()}/acme-clinic/tools/"),
            os.environ.get("ACME_CLINIC_AGENT_KEY", ""),
        )
    chart = client.call("getChart", {"id": patient_id})
    order = chart["order"]
    rule = client.call("getPayerRule", {"payer": order["payer"], "procedure": order["procedure"]})
    return draft(chart, rule)


def _host_ok(request: HttpRequest):
    host = (request.headers.get("host") or "").split(":")[0].strip("[]").casefold()
    return host in HOSTS


def _origin_ok(request: HttpRequest):
    return request.headers.get("origin") in ORIGINS


def health(_request: HttpRequest):
    return JSONResponse({"status": "ok"}, headers={"Content-Security-Policy": FRAMES})


def page(request: HttpRequest):
    if not _host_ok(request):
        return JSONResponse({"error": "wrong_host"}, status_code=421, headers={"Content-Security-Policy": FRAMES})
    return HTMLResponse(PAGE, headers={"Content-Security-Policy": FRAMES})


async def desk(request: HttpRequest):
    if not _host_ok(request):
        return JSONResponse({"error": "wrong_host"}, status_code=421)
    if request.headers.get("content-type", "").split(";")[0].strip() != "application/json":
        return JSONResponse({"error": "unsupported"}, status_code=415)
    if not _origin_ok(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        body = await request.json()
    except json.JSONDecodeError:
        return JSONResponse({"error": "bad_request"}, status_code=400)
    action = str((body or {}).get("id") or "")
    headers = {"Content-Security-Policy": FRAMES}
    try:
        if action in DRAFTS:
            return JSONResponse({"id": action, "draft": draft_for(action)}, headers=headers)
        if action in calls():
            return JSONResponse(perform(action), headers=headers)
    except (McpError, KeyError, TypeError) as error:
        return JSONResponse({"id": action, "error": "draft_failed", "message": str(error)}, status_code=502, headers=headers)
    return JSONResponse({"error": "unknown"}, status_code=404, headers=headers)


app = Starlette(routes=[
    Route("/health", health, methods=["GET"]),
    Route("/", page, methods=["GET"]),
    Route("/desk", desk, methods=["POST"]),
])


def main():
    port = int(os.environ.get("HTTP_PORT", "8000"))
    uvicorn.run(app, host=(os.getenv("HTTP_HOST") or "127.0.0.1"), port=port, access_log=True, log_level="info")


if __name__ == "__main__":
    main()
