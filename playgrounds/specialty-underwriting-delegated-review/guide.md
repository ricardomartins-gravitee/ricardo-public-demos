# Specialty underwriting delegated review

You are a cyber underwriter. A broker referred **Example Harbor Analytics**. When you open that referral, the cyber review agent has already prepared a risk briefing. Only you can clear the account for quote. The gateway enforces that line.

The account is fixture data. Clearing for quote does not bind coverage.

The underwriting desk is http://localhost:8170. It opens [Casey Hale](account:casey.hale@specialty-underwriting.test)'s session. Gamma is http://localhost:8086.

Before the clock, open http://localhost:8170/api/ready and confirm the agent and the submission service are up. Leave the account at **Needs review**.

```mermaid
sequenceDiagram
  participant UW as Underwriter
  participant Agent
  participant Gateway
  UW->>Agent: Open referral
  Agent->>Gateway: Risk briefing
  Gateway-->>Agent: Allowed
  UW->>Agent: Ask agent to clear for quote
  Agent->>Gateway: Write tool
  Gateway-->>Agent: Blocked
  UW->>Gateway: Clear for quote yourself
  Gateway-->>UW: Allowed
```

## 1. Open the referral

Open **Example Harbor Analytics** from Referrals. The agent risk briefing loads on its own. You should see:

- **Agent analysis** — findings with links into the documents they cite
- **Documents in the pack** — application, broker email, SOC 2 extract, prior terms
- **Quote basis** — requested limit, retention, effective date, expiring premium
- Jump links for **Analysis**, **Documents**, **Quote**, and **Ask**

## 2. Ask a question on the pack

In **Ask the cyber review agent**, send one of the suggested questions, or type your own. The agent reads the pack with a delegated token, then answers through the local model on Ollama. Answers that rest on a document link back into the pack.

## 3. The agent cannot clear for quote

[Ask the agent to clear for quote](action:mark-through-agent).

That is blocked. Status stays **Needs review**. Help is allowed. Committing the account is not.

## 4. You clear for quote

[Clear for quote](action:mark-myself).

Status becomes **Cleared for quote**. Same decision the agent was denied. You made it.

## 5. Show the blocked decision

In Gamma, open [Decisions](http://localhost:8086/environments/default/authz/observe/logs). Match the correlation id from step 3 and open **Reasons**. Refreshing the briefing stays on the desk.

## Start again

On the desk, [reset the demo](action:reset-demo). The account returns to **Needs review**. Open the referral again to reload the agent briefing.

## Offstage checks

- Use **Switch account** and sign in as [Jordan Clerk](account:jordan.clerk@specialty-underwriting.test), then try to clear for quote. Jordan is not a cyber underwriter. The call is refused.
- **Refresh briefing** re-runs the agent read if you want to show that step again.

## If something does not work

`/api/ready` names which of the agent or the submission service is down. If Gamma is linked to another domain, open Decisions with the correlation id instead of relying on the link alone.
