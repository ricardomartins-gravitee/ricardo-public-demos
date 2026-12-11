# AI Agent Inspector

Its own inspector. The page is the public one, with a name and an icon for each agent a playground lists. It does not include Gravitee's add-on, so the Lab shows this row alone. The two cannot run together: both listen on port 9002.

Mount the playground's list at `/opt/agent-inspector-agents/agents.json` on `ricardo-public-demos-agent-inspector`. With no file, the page is the public one, with the octopus in the header.

```yaml
include:
  - ../../addons/ai-agent-inspector/compose.yml

services:
  ricardo-public-demos-agent-inspector:
    volumes:
      - ./apps/inspector/agents.json:/opt/agent-inspector-agents/agents.json:ro
```

The list is a JSON array, or `{"agents": [ ... ]}`. `match` is the part of the gateway path that identifies the agent. `icon` is a Phosphor class (`ph-bed`). The page already loads Phosphor.

```json
[
  {"match": "/booking-desk", "id": "booking", "name": "Booking desk", "icon": "ph-bed", "color": "#0f766e"}
]
```

One guest question is one row. The row's id is the gateway request id: the transaction id on the guest's call, which an agent forwards as `X-Gravitee-Transaction-Id` so the gateway keeps it on the calls that question caused. Open the row to see who did what, as separate steps: Human, Agent, and MCP. A later question has its own request id and its own row. The MCP session setup is left out: initialize, the initialized notification, the event-stream GET, the session DELETE, and an agent-card fetch. A row is titled with the guest's words only when the guest sent them.
