"""ACME Clinic chart. Simulated patients, one payer rule, and a packet that waits.

The gateway stamps X-Acme-Clinic-Actor. A patient stamp may read a released result.
A clinic stamp may read the chart and hold a packet. A call with no stamp reached this
process directly and skips those limits.
"""

import json
import os
from datetime import date
from pathlib import Path

import uvicorn
from starlette.applications import Starlette
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from records import build

_APP_DIR = Path(__file__).resolve().parent
with (_APP_DIR / "openapi.json").open(encoding="utf-8") as openapi_file:
    OPENAPI_DOCUMENT = json.load(openapi_file)

CHART = build(date.today())
PACKETS = []
_CONTEXT = "/acme-clinic"


class StripContext(BaseHTTPMiddleware):
    """Map the gateway context path onto the same handlers as a direct call."""

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path == _CONTEXT or path.startswith(f"{_CONTEXT}/"):
            stripped = path[len(_CONTEXT):] or "/"
            request.scope["path"] = stripped
            request.scope["raw_path"] = stripped.encode("utf-8")
        return await call_next(request)


def health(_request: Request):
    return JSONResponse({"status": "ok"})


def serve_openapi(_request: Request):
    return JSONResponse(OPENAPI_DOCUMENT)


def problem(status, error, message):
    return JSONResponse({"error": error, "message": message}, status_code=status)


def actor(request):
    return (request.headers.get("x-acme-clinic-actor") or "").casefold()


def patient_only_results(request):
    if actor(request) == "patient":
        return problem(403, "forbidden", "A patient key can read a released result only.")
    return None


def list_patients(_request: Request):
    rows = list(CHART["patients"].values())
    return JSONResponse({"simulated": True, "asOf": CHART["asOf"], "count": len(rows), "patients": rows})


def get_patient(request: Request):
    refused = patient_only_results(request)
    if refused:
        return refused
    patient = CHART["patients"].get(request.path_params["id"])
    if patient is None:
        return problem(404, "not_found", "No patient has that id.")
    return JSONResponse(patient)


def get_chart(request: Request):
    refused = patient_only_results(request)
    if refused:
        return refused
    patient_id = request.path_params["id"]
    patient = CHART["patients"].get(patient_id)
    chart = CHART["charts"].get(patient_id)
    if patient is None or chart is None:
        return problem(404, "not_found", "No chart has that patient id.")
    return JSONResponse({
        "simulated": True,
        "asOf": CHART["asOf"],
        "patient": patient_id,
        "patientName": patient["name"],
        "order": CHART["orders"][patient_id],
        "notes": chart["notes"],
        "evidence": chart["evidence"],
    })


def get_results(request: Request):
    patient_id = request.path_params["id"]
    if patient_id not in CHART["patients"]:
        return problem(404, "not_found", "No patient has that id.")
    released = [row for row in CHART["results"][patient_id] if row["released"]]
    return JSONResponse({
        "simulated": True,
        "patient": patient_id,
        "patientName": CHART["patients"][patient_id]["name"],
        "results": released,
    })


def get_rule(request: Request):
    refused = patient_only_results(request)
    if refused:
        return refused
    rule = CHART["rules"].get((request.path_params["payer"], request.path_params["procedure"]))
    if rule is None:
        return problem(404, "not_found", "No payer rule has that procedure.")
    return JSONResponse({"simulated": True, **rule})


async def hold_packet(request: Request):
    if actor(request) == "patient":
        return problem(403, "forbidden", "A patient key cannot hold a packet. The clinic does.")
    try:
        body = await request.json()
    except json.JSONDecodeError:
        return problem(400, "bad_request", "The packet needs a JSON body.")
    patient_id = str((body or {}).get("patient") or "")
    order_id = str((body or {}).get("order") or "")
    order = CHART["orders"].get(patient_id)
    if order is None or order["id"] != order_id:
        return problem(404, "not_found", "That order is not on the patient's chart.")
    packet = {
        "id": f"PKT-{len(PACKETS) + 1}",
        "status": "waiting-for-clinician",
        "patient": patient_id,
        "order": order_id,
        "simulated": True,
    }
    PACKETS.append(packet)
    return JSONResponse(packet, status_code=201)


routes = [
    Route("/health", health, methods=["GET"]),
    Route("/openapi.json", serve_openapi, methods=["GET"]),
    Route("/v1/patients", list_patients, methods=["GET"]),
    Route("/v1/patients/{id}", get_patient, methods=["GET"]),
    Route("/v1/patients/{id}/chart", get_chart, methods=["GET"]),
    Route("/v1/patients/{id}/results", get_results, methods=["GET"]),
    Route("/v1/payers/{payer}/rules/{procedure}", get_rule, methods=["GET"]),
    Route("/v1/packets", hold_packet, methods=["POST"]),
]

app = Starlette(routes=routes)
app.add_middleware(StripContext)


def main():
    port = int(os.environ.get("HTTP_PORT", "8000"))
    uvicorn.run(app, host=(os.getenv("HTTP_HOST") or "127.0.0.1"), port=port, access_log=True, log_level="info")


if __name__ == "__main__":
    main()
