"""Shared Services API — read-only catalog, plus a GraphQL query and a WebSocket reply.

POST /v1/services is not implemented. Starlette answers 405. The gateway refuses that
method before the request reaches this process, and the two refusals are not the same body.
"""

import json
import os
import re
from pathlib import Path

import uvicorn
from starlette.applications import Starlette
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route, WebSocketRoute
from starlette.websockets import WebSocket, WebSocketDisconnect

from catalog import (
    get_notice,
    get_service,
    get_service_v2,
    list_notices_envelope,
    list_services_envelope,
    list_services_v2_envelope,
)

_APP_DIR = Path(__file__).resolve().parent
with (_APP_DIR / "openapi.json").open(encoding="utf-8") as openapi_file:
    OPENAPI_DOCUMENT = json.load(openapi_file)

# Longer prefixes first, so /shared-services-v2 is not read as /shared-services.
_CONTEXT_PREFIXES = (
    "/shared-services-v2",
    "/platform-notices",
    "/shared-services",
    "/service-identity",
    "/service-query",
    "/service-status",
)
_SERVICE_QUERY = re.compile(r"""service\s*\(\s*id\s*:\s*["']([^"']+)["']\s*\)\s*\{([^}]*)\}""", re.S)
# Accepted WebSocket handshakes. A gateway refusal never opens this socket.
ws_accepts = 0


class NormalizeSharedServicesPrefix(BaseHTTPMiddleware):
    """Map a gateway context path onto the same handlers as the path without it."""

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        for prefix in _CONTEXT_PREFIXES:
            if path == prefix or path.startswith(f"{prefix}/"):
                stripped = path[len(prefix) :] or "/"
                request.scope["path"] = stripped
                request.scope["raw_path"] = stripped.encode("utf-8")
                break
        return await call_next(request)


def health(_request: Request):
    return JSONResponse({"status": "ok"})


def serve_openapi(_request: Request):
    return JSONResponse(OPENAPI_DOCUMENT)


def list_services(_request: Request):
    return JSONResponse(list_services_envelope())


def post_services(_request: Request):
    """The catalog does not accept writes. The gateway refuses POST before this runs."""
    return JSONResponse({"detail": "Method Not Allowed", "source": "backend"}, status_code=405)


def list_services_v2(_request: Request):
    return JSONResponse(list_services_v2_envelope())


def get_service_v2_by_id(request: Request):
    service_id = request.path_params["id"]
    service = get_service_v2(service_id)
    if service is None:
        return JSONResponse(
            {
                "error": "not_found",
                "message": f"No service has the id {service_id}.",
            },
            status_code=404,
        )
    return JSONResponse(service)


def list_notices(_request: Request):
    return JSONResponse(list_notices_envelope())


def get_notice_by_id(request: Request):
    notice_id = request.path_params["id"]
    notice = get_notice(notice_id)
    if notice is None:
        return JSONResponse(
            {
                "error": "not_found",
                "message": f"No notice has the id {notice_id}.",
            },
            status_code=404,
        )
    return JSONResponse(notice)


def websocket_accepts(_request: Request):
    return JSONResponse({"accepts": ws_accepts})


async def graphql_query(request: Request):
    try:
        body = await request.json()
    except json.JSONDecodeError:
        return JSONResponse({"errors": [{"message": "The query is missing."}]}, status_code=400)
    query = str((body or {}).get("query") or "")
    found = _SERVICE_QUERY.search(query)
    if not found:
        return JSONResponse({"errors": [{"message": "The query must select service(id)."}]}, status_code=400)
    service = get_service(found.group(1))
    if service is None:
        return JSONResponse({"data": {"service": None}})
    fields = [part.strip() for part in found.group(2).replace(",", " ").split() if part.strip()]
    selected = {name: service[name] for name in fields if name in service}
    return JSONResponse({"data": {"service": selected}})


async def service_socket(websocket: WebSocket):
    global ws_accepts
    await websocket.accept()
    ws_accepts += 1
    try:
        text = await websocket.receive_text()
    except WebSocketDisconnect:
        return
    if text.strip() == "get-status":
        await websocket.send_text("service-001")
    await websocket.close()


def get_service_by_id(request: Request):
    service_id = request.path_params["id"]
    service = get_service(service_id)
    if service is None:
        return JSONResponse(
            {
                "error": "not_found",
                "message": f"No service has the id {service_id}.",
            },
            status_code=404,
        )
    return JSONResponse(service)


routes = [
    Route("/health", health, methods=["GET"]),
    Route("/openapi.json", serve_openapi, methods=["GET"]),
    Route("/v1/health", health, methods=["GET"]),
    Route("/v1/services", list_services, methods=["GET"]),
    Route("/v1/services", post_services, methods=["POST"]),
    Route("/v1/services/{id}", get_service_by_id, methods=["GET"]),
    Route("/v2/health", health, methods=["GET"]),
    Route("/v2/services", list_services_v2, methods=["GET"]),
    Route("/v2/services/{id}", get_service_v2_by_id, methods=["GET"]),
    Route("/v1/notices", list_notices, methods=["GET"]),
    Route("/v1/notices/{id}", get_notice_by_id, methods=["GET"]),
    Route("/graphql", graphql_query, methods=["POST"]),
    Route("/ws/accepts", websocket_accepts, methods=["GET"]),
    WebSocketRoute("/ws", service_socket),
    WebSocketRoute("/", service_socket),
]

app = Starlette(routes=routes)
app.add_middleware(NormalizeSharedServicesPrefix)


def main():
    port = int(os.environ.get("HTTP_PORT", "8000"))
    uvicorn.run(app, host=(os.getenv("HTTP_HOST") or "127.0.0.1"), port=port, access_log=True, log_level="info")


if __name__ == "__main__":
    main()
