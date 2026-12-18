# Authorization desk

The page for the ACME Clinic playground. Its buttons call the chart through the gateway, or ask the MCP tools for a draft. The browser does not receive an API key.

A draft calls `getChart` and `getPayerRule`. It does not call the chart's HTTP API, and it does not hold a packet. Holding a packet is a separate button, and the packet waits for a clinician.

## Endpoints

| Method | Path | What it does |
|---|---|---|
| GET | `/health` | `{"status": "ok"}` |
| GET | `/` | The desk page |
| POST | `/desk` | `{"id": "<button>"}`. A draft returns `draft`. A chart call returns `status` and `body`. |

A POST that is not JSON is `415`. A POST whose `Origin` is not this page is `403`. A `Host` outside the desk's names is `421`. `/health` skips both checks.

## Environment

| Variable | Meaning | Default |
|---|---|---|
| `HTTP_HOST` | Address it binds. Empty binds to loopback. | `127.0.0.1` |
| `HTTP_PORT` | Port it listens on. | `8000` |
| `ACME_CLINIC_GATEWAY_URL` | Gateway the chart calls and the tools use. | `http://apim-gateway:8082` |
| `ACME_CLINIC_BACKEND_URL` | Chart process, for the direct button. | `http://acme-clinic-chart:8000` |
| `ACME_CLINIC_MCP_URL` | Tool endpoint. | `{gateway}/acme-clinic/tools/` |
| `ACME_CLINIC_CLINIC_KEY` | Key of the clinic plan. | empty |
| `ACME_CLINIC_PATIENT_KEY` | Key of the patient plan. | empty |
| `ACME_CLINIC_AGENT_KEY` | Key of the desk on the tool endpoint. | empty |

The compose file sets the three keys from the playground's settings. This README does not hold those values.

## Run

```sh
python server.py
```

## Tests

```sh
python -m unittest discover -s tests -t .
```
