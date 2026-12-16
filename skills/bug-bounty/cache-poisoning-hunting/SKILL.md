---
name: cache-poisoning-hunting
description: "Use when hunting cache poisoning or key injection."
version: 1.0.0
author: bug-bounty-hunter
license: MIT
source: [fWajRG0n8ak, IFMOtEqqF1A]
metadata:
  hermes:
    tags: [cache, cache-poisoning, cdn, nginx, header, account-takeover, bug-bounty]
    related_skills: [graphql-access-control-hunting, shadow-webhook-hunting]
---

# Cache poisoning and cache key injection

Classic cache poisoning infects the unkeyed parts of a response. This skill covers the variant that
pays better: attacking the keyed fragments themselves, so that two different requests collapse into
one cache key and either serve each other's content or overwrite it (DEF CON 34, Alex Brumen, [07:59]).

Two talks are cited here because they answer different questions. Alex Brumen's is how to find and
exploit key construction. Glendon Chong's, from the TikTok vulnerability management team, is what a
programme will call low impact and why, which is the part that decides whether you get paid.

Any target named in either talk is not a target. This skill is the method only.

## When to Use

- A CDN or reverse proxy sits in front of an app: Cloudflare, Akamai, Fastly, CloudFront, nginx proxy
  cache, Varnish, Squid.
- Responses carry cache status headers you can read (`X-Cache`, `CF-Cache-Status`, `Age`, `X-Cache-Hits`).
- A cache key is built from a header or cookie a user can set, which the talk says is common in public
  repositories precisely to separate languages and authorization (DEF CON 34, Alex Brumen, [03:00]).

## How a key is built

The proxy concatenates the components named in its config into one string. A common nginx pattern is
scheme, host, path, query and a cookie or header, joined with no separator between them. If the join
has no delimiter, the boundary moves and `path=/ad` plus `Accept: min` produces the same key as
`path=/admin` (DEF CON 34, Alex Brumen, [18:15]).

That single property gives you four plays.

## Procedure

1. **Reconstruct the key.** Send the same request twice with one candidate component changed. If the
   response is a cache hit both times, that component is not keyed. If the hit count resets, it is
   keyed. Record which headers and cookies move the hit count.
2. **Find a keyed header you control.** `Accept-Language`, `Accept`, `X-Forwarded-*` and cookies are
   the usual suspects. Any value that is keyed and reflected is a candidate for injection.
3. **Collision for deception without a victim.** Request the protected path split across two
   components, so your request never literally contains `/admin` and the access rule on the path does
   not fire, while the assembled key is identical to the cache key of the admin page. The talk's demo
   does exactly this and reaches the admin page with no victim interaction
   (DEF CON 34, Alex Brumen, [08:45]).
4. **Poison for denial of service, reversed order.** Be the first request. Send the real path in one
   fragment and the rest in the header so the key matches the page everyone wants, but the response
   is a 404 or debug page. Everyone who asks for that page now receives your poisoned entry
   (DEF CON 34, Alex Brumen, [10:43]). One request, not a flood.
5. **Bypass the edge to reach the origin cache.** With Cloudflare in front of Akamai, add a random
   `Authorization` header: Cloudflare treats the request as uncacheable and passes it through, while
   the origin cache still stores it. Read `CF-Cache-Status: BYPASS` plus an origin cache miss as your
   proof that you reached the origin (DEF CON 34, Alex Brumen, [12:37]).
6. **Stored XSS when the host is in the key prefix.** If the key starts with scheme plus host, and the
   origin reflects the Host header into the HTML, you can poison a page with script attributes for
   every visitor. This needs host header injection and the reflection to cooperate
   (DEF CON 34, Alex Brumen, [15:36]).
7. **Escalate to account takeover.** The paying version from the TikTok case: poison a redirect whose
   `Location` header carries an OAuth authorization code. The victim hits the poisoned 302, the code
   is cached in the header, and the attacker reads it and exchanges it for a token
   (DEF CON 34, Glendon Chong, [11:47]). Look for any cached response whose headers carry a secret:
   reset links, invite tokens, session fragments.
8. **Check the TTL before you invest.** A cache that stores for under 10 seconds is expensive to hold
   and programmes know it (DEF CON 34, Glendon Chong, [06:56]).

## Evidence and impact

Show, in order: the key you reconstructed, the request that collides, the response proving you got
content you should not have, and the cache status headers on the second fetch that prove the entry
persisted. For the ATO variant, show two identities: the victim receiving the poisoned redirect and
you reading the code.

## What triage will say, so answer it up front

TikTok received multiple reports of both cache deception and cache poisoning and rated them low
impact for three reasons the talk lists openly (DEF CON 34, Glendon Chong, [06:44]):

1. the leaked data was not sensitive
2. the cache TTL was typically under 10 seconds
3. sustaining the attack required repeatedly re-poisoning the entry

Any report that does not beat all three will be closed as informational. So lead with a sensitive
datum, a long-lived entry, and a single poison that survives.

## Automatable vs not

Automatable:
- key reconstruction by comparing cache-hit counts across candidate headers and cookies
- detecting delimiter-less concatenation by searching for collisions between path and header values
- flagging cached responses whose headers contain tokens, codes or reset links
- checking `Authorization` bypass behaviour against a known edge

Not automatable:
- deciding which cached response carries something a programme calls sensitive
- judging TTL versus exploit practicality in a live app
- choosing the escalation target, which is product knowledge

## Pitfalls

- Cache poisoning without a sensitive payload is the most common closed-as-informational report in
  this class. Read the three triage reasons before writing.
- Do not DoS a production page to demonstrate the concept. One poisoned key, one proof, stop.
- Host header reflection only matters when the host is inside the key prefix. Verify the order.
- A debug header added by the lab is not evidence by itself. Reproduce the effect on the real surface.
- Test only inside the programme's own assets. Poisoning a shared CDN edge is never in scope.

## Caption ledger

| Timestamp | Exact caption line |
|---|---|
| [07:59] | So in this case, we're splitting the cache beef, |
| [08:45] | requesting admin directly, but splitting the key, |
| [10:43] | And you can basically fast the whole endpoint. |
| [12:37] | which is adding the HTTP authorization. |
| [15:36] | You need a host had rejection, which is by default by engine X. |
| [18:15] | will concat to the same cache key. |
| [06:56] | The next limited impact due to the short TTL of our cache which is typically under 10 seconds. |
| [11:47] | header, access it, exchange the OAuth code for a token, and boom, successful account takeover. |

## Garbled or unusable

Both transcripts are auto-captions, and the first talk suffers badly:

- "engineix" and "engine X" are nginx. "Analytics" is Akamai. "Cloudfer" and "Cloudvernacama" are
  Cloudflare. "sheem" is scheme.
- "cache beef" is cache key, "night of service" is denial of service, "host had rejection" is host
  header injection, "fast the whole endpoint" is enumerate the endpoint.
- "the H" is used throughout as a fragment name and is not recoverable.
- The TikTok speaker's name is rendered inconsistently ("Mr. Harvey", "Mr. Harvard"); the talk credit
  is Glendon Chong, which is what the citations use.
- The first talk's severity claims are not quoted here because the numbers are unusable.

## Related

- `graphql-access-control-hunting`: the same habit of proving an effect rather than a status code.
- `shadow-webhook-hunting`: trust that outlives the thing that created it, same failure shape.
