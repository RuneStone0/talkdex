---
name: shadow-webhook-hunting
description: "Use when hunting stale SaaS webhook trust."
version: 1.0.0
author: bug-bounty-hunter
license: MIT
source: [tagfJRNAcEU]
metadata:
  hermes:
    tags: [webhook, saas, integration, ssrf, trust, bug-bounty, authorization]
    related_skills: [graphql-access-control-hunting, bug-bounty-program-triage]
---

# Shadow webhooks

A shadow webhook is a SaaS event connection that stays trusted after one of its four supporting
facts goes uncertain: who owns the destination, whether the destination still exists, whether the
receiver validates the request, or who is accountable inside the company (DEF CON 34, Sumit, [01:39]).

The talk's one-line frame is worth keeping: a stale endpoint is hygiene, a stale trusted event path
with impact is a finding (DEF CON 34, Sumit, [04:00]).

Any target named in the case study is not a target. This skill is the method only.

## When to Use

- A target's product sends webhooks or events to customer-supplied URLs, or receives them from third
  parties (payment, CI, chat, monitoring).
- You have found an integration page, an app directory, or a repository or org settings screen with a
  webhooks tab.
- You are looking at a destination host that resolves to a parked domain, a deleted cloud function, or
  a container namespace that could be reused.

## The five parts

Split every candidate into these, because the bug lives in exactly one of them (DEF CON 34, Sumit,
[01:56]):

| Part | What it is | What fails |
|---|---|---|
| Source | the SaaS system sending the event | still sends after the customer retired the integration |
| Registry | where the webhook is configured | config outlives the project that made it |
| Destination | where events go | domain expired, function deleted, tunnel reused |
| Validator | the receiver's signature logic | accepts unsigned or stale requests |
| Owner | the human or team accountable | departed, and nobody knows |

The four failure patterns the talk names are retired destination, reclaimable infrastructure, weak
validation and orphaned owner (DEF CON 34, Sumit, [03:11]).

## Procedure

1. **Inventory the registries, not the URLs.** Write down every place an event path can be created:
   repository and org webhooks, app directory installs, event API URLs, CI and CD systems, monitoring
   and incident tools (DEF CON 34, Sumit, [02:35]). A callback URL alone is just a URL; the registry
   is what tells you who trusted it, which events it receives, whether signing is on, who owns it and
   when it last delivered (DEF CON 34, Sumit, [05:09]).
2. **Record the six fields per entry**: platform, source asset, callback, owner, signing status, last
   delivery (DEF CON 34, Sumit, [05:40]). These six are what a triager will ask for.
3. **Classify the destination.** Resolve it, check whether the domain is for sale or expired, whether
   the host answers at all, and whether the path looks like a deleted function or a reused tunnel
   (DEF CON 34, Sumit, [03:21]). Record last delivery: a hook that has not delivered in months is a
   different claim from one firing hourly.
4. **Fingerprint ownership.** If the destination belongs to a third party whose records show no
   relationship to the target's customer, that gap is the point. Do not try to log in, register the
   domain, or claim the cloud resource. Ownership uncertainty is provable from public records.
5. **Validate with synthetic events only.** Use platform-native test deliveries and synthetic repo or
   project events, with sanitised metadata and your own controlled receiver logs (DEF CON 34, Sumit,
   [06:52]). The talk's rule is blunt: if the proof depends on someone else's data, the proof is
   already wrong (DEF CON 34, Sumit, [07:22]).
6. **Test the validator separately from the destination.** Send a deliberately forged request in the
   platform's own format with an invalid signature to the receiver. A weak receiver answers 200 with
   signature check false and timestamp check false, which is the dangerous pattern: the URL is being
   treated as the security boundary (DEF CON 34, Sumit, [10:01]). A hardened one answers 401
   (DEF CON 34, Sumit, [10:39]).
7. **Run the control case.** Send one correctly signed request and show it is accepted. Without the
   control you have only shown that a receiver blocks everything, which proves nothing
   (DEF CON 34, Sumit, [11:00]).
8. **Score it against the five reportability facts** before writing anything: trusted source still
   active, live delivery proven, clear ownership gap, validation weak or absent, meaningful payload or
   workflow (DEF CON 34, Sumit, [11:32]). Missing any of the five turns the report into cleanup work.

## Evidence and impact

Package it in the order the talk uses (DEF CON 34, Sumit, [12:17]):

1. affected asset and the registry screenshot showing the trust edge
2. callback destination evidence, including why ownership or lifecycle is questionable
3. the delivery proof, with the payload category stated as synthetic
4. the validation result, plus the control case

Impact is decided by what the events carry, not by the hook existing. The same pattern is emoji
reactions or incident metadata (DEF CON 34, Sumit, [06:28]). Say which one it is.

## Automatable vs not

Automatable, and cheap:
- enumerating webhook registries where the API or UI is reachable with your own account
- resolving every callback destination and flagging dead, parked, expired or reusable hosts
- comparing last-delivery timestamps against destination liveness
- replaying a forged request at your own receiver to prove a validator pattern

Not automatable:
- deciding that an ownership gap matters for this customer
- choosing which event carries sensitive data, which needs product knowledge
- anything that would require receiving a real payload. That is the line the talk draws explicitly.

## Pitfalls

- Reporting the hook instead of the trust edge. "A webhook exists" is the classic reply: cool, what
  does that thing do (DEF CON 34, Sumit, [05:00]).
- Testing the destination by triggering real events. That is out of bounds on almost every programme
  and the talk says so directly (DEF CON 34, Sumit, [07:06]).
- Forgetting the control case, which makes a 401 look like a finding when it is a healthy receiver.
- Treating a secret URL as authentication. A secret URL is a key, not a signature
  (DEF CON 34, Sumit, [10:28]).
- Assuming this is one platform's bug. The talk is explicit that every enterprise workspace grows
  these paths (DEF CON 34, Sumit, [02:29]).

## Caption ledger

| Timestamp | Exact caption line |
|---|---|
| [01:39] | I define a Shadow Webhook as a SSAS event connection that remains trusted after one of |
| [04:00] | A stale endpoint by itself may be hygiene. |
| [05:09] | A callback URL alone is just a URL. |
| [05:40] | Platform, source asset, callback, owner, signing status and last delivery. |
| [07:22] | If the proof depends on connecting someone else's data, the proof is already wrong. |
| [10:01] | The signature checked false, time step checked false, result accepted without validation. |
| [11:00] | A valid signed request phase. |
| [11:32] | A shadow webhook finding becomes triageable when you can show five things. |

## Garbled or unusable

This is auto-caption text, so several terms are wrong and must not be quoted as fact:

- "SSAS" is SaaS throughout. "gyra" is Jira. "high-meg" is HMAC. "wake validation" and "this
  receiver is configured to secure validation" are both weak validation.
- "Pet A" and "Pet B" are Path A and Path B.
- "vehicle addition" in the reportability list is unrecoverable; the four other items are clear, so the
  fifth is left out of the procedure above rather than guessed.
- "the ghost road lab" is the speaker's lab name, spelling unknown.
- "classic-bound report" at [04:57] is unintelligible.

## Related

- `graphql-access-control-hunting`: same habit of testing the trust edge rather than the endpoint.
- Fix side, from the talk: inventory, assign a named owner, enforce HMAC plus timestamp window plus
  replay protection, and expire or rotate (DEF CON 34, Sumit, [12:57]).
