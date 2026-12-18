# Sample desk

The page for the ACME Labs playground. Its buttons call the samples API through the gateway, or ask the MCP tools about AURORA-1. The browser does not receive an API key.

A question calls `listStudySamples`. It does not call the samples HTTP API, and it does not request an export. An export is a separate button, and the answer waits for a data manager.

## Endpoints

| Method | Path | What it does |
|---|---|---|
| GET | `/health` | `{"status": "ok"}` |
| GET | `/` | The desk page |
| POST | `/desk` | `{"id": "<button>"}`. A question returns `answer`. An API call returns `status` and `body`. |

A POST that is not JSON is `415`. A POST whose `Origin` is not this page is `403`. A `Host` outside the desk's names is `421`. `/health` skips both checks.

## Environment

| Variable | Meaning | Default |
|---|---|---|
| `HTTP_HOST` | Address it binds. Empty binds to loopback. | `127.0.0.1` |
| `HTTP_PORT` | Port it listens on. | `8000` |
| `ACME_LABS_GATEWAY_URL` | Gateway the sample calls and the tools use. | `http://apim-gateway:8082` |
| `ACME_LABS_BACKEND_URL` | Samples process, for the direct button. | `http://acme-labs-samples:8000` |
| `ACME_LABS_MCP_URL` | Tool endpoint. | `{gateway}/acme-labs/tools/` |
| `ACME_LABS_LAB_KEY` | Key of the lab plan. | empty |
| `ACME_LABS_PARTNER_KEY` | Key of the partner plan. | empty |
| `ACME_LABS_AGENT_KEY` | Key of the desk on the tool endpoint. | empty |

The compose file sets the keys from the playground's settings. This README does not hold those values.

## Run

```sh
python server.py
```

## Tests

```sh
python -m unittest discover -s tests -t .
```
