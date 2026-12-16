---
name: graphql-access-control-hunting
description: "Use when hunting IDOR/BOLA in a GraphQL API."
version: 1.0.0
author: bug-bounty-hunter
license: MIT
source: [mPo-an8BUXc]
metadata:
  hermes:
    tags: [graphql, idor, bola, bopla, authorization, api, bug-bounty]
    related_skills: [bug-bounty-program-triage, bug-report-drafting, detection-lane-ops]
---

# GraphQL access control hunting

Method for finding object- and field-level authorization bugs in a GraphQL API that is in scope for a
programme you are authorised to test. The app in the source talk (Feeld) is not a target and never will
be; nothing here is a reason to touch it.

Every technique below is attributed to the talk, with the caption line kept in the ledger at the end so
the claim can be checked. Where the captions are unreadable, this file says so instead of guessing.

## When to Use

- A programme lists a GraphQL endpoint (`/graphql`, `/api/graphql`, a mobile app's API host) in scope.
- You have, or can make, two accounts, one attacker, one victim, and a proxy that keeps history.
- You captured app traffic and want to turn a pile of operations into an authorization test plan.
- You have one suspected IDOR and need to decide whether the same gap exists on sibling operations.

Not for: endpoint discovery with no accounts and no traffic (that is recon), or writing the report
(that is `bug-report-drafting`).

## The model you are testing

Three axes, and the talk's eight findings sit on all three:

| Axis | Values | Test |
|---|---|---|
| Transport | query (read) / mutation or REST verb (write) | both, per operation |
| Granularity | whole object (BOLA) vs one property of an allowed object (BOPLA) | swap the object id; then read fields the UI hides |
| Check placement | per endpoint / per operation / per object / per field | find which one is missing |

BOLA is unauthorised access to a whole object; BOPLA is unauthorised access to "a specific property
within the whole allowed object" (DEF CON 33, Bogdan Tiron, [03:40]).

The load-bearing idea: **authorization is attached per resolver, not per URL.** The same `/graphql` path
served a mutation that correctly refused an action and a mutation that wrote to another user's profile
(DEF CON 33, Bogdan Tiron, [18:45]). A 200 or a 403 from one operation tells you nothing about its
siblings, so every operation is its own test case.

Second idea: **a working denial proves a check exists, not that it covers the right pair.** The like
mutation answered "you cannot like a profile you own", and still accepted a like sent *from* a third
party while the caller was authenticated as someone else (DEF CON 33, Bogdan Tiron, [20:00]). When you
see one correct refusal, read it as a map of what the code compares, then send the pair it does not
compare.

## Setup

1. Two accounts in the same programme, same tier, same region. The talk works attacker vs "our test
   account" throughout (DEF CON 33, Bogdan Tiron, [19:31]). Never use a real user as the victim.
2. Proxy with full history, Burp is the tool named (DEF CON 33, Bogdan Tiron, [04:10]).
3. Walk the app once per account and keep the operation inventory. GraphQL operation names are your
   test index; captured names in the talk include `discover profiles`, `profile update`, `profile like`,
   `profile query` and `chat list query`, plus an unreadable one rendered "square e" (DEF CON 33, Bogdan
   Tiron, [04:23]).
4. Start an identifier table on the first pass: profile id, the per-user id the captions call "stream
   user ID", message id, channel id, media/photo id. The talk's whole chain, photo response → chat
   endpoint → message attachments, works only because ids harvested on one surface are accepted by
   another (DEF CON 33, Bogdan Tiron, [05:26]).

## Procedure

**1. Split the surface by operation, then by who supplies the id.** For each captured operation record:
does it take an object id in the input, and is that id also derivable from your own session? Operations
that accept a caller-supplied id are the candidates. In the talk the gaps were on profile update, profile
like, message delete/PUT, channel message send, chat list, channel read and the media endpoints, i.e.
almost everything (DEF CON 33, Bogdan Tiron, [16:03]), which is why the inventory step is mechanical and
not intuitive.

**2. Field-level pass (BOPLA) before object-level.** Compare what the client renders against what the
response carries for the *same* request. Blur, "premium only", hidden counts and cropped photos are
client-side; the response for a basic account already held the photo URL and a unique user id
(DEF CON 33, Bogdan Tiron, [04:55]). Then take every URL in that response and fetch it in a fresh,
unauthenticated session, and again with the other account. A blurred image whose CDN URL returns the
original is a finding with a one-line repro.

**3. Object-level pass (BOLA), one operation at a time.** Keep your own token, replace the id with the
victim's, send, and diff the response against the same call with your own id. Do it for reads and for
mutations: swapping the id in the profile-update input returned `200 OK` with the other profile id and
the new biography (DEF CON 33, Bogdan Tiron, [18:45]).

**4. Where an operation takes two ids, test the pair.** Actor and target, sender and receiver, from and
to. The classic failure is a check on one of the two. The like mutation validated actor≠target but not
sender==actor (DEF CON 33, Bogdan Tiron, [20:00]); the media endpoints validated the object id but not
"backend doesn't even check the sender ... or the receiver" (DEF CON 33, Bogdan Tiron, [08:04]).

**5. Nested and related objects.** Once a read is authorised, the nested fields inside it may not be.
The permitted "who liked you" response carried the other user's photo URL and unique id (DEF CON 33,
Bogdan Tiron, [05:26]); reading a chat yielded attachment ids that unlocked a second endpoint
(DEF CON 33, Bogdan Tiron, [06:28]). Walk one level down from every allowed object.

