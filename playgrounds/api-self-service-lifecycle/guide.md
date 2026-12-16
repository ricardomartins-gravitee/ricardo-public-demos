# Partner API Workbench

This is the API Self-Service Lifecycle playground. Shared Services stays closed until the service owner approves an application. That approval issues an API key. A second application is already approved. The same subscriber controls still cover version 2.0 and Platform Notices. An approved agent calls the catalog as tools. The presenter card takes 20 minutes. The tools lesson follows it.

LLM proxies, Kafka, brokers, SSE, and webhooks are not part of this pass. They are not seeded, and the portal does not list them.

The seed publishes **Shared Services API**, **Shared Services API 2.0**, **Platform Notices API**, **Service query**, **Service identity**, and **Shared Services tools** into DEFAULT. **Consumer App B**, **Probe caller**, and **Audit agent** are already approved. You create **Consumer App A** during the pass.

[Platform administrator](account:admin "Gamma console: Platform administrator") opens the platform. [Developer](account:user) requests access. [Service owner](account:api1) approves and revokes. The seed creates the row for the service owner.

```mermaid
flowchart LR
  portal[Portal] --> approve[Approve App A]
  approve --> get[GET service-001]
  get --> post[POST denied]
  post --> socket[WebSocket or GraphQL]
  socket --> revoke[Revoke A]
  revoke --> b[App B still works]
  b --> tools[Agent tools]
```

## 1. Approve the REST call

