# ACME Labs samples

Simulated samples for AURORA-1 and BIRCH-2. The sample desk reads AURORA-1 through the gateway. A partner key posts a result for AURORA-1. An export waits for a data manager and writes no file.

## Endpoints

| Method | Path | What it returns |
|---|---|---|
| GET | `/health` | `{"status": "ok"}` |
| GET | `/openapi.json` | The OpenAPI document |
| GET | `/v1/studies` | The studies this caller may see |
| GET | `/v1/studies/{id}/samples` | Samples, with `daysRemaining` and `consent` |
| GET | `/v1/samples/{id}` | One sample |
| POST | `/v1/studies/{id}/results` | Records a result when consent is active |
| POST | `/v1/studies/{id}/exports` | An export with status `waiting-for-data-manager` |

`X-Acme-Labs-Actor: partner` together with `X-Acme-Labs-Study: aurora-1` may read and post to AURORA-1. Another study is `403`. That stamp cannot export. `X-Acme-Labs-Actor: lab` may read both studies and request an export. A call with no stamp is the direct path, which skips those limits. The gateway adds the stamps from the plan.

The context path `/acme-labs` is stripped, so the gateway and a direct call share these paths.

## Environment

| Variable | Meaning | Default |
|---|---|---|
| `HTTP_HOST` | Address it binds. Empty binds to loopback. | `127.0.0.1` |
| `HTTP_PORT` | Port it listens on. | `8000` |

## Run

```sh
python server.py
```

## Tests

```sh
python -m unittest discover -s tests -t .
```