**6. State-changing verbs on an id you do not own.** In the talk, `DELETE` and `PUT` on
`/messages/{id}` both worked against another user's message (DEF CON 33, Bogdan Tiron, [16:03]).
Include the repeat case: issuing `DELETE` a second time on an already-deleted id returned the original
message body, i.e. the soft-delete was a toggle, not a permission check (DEF CON 33, Bogdan Tiron,
[16:59]). A `PUT` changed the victim's message text, which their existing notification then pointed at
(DEF CON 33, Bogdan Tiron, [17:56]).

**7. Follow media out of the API.** Uploads land on a third-party host and are served by an endpoint
keyed on the object id. Test: does the per-party path verify the party, and does a time-limited object
stay fetchable after the receiver's view expired? In the talk the receiver's path returned "attachment
has expired" while the sender's path still served the file (DEF CON 33, Bogdan Tiron, [12:26]). Note
precisely which layer needed auth, the media endpoint required a session, and a separate
version-prefixed endpoint leaked the unauthenticated CDN URL (DEF CON 33, Bogdan Tiron, [10:53]).

**8. Measure with a count differential.** Same query, own id then victim id, count returned rows. Three
matches on the tester's own account against 45 on the victim's is unambiguous and survives triage
(DEF CON 33, Bogdan Tiron, [22:01]). Counts beat adjectives in every report.

## Force multipliers, and what this talk actually says

The captions contain **no** discussion of introspection, aliasing, batching or rate limits. Nothing in
this section is attributed to the speaker; it is standard GraphQL practice, included because the same
authz tests have to be run at volume.

- **Introspection** gives the field list per type, which tells you which fields the UI never renders ,
  the BOPLA candidate list. Disabled introspection does not block testing: the captured traffic already
  names the fields the client uses, and error messages leak field names.
- **Aliasing** puts N object reads in one document, so a single request can carry several candidate ids
  and one request's worth of rate-limit budget. **Batching** (array of operations) does the same.
- Use these to *enumerate*, and stop when the test stops being targeted. Sending 500 aliased reads at a
  production API is volume, not evidence, and several programmes scope it out explicitly. Check the
  programme's rate-limit and automation language first; see `detection-lane-ops` for the gate.

## Evidence and impact

- One request/response pair per claim. Redact the victim id in the prose, keep it in the attachment.
- For a read: the count differential and the fields obtained that the tier/UI withholds.
- For a write: victim-side proof, the notification arriving, the message text changed, plus the
  attribution gap. The edit was labelled "edited" with no indication of who edited it, which is the
  impact sentence, not a second finding (DEF CON 33, Bogdan Tiron, [17:56]).
- For a chain, report one finding with the chain in the impact; do not file the CDN URL and the API leak
  separately.
- State the blast radius you actually enumerated. One swapped id is one object; a walkable id space is
  the multiplier, and you have to show the walk.
- End with what you did **not** test.

## Automatable vs not

| Automatable | Why |
|---|---|
| Operation inventory from a captured HAR/proxy log | parsing and classification, no judgement |
| UI-vs-response field diff for BOPLA candidates | compare rendered/known-hidden fields against JSON keys |
| Fetch every URL in a response, unauthenticated and as the second account | deterministic, cheap, high signal |
| Replay one captured request with a single id swapped, fixed victim account, diff status + shape | a two-account replay harness; flags candidates, does not decide |
| Repeat-DELETE idempotency; expired-media re-fetch | fixed sequence, fixed assertion |
| Count-differential extraction | same query, two ids, count rows |

| Not automatable | Why |
|---|---|
| Deciding that a 200 with different data *is* someone else's data | the talk's own answer: "you need someone's intuition to realize that you should not have access to someone else's response", and no tool does the comparison (DEF CON 33, Bogdan Tiron, [24:55]) |
| Choosing which field in an app-specific payload is the object id | requires reading the schema and the client |
| Nested/field authorization judgement | needs a model of what the product intends to show |
| Impact and blast radius | a business decision about one tenant vs all |
| CI/CD detection of the class | the speaker says IDORs are hard to validate in a pipeline because you cannot tell a valid id from an abused one (DEF CON 33, Bogdan Tiron, [22:41]) |