Minutes 0 to 4. Open the [Developer Portal](http://localhost:8085/next/) and sign in as [Developer](account:user).

1. Open **Shared Services API**. Show `GET /v1/services/{id}` and the example for `service-001`.
2. Create an application named exactly `Consumer App A`.
3. Subscribe it to the **API Key** plan. Leave the key empty. The subscription stays pending.

In the [Gamma console](http://localhost:8086), sign in as [Service owner](account:api1). Open **Shared Services API**, then **Consumers**. Accept Consumer App A and copy the key the platform generated.

Open [Call Stage](http://localhost:8155). Choose **With a key**, paste that key, and press **Call**. The status is 200 and the list includes `service-001`.

## 2. Deny a POST at the gateway

Minutes 4 to 8. Stay on [Call Stage](http://localhost:8155) with Consumer App A's key still in the panel.

1. Choose **POST with a key** and press **Call**. Gravitee answers. The API is not called. The status is 405, and the body does not contain `"source": "backend"`.
2. Choose **Backend POST** and press **Call**. That request goes to port 8140 and skips the gateway. The status is 405 and the body is `{"detail":"Method Not Allowed","source":"backend"}`.

The rule is the shared policy group **Subscriber controls**: GET, HEAD, and OPTIONS only. The 60-a-minute and 5000-a-day limits on that group are unchanged.

## 3. Query the service

Minutes 8 to 13. Use GraphQL for this window. The WebSocket is the next section.

Open [Call Stage](http://localhost:8155). Choose **GraphQL query** and press **Call**. This is a GraphQL query, not another REST call. The page posts to `http://localhost:8082/service-query/graphql` with Consumer App B's query key in `X-Gravitee-Api-Key` and this body:

```json
{"query":"{ service(id: \"service-001\") { id name } }"}
```

The request on the diagram shows that query. The data is `service-001` and `Reporting Service`, and no other field. Choose **GraphQL, no key** and press **Call**. The status is 401 or 403, and the query is not run. This proxy does not apply a policy per field.

gRPC is not on this gateway. Use the GraphQL call when you need the second protocol.

## Open the WebSocket

On [Call Stage](http://localhost:8155), choose **WebSocket** and press **Call**. The address is `ws://localhost:8082/service-status`, with no trailing slash. The status is 101 and the message is `service-001`.

In the [Gamma console](http://localhost:8086), **Service status** has a **WebSocket** entrypoint. Its QoS is none. The plan is **Open**. No API key, and no application is subscribed. There is no Kafka, broker, SSE, or webhook.

## 4. Revoke App A and keep App B

Minutes 13 to 17. Stay signed in as [Service owner](account:api1). Open **Shared Services API**, **Consumers**, Consumer App A, and **Revoke** the key you called with. Do not revoke Consumer App B.

On [Call Stage](http://localhost:8155), **With a key** and App A's key is 401 or 403. Paste **Consumer App B: API key** and press **Call**. The status is 200 and the list includes `service-001`.

## 5. If a step fails

Minutes 17 to 20. Use this only when the pass stalls.

- The portal shows another demo. Re-seed this playground. It publishes into the DEFAULT portal.
- POST contains `"source": "backend"`. That was port 8140. Call the gateway on port 8082.
- gRPC, an OTel trace, Gravitee Kubernetes Operator, and Terraform are blocked. Do not spend this window on them. The blocked list says why. The WebSocket is **Service status**, opened from Call Stage. The client certificate plan is on Platform Notices. Do not subscribe an application to it.

## 6. Spend a disposable limit

On demand. **Probe rate** allows 2 calls a minute. **Probe quota** allows 2 calls a day. Neither plan uses **Subscriber controls**, so the shared 60-a-minute and 5000-a-day limits stay as they are.

Call `http://localhost:8082/shared-services/v1/services` with **Probe caller: rate key** three times. The third status is 429 from the rate limit. Wait one minute and the same key works again. Repeat with **Probe caller: quota key**. The third status is 429 from the quota. That counter lasts the day. Re-seed does not clear it.

## 7. Use a short-lived token

On demand. Open [Call Stage](http://localhost:8155) and choose **With a token**. The status is 200. Choose **Invalid token**. The gateway rejects `Bearer not-a-token`.

The token from **With a token** lasts 120 seconds. Call with that same bearer after it expires. Access Management reports it inactive and the gateway rejects it. A new token is accepted.

## 8. Show a signed token

On demand. **Service identity** is a separate API. Its plan checks an RS256 signature. It is not a plan on Shared Services API.

Sign a JWT with **Service identity: signing material** from **Details**. That value is base64 of a PKCS#1 key. Set `client_id` to `partner-b` and `sub` to `partner`. Consumer App B is already subscribed to this plan. Call `http://localhost:8082/service-identity/v1/services/service-001` with `Authorization: Bearer` and that token. The status is 200 and the id is `service-001`.

Sign again with any other key. The gateway rejects the token.

## 9. Read analytics and export the API

On demand. In the [Gamma console](http://localhost:8086), open **Shared Services API**, then **Analytics**. Filter by **Consumer App A** and by **Consumer App B**. A successful call and a rejected call are both there.

On the gateway container, the technical API at `http://127.0.0.1:18082/_node/metrics/prometheus` serves Prometheus text. One series is `generic_events`.

Export **Shared Services API** from the console, or `GET /management/v2/environments/DEFAULT/apis/{apiId}/_export/definition`. The export has no API key and no signing material. The keys live on subscriptions, not in that file. The Access token plan's resource still contains the caller client secret, because the plan stores it.

## 10. Call the API as tools

The seed published **Shared Services tools** at `http://localhost:8082/shared-services-tools/`. The agent speaks MCP to that address. Gravitee checks the agent, applies the policies, and calls Shared Services. The agent is not given the API address.

Stay signed in as [Service owner](account:api1). In the [Gamma console](http://localhost:8086), open **APIs**, then **Shared Services tools**.

1. Open the tools. The endpoint grants **listServices** and **getService**. **getHealth** is on the API and is not a tool.
2. Open **Policies** and show the flow named **Guardrails**. It applies to a tool call: 30 calls a minute, 500 calls a day, and a 32 KB request limit. An accepted tool call carries `X-Shared-Services: accepted`.
3. Open the plan named **Agent**. It is an API key plan. **Audit agent** is subscribed to it. Copy the key from **Details**, under **Audit agent: API key**.

Open [MCPJam Inspector](http://localhost:6274/#token=gravitee-lab-local-inspector). The link carries the key that signs your browser in. The first time, a dialog offers a server URL. Click **Set up later**.

1. Open **Connect**, then **Add Server**.
2. Name it `shared-services`. Leave the connection type on **HTTP**. Set the URL to `http://apim-gateway:8082/shared-services-tools/`.
3. Open **Connection overrides** and add a header. The name is `X-Gravitee-Api-Key`. The value is the Audit agent key. Click **Add Server**.
4. Under **Inspect**, open **Tools**. The list is listServices and getService. getHealth is not there.
5. Open **listServices** and run it. The answer includes `service-001`. Gravitee called the API.

That key is for the tool endpoint. It is not the key you revoked, and it is not the token.

## 11. Show the client certificate plan

On demand. Open the [Gamma console](http://localhost:8086) and sign in as [Service owner](account:api1). Open **APIs**, then **Platform Notices API**, then **Plans**.

**Client certificate** is published beside **API Key**. It requires a client certificate on the application. The seed registers no certificate and subscribes no application to this plan, so a subscription to it is not part of the pass. The API Key plan on this API is unchanged. The plans on Shared Services API are unchanged.

## Out of scope

LLM proxies, Kafka, brokers, SSE, and webhooks. This playground does not seed them. The MCP studio and the agent tools are seeded.

## Blocked

- **gRPC.** This gateway image has no gRPC entrypoint, so `GetService` cannot be enforced at the gateway. It is not mocked.
- **mTLS call.** Platform Notices API publishes the **Client certificate** plan. It requires a client certificate. No certificate is seeded, and no application is subscribed, so the pass does not subscribe to it or call through it. The seeder cannot attach a certificate to an application, and the shared listener is left unchanged.
- **OpenTelemetry.** The reporter plugin is installed. No collector endpoint is configured, and this playground does not set one on the shared gateway.
- **Gravitee Kubernetes Operator.** `kubectl` has no cluster context.
- **Terraform.** `terraform` is not installed, so there is no apply and no rollback.

## Checklist

| Module | Status |
|---|---|
| Portal, approve App A, GET service-001 | Verified live |
| POST denied by the gateway, distinct from the backend 405 | Verified live |
| App B preapproved, revoke A, B still 200 | Verified live |
| WebSocket on Service status, QoS none, message service-001 | Live on Call Stage |
| GraphQL selected fields, missing key denied | Verified live |
| Disposable rate limit and quota, base limits unchanged | Verified on demand |
| Fresh token, invalid token, expired token | Verified on demand |
| JWT accepted, bad signature rejected | Verified on demand |
| Analytics for two consumers and a denial | Verified on demand |
| One scraped gateway metric, `generic_events` | Verified on demand |
| API export has no API keys or signing key; the access-token client secret stays in the plan | Verified on demand |
| Client certificate plan on Platform Notices, no certificate and no subscription | Seeded, not called |
| gRPC, OTel, GKO, Terraform | Blocked |
| MCP studio, Shared Services tools, Audit agent | Seeded |
| LLM proxies, Kafka, brokers, SSE, webhooks | Out of scope |

## Start again

1. In the [Gamma console](http://localhost:8086), close Consumer App A's subscription and delete the application.
2. Re-seed this playground in the Lab UI.

Re-seed republishes the REST APIs, Consumer App B, the probe plans, Service query, Service identity, the subscriber controls, the tool endpoint, and this portal. Audit agent, Shared Services gateway, and Shared Services caller stay. Consumer App A is absent. The shared limits stay 60 a minute and 5000 a day.

## If something does not work

- **The API is missing.** Start the playground, or re-seed it. The seed is done when `api-self-service-lifecycle-seed` has exited successfully.
- **The subscription stays pending.** Sign in as the service owner, open Shared Services API, then **Consumers**, and accept Consumer App A.
- **A valid key returns 401 or 403.** Use the key from the subscription you accepted. A key you just accepted or revoked can take a few seconds to reach the gateway. A revoked Consumer App A key is supposed to be rejected. Consumer App B's key is a different key.
- **The portal shows a different demo.** Re-seed this playground. Another playground that publishes into DEFAULT replaces this content.
- **POST contains `"source": "backend"`.** Call `http://localhost:8082/shared-services/v1/services`, not port 8140.
- **The health tool is in the list.** Re-seed. The tool endpoint grants list and get only.
- **MCPJam Inspector says Open MCPJam from your terminal.** Open it from [its link](http://localhost:6274/#token=gravitee-lab-local-inspector). The link carries the key that signs the browser in.
- **The server does not connect.** The URL is `http://apim-gateway:8082/shared-services-tools/`, from inside the inspector, and the header is the Audit agent key. Without that header the endpoint rejects the session.
