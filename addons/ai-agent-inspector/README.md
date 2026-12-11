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

A flow shows every listed agent whose path appears in that flow. The first one, the call that entered the gateway, is also drawn on the agent cards. A gateway call made while that request is open is a step inside the agent, with its path and its time. That includes another agent, a tool call and a model call. A call that is recorded before the agent row, such as `POST /hotels-mcp/mcp`, is pulled into that agent when the agent row appears. The MCP session setup is left out: initialize, the initialized notification, the event-stream GET and the session DELETE. Fetching an agent card is left out too. A row is titled with the guest's words only when the guest sent them. The next question the guest asks is its own row.
