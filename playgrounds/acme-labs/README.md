# ACME Labs

A first draft of a study sample desk. AURORA-1 and BIRCH-2 are simulated studies. Northwind Research and Birch Therapeutics are simulated sponsors. An export is a request that waits for a data manager. No file is written.

The desk answers by calling tools on the gateway. Those tools are the samples API. The desk does not call that API itself. Posting a result and requesting an export are separate calls, with a key, and the samples service applies the plan's stamp.

This draft's desk follows the buttons in the guide. A later draft can put a language model on the same tools. A Gamma approval window is not part of this draft: the wait is the export's status.

The playground publishes into the platform DEFAULT environment and its Developer Portal. Before starting it, stop another playground that publishes into that same portal with **Delete what it created**.

## What it teaches

- A partner key posts a result for AURORA-1. The same key is refused for BIRCH-2. The samples service on its own port accepts BIRCH-2, because that call skipped the gateway.
- The sample desk calls `listStudySamples` through the tool endpoint. It names AUR-100, which is inside three days of its stability date, and AUR-101, whose consent was withdrawn.
- A lab key can request an export. The answer is `waiting-for-data-manager`. The partner key cannot request one.

## Prerequisites

- A Lab with API Management 4.13 or later, and Docker.
- A license that includes the Gamma MCP studio modules.

The samples service and the desk are built from this worktree at start. Plan about 8 minutes the first time.

| Setting | What it controls |
|---|---|
| `RICARDO_PUBLIC_DEMOS_ACME_LABS_APIM_PASSWORD` | Password of admin in API Management. Match the platform admin password. |
| `RICARDO_PUBLIC_DEMOS_ACME_LABS_LAB_KEY` | API key of the lab plan. |
| `RICARDO_PUBLIC_DEMOS_ACME_LABS_PARTNER_KEY` | API key of the partner plan. |
| `RICARDO_PUBLIC_DEMOS_ACME_LABS_TOOL_KEY` | API key the tool endpoint uses when it calls the samples API. |
| `RICARDO_PUBLIC_DEMOS_ACME_LABS_AGENT_KEY` | API key of the desk on the tool endpoint. |
| `RICARDO_PUBLIC_DEMOS_ACME_LABS_ENV_ID` | API Management environment to publish into. The default publishes into DEFAULT. |
| `RICARDO_PUBLIC_DEMOS_ACME_LABS_PULL_POLICY` | `build` builds the samples service and the desk here. `always` pulls the published images. |

The catalog does not record a tested version set for this playground.

## Quick start

1. Open the Lab UI and select Ricardo's public demos.
2. Open **ACME Labs** and choose **Start**.

| Surface | Address |
|---|---|
| Sample desk | http://localhost:8173 |
| Gamma console | http://localhost:8086 |
| Gateway, AURORA samples | http://localhost:8082/acme-labs/v1/studies/aurora-1/samples |
| Tool endpoint | http://localhost:8082/acme-labs/tools/ |
| Samples, direct | http://localhost:8172/v1/studies/aurora-1/samples |

Follow `guide.md` beside the consoles.

## Accounts

Copy keys from **Details → Accounts**.

- **Platform administrator.** Username `admin`, for the Gamma console.
- **Lab key, partner key, tool key, and desk key.** The seed subscribes each application with the key from the setting of the same name.
