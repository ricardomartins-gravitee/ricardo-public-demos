# ACME Clinic chart

Simulated chart for Maya Chen and Owen Brooks. The authorization desk reads it through the gateway. A packet stays here until a clinician would send it. Nothing is sent to a payer.

## Endpoints

| Method | Path | What it returns |
|---|---|---|
| GET | `/health` | `{"status": "ok"}` |
| GET | `/openapi.json` | The OpenAPI document |
| GET | `/v1/patients` | Maya Chen and Owen Brooks |
| GET | `/v1/patients/{id}` | One patient |
| GET | `/v1/patients/{id}/chart` | The order, the notes and the evidence |
| GET | `/v1/patients/{id}/results` | Results whose `released` is true |
| GET | `/v1/payers/{payer}/rules/{procedure}` | The evidence Northwind Health asks for |
| POST | `/v1/packets` | A packet with status `waiting-for-clinician` |

`X-Acme-Clinic-Actor: patient` may call the results path. The same stamp on the chart or on a packet is `403`. `X-Acme-Clinic-Actor: clinic` may read the chart and hold a packet. A call with no stamp is the direct path, which skips those limits. The gateway adds the stamp from the plan.

The context path `/acme-clinic` is stripped, so the gateway and a direct call share these paths.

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
