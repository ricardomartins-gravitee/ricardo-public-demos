"""ACME Labs samples. Simulated studies, consent, and a stability date.

The gateway stamps X-Acme-Labs-Actor and, for a partner, X-Acme-Labs-Study.
A partner stamp may read and post results for that study only. An export waits
for a data manager, and a partner stamp cannot request one. A call with no stamp
reached this process directly and skips those limits.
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

TODAY = date.today()
LAB = build(TODAY)
RESULTS = []
EXPORTS = []
_CONTEXT = "/acme-labs"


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
    return (request.headers.get("x-acme-labs-actor") or "").casefold()


def study_stamp(request):
    return (request.headers.get("x-acme-labs-study") or "").casefold()


def partner_blocked(request, study_id):
    if actor(request) == "partner" and study_stamp(request) != study_id:
        return problem(403, "forbidden", "A partner key can read and write its own study only.")
    return None


def days_remaining(sample):
    end = date.fromisoformat(sample["stableUntil"])
    return (end - TODAY).days


def view(sample):
    posted = [row for row in RESULTS if row["sample"] == sample["id"]]
    return {**sample, "daysRemaining": days_remaining(sample), "results": posted}


def list_studies(request: Request):
    rows = list(LAB["studies"].values())
    if actor(request) == "partner":
        rows = [row for row in rows if row["id"] == study_stamp(request)]
    return JSONResponse({"simulated": True, "asOf": LAB["asOf"], "count": len(rows), "studies": rows})


def list_samples(request: Request):
    study_id = request.path_params["id"]
    if study_id not in LAB["studies"]:
        return problem(404, "not_found", "No study has that id.")
    refused = partner_blocked(request, study_id)
    if refused:
        return refused
    rows = [view(sample) for sample in LAB["samples"] if sample["study"] == study_id]
    return JSONResponse({
        "simulated": True,
        "asOf": LAB["asOf"],
        "study": study_id,
        "studyName": LAB["studies"][study_id]["name"],
        "samples": rows,
    })


def get_sample(request: Request):
    found = next((sample for sample in LAB["samples"] if sample["id"] == request.path_params["id"]), None)
    if found is None:
        return problem(404, "not_found", "No sample has that id.")
    refused = partner_blocked(request, found["study"])
    if refused:
        return refused
    return JSONResponse(view(found))


async def post_result(request: Request):
    study_id = request.path_params["id"]
    if study_id not in LAB["studies"]:
        return problem(404, "not_found", "No study has that id.")
    refused = partner_blocked(request, study_id)
    if refused:
        return refused
    try:
        body = await request.json()
    except json.JSONDecodeError:
        return problem(400, "bad_request", "The result needs a JSON body.")
    sample_id = str((body or {}).get("sample") or "")
    found = next((sample for sample in LAB["samples"] if sample["id"] == sample_id and sample["study"] == study_id), None)
    if found is None:
        return problem(404, "not_found", "That sample is not in this study.")
    if found["consent"] != "active":
        return problem(409, "consent_withdrawn", "Consent for this sample was withdrawn. It stays in storage.")
    row = {
        "sample": sample_id,
        "name": str((body or {}).get("name") or ""),
        "value": str((body or {}).get("value") or ""),
        "simulated": True,
    }
    RESULTS.append(row)
    return JSONResponse(row, status_code=201)


async def request_export(request: Request):
    study_id = request.path_params["id"]
    if study_id not in LAB["studies"]:
        return problem(404, "not_found", "No study has that id.")
    if actor(request) == "partner":
        return problem(403, "forbidden", "A partner key cannot export a study. A data manager does.")
    export = {
        "id": f"EXP-{len(EXPORTS) + 1}",
        "status": "waiting-for-data-manager",
        "study": study_id,
        "simulated": True,
    }
    EXPORTS.append(export)
    return JSONResponse(export, status_code=202)


routes = [
    Route("/health", health, methods=["GET"]),
    Route("/openapi.json", serve_openapi, methods=["GET"]),
    Route("/v1/studies", list_studies, methods=["GET"]),
    Route("/v1/studies/{id}/samples", list_samples, methods=["GET"]),
    Route("/v1/samples/{id}", get_sample, methods=["GET"]),
    Route("/v1/studies/{id}/results", post_result, methods=["POST"]),
    Route("/v1/studies/{id}/exports", request_export, methods=["POST"]),
]

app = Starlette(routes=routes)
app.add_middleware(StripContext)


def main():
    port = int(os.environ.get("HTTP_PORT", "8000"))
    uvicorn.run(app, host=(os.getenv("HTTP_HOST") or "127.0.0.1"), port=port, access_log=True, log_level="info")


if __name__ == "__main__":
    main()
