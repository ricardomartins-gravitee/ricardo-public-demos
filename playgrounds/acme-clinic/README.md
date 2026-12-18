# ACME Clinic

A first draft of a clinic prior-authorization desk. Maya Chen and Owen Brooks are simulated patients. Northwind Health is a simulated payer. A packet is held for a clinician and is not sent anywhere.

The desk drafts a packet by calling tools on the gateway. Those tools are the chart API. The desk does not call that API itself. Holding the packet is a separate call, with the clinic key, and the chart answers `waiting-for-clinician`.

This draft's desk follows the buttons in the guide. A later draft can put a language model on the same tools. A Gamma approval window is not part of this draft: the wait is the packet's status.

The playground publishes into the platform DEFAULT environment and its Developer Portal. Before starting it, stop another playground that publishes into that same portal with **Delete what it created**.

## What it teaches

- A call with no key is refused by the gateway. The same chart on the chart's own port answers.
- The clinic plan stamps `X-Acme-Clinic-Actor: clinic` and can read the chart.
- The patient plan stamps `X-Acme-Clinic-Actor: patient`. The chart then refuses the chart and a packet, and returns a released result.
- The authorization desk calls `getChart` and `getPayerRule` through the tool endpoint. Maya's draft is ready. Owen's draft names the missing therapy note.
- Holding Maya's packet does not send it.

## Prerequisites

- A Lab with API Management 4.13 or later, and Docker.
- A license that includes the Gamma MCP studio modules.

The chart and the desk are built from this worktree at start. Plan about 8 minutes the first time.

| Setting | What it controls |
|---|---|
| `RICARDO_PUBLIC_DEMOS_ACME_CLINIC_APIM_PASSWORD` | Password of admin in API Management. Match the platform admin password. |
| `RICARDO_PUBLIC_DEMOS_ACME_CLINIC_CLINIC_KEY` | API key of the clinic plan. |
| `RICARDO_PUBLIC_DEMOS_ACME_CLINIC_PATIENT_KEY` | API key of the patient plan. |
| `RICARDO_PUBLIC_DEMOS_ACME_CLINIC_TOOL_KEY` | API key the tool endpoint uses when it calls the chart. |
| `RICARDO_PUBLIC_DEMOS_ACME_CLINIC_AGENT_KEY` | API key of the desk on the tool endpoint. |
| `RICARDO_PUBLIC_DEMOS_ACME_CLINIC_ENV_ID` | API Management environment to publish into. The default publishes into DEFAULT. |
| `RICARDO_PUBLIC_DEMOS_ACME_CLINIC_PULL_POLICY` | `build` builds the chart and the desk here. `always` pulls the published images. |

The catalog does not record a tested version set for this playground.

## Quick start

1. Open the Lab UI and select Ricardo's public demos.
2. Open **ACME Clinic** and choose **Start**.

| Surface | Address |
|---|---|
| Authorization desk | http://localhost:8171 |
| Gamma console | http://localhost:8086 |
| Gateway, Maya's chart | http://localhost:8082/acme-clinic/v1/patients/maya-chen/chart |
| Tool endpoint | http://localhost:8082/acme-clinic/tools/ |
| Chart, direct | http://localhost:8170/v1/patients/maya-chen/chart |

Follow `guide.md` beside the consoles.

## Accounts

Copy keys from **Details → Accounts**.

- **Platform administrator.** Username `admin`, for the Gamma console.
- **Clinic key, patient key, tool key, and desk key.** The seed subscribes each application with the key from the setting of the same name.