The honest split: automation finds *candidates* by replay and diff; a human with two accounts decides
whether the difference is a boundary crossing. A scanner that reports "IDOR" from a status-code change
is noise.

## Pitfalls

- **Treating `/graphql` as the endpoint.** It is a router. Test per operation name.
- **Reading a refusal as coverage.** One correct denial per operation is the norm; the bug is the pair
  it does not compare (DEF CON 33, Bogdan Tiron, [20:00]).
- **A read-only sweep.** Four of the eight were writes, profile update, like, message delete/edit,
  channel send (DEF CON 33, Bogdan Tiron, [18:45]); a GET-only pass would have missed them.
- **Trusting the blur.** Premium gating and image blurring are presentation (DEF CON 33, Bogdan Tiron,
  [04:55]); the check has to be on the resolver.
- **Confusing auth layers.** "Requires a session" and "requires the right user" are different findings;
  the media endpoint needed auth and still served anyone's file (DEF CON 33, Bogdan Tiron, [10:53]).
- **Assuming id format implies scope.** Opaque ids are harvestable from other responses; the talk's
  chain starts from an id in a photo payload.
- **Testing on real users.** Two accounts, own data, synthetic names.
- **Claiming mass exposure from one swap.** Enumerate, count, then say how far you got.

## Caption ledger

Timestamps and wording are from `mPo-an8BUXc.timed.txt` (YouTube auto-captions; line breaks joined).
This table is the check for every citation above.

| Time | Caption | Used for |
|---|---|---|
| [03:40] | "to a specific property within the whole" / "allowed object." | BOLA vs BOPLA |
| [04:10] | "anything. However, if we use a proxy" / "tool such as Burp, we intercept this" / "request," | UI blur is client-side |
| [04:55] | "in the browser, we will get this photo" / "of user Sam" | response already held the photo URL |
| [05:26] | "stream user ID, which is unique to every" / "user." | id harvested from a read |
| [06:28] | "only leave the parameter members in," | chat endpoint keyed on that id |
| [08:04] | "backend doesn't even check the sender" / "grid or the receiver grid, in this case" | sender/receiver not verified |
| [10:53] | "to this photo ID, which actually leaks" / "us the URL to the third-party domain" | version-prefixed endpoint leaks CDN URL |
| [12:26] | "saw the photo, it will say attachment" / "has expired." | expiry enforced per viewer |
| [16:03] | "{slash} message ID. The methods will be" / "delete and put." | state-changing verbs on foreign ids |
| [16:59] | "got back the original message got any" / "plans for tomorrow just by deleting it" | second DELETE restored it |
| [17:56] | "uh the victim cannot know who edited" / "that message" | attribution gap as impact |
| [18:45] | "that of a random user 29C." | profile-update id swap |
| [19:31] | "uh user our test account 91F." | two-account setup |
| [20:00] | "in as 29C and we send a like from 6D3 to" / "91F and it will say status sent." | check compared the wrong pair |
| [22:01] | "account. However, if we swap the profile" / "ID with that of a random user, let's say" | count differential (3 vs 45) |
| [22:41] | "IDORs, it is very difficult to" / "validate which profile ID is valid," | CI/CD cannot validate the class |
| [24:55] | "someone's intuition to realize that" / "you should not have access" | semantic IDOR is not automatable |

## Garbled in the captions, do not quote these as fact

- "graphical" / "graphical API" = GraphQL, every occurrence. "Feeld D" = Feeld; "Filady" = Feeld.
- The app's pre-2016 name is rendered "Trender" and the naming conflict "Tinder Trender"; the real
  spelling is not recoverable from the captions.
- The operation name behind the "who liked you" read is rendered "square e", unusable.
- "sender grid" / "receiver grid" is likely a mis-hearing of an id parameter; the actual parameter name
  is unknown.
- Object ids are spoken aloud and mangled: "91F", "29C", "6D3", "8 ID", "7 2", "0bd", "if49", "FF4",
  "E49". Treat every id as illustrative.
- The time-limited photo TTL is given as "visibility milliseconds 15,000" and also as "after 10
  seconds"; the two do not agree, so neither number is reliable.
- "is not a majestic meaning ... premium user" is unreadable (probably a tier name).
- Endpoint shapes are dictated, not shown: `{slash} channels`, `{slash} messages {slash} message ID`,
  `{slash} channel {slash} messaging {slash} channel ID {slash} message`, "V1 in front of" the photo
  URL. Use them as structure, not as literal paths.

## Related

- `bug-bounty-program-triage`: confirm the GraphQL host is in scope, and what the programme permits.
- `bug-report-drafting`: evidence tiers and the report shape for what you find here.
- `detection-lane-ops`: the gate for anything that sends bulk traffic.
