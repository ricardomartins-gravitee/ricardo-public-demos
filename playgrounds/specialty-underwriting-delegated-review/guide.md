# Specialty underwriting delegated review

You are a cyber underwriter. A broker referred **Example Harbor Analytics**. A specialist agent can help gather the risk picture. Only you can clear the account for quote. The gateway enforces that line.

The account is fixture data. Clearing for quote does not bind coverage.

The underwriting desk is http://localhost:8170. It opens [Casey Hale](account:casey.hale@specialty-underwriting.test)'s session. Gamma is http://localhost:8086.

Before the clock, open http://localhost:8170/api/ready and confirm the agent and the submission service are up. Leave the account at **Needs review**.

```mermaid
sequenceDiagram
  participant UW as Underwriter
  participant Agent
  participant Gateway
  UW->>Agent: Ask for risk briefing
  Agent->>Gateway: Read tools, as the underwriter
  Gateway-->>Agent: Allowed
  UW->>Agent: Ask agent to clear for quote
  Agent->>Gateway: Write tool, as the underwriter
  Gateway-->>Agent: Blocked
  UW->>Gateway: Clear for quote yourself
  Gateway-->>UW: Allowed
```

## 1. Open the referral and get a briefing

Open **Example Harbor Analytics** from Referrals. Then [ask for a risk briefing](action:read-through-agent).

The desk shows MFA and backup controls, plus the broker note. The agent helped. You still own the underwriting decision.

## 2. The agent cannot clear for quote

[Ask the agent to clear for quote](action:mark-through-agent).

That is blocked. Status stays **Needs review**. The activity line says the agent was refused. That is the proof: help is allowed, committing the account is not.

## 3. You clear for quote

[Clear for quote](action:mark-myself).

Status becomes **Cleared for quote**. Same decision the agent was denied. You made it.

## 4. Show the blocked decision

In Gamma, open Authorization, then Decisions. Match the correlation id from step 2 and open **Reasons**. The reason names the rule that blocks a delegated agent from marking ready.

## Start again

On the desk, [reset the demo](action:reset-demo). The account returns to **Needs review**. Casey signs in again.

## Offstage checks

- Use **Switch account** and sign in as [Jordan Clerk](account:jordan.clerk@specialty-underwriting.test), then try to clear for quote. Jordan is not a cyber underwriter. The call is refused.
- Technical session fields stay under **Session details** / **Last agent call** / **Technical detail**. They are not the demo story.

## If something does not work

`/api/ready` names which of the agent or the submission service is down. If Gamma is linked to another domain, open Decisions with the correlation id instead of relying on the link alone.
