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

A flow shows every listed agent whose path appears in that flow. The first one, the call that entered the gateway, is also drawn on the agent cards. When one agent calls another, that call is drawn on the caller's timeline instead of as another request in the list. Click the bar to open the called agent's own steps.
