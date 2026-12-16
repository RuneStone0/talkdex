---
name: signature-malleability
description: "Use when testing ECDSA signature malleability."
version: 1.0.0
author: bug-bounty-hunter
license: MIT
source: [A-zCzJZqGj0]
metadata:
  hermes:
    tags: [crypto, ecdsa, signature, replay, blockchain, bug-bounty]
    related_skills: [graphql-access-control-hunting, shadow-webhook-hunting]
---

# Signature malleability and replay

An ECDSA signature is not unique for a message. For every valid (r, s) there is a second valid
signature for the same message, and any verifier that treats a signature as an identity, a nonce, or
a one-time token will accept both. The talk walks the anatomy, then the historical exploit: flip the
recovery or recovery-id byte and replay.

Any target named in the talk is not a target. This skill is the method only.

## When to Use

- A product verifies ECDSA signatures you can see: blockchain transactions, wallet or exchange APIs,
  signed download or licence tokens, signed webhook payloads that carry an r/s pair.
- A verifier treats a signature as a unique key: it stores signatures, rejects "already used" ones by
  string comparison, or uses the signature itself as an idempotency key.
- You are reviewing crypto code an LLM wrote. The talk closes on exactly that question
  (DEF CON 34, S Simsek, [15:05]).

## The anatomy, because the test follows from it

A signature carries three parts, R, S and V (DEF CON 34, S Simsek, [06:33]):

- R is the x coordinate of a random curve point
- S is derived from the secret nonce and the message hash
- V is a small recovery constant, 27 or 28 on Bitcoin and Ethereum, chosen by the parity of the value

V is the part that is trivially rewritable, and it is why the same message has a second envelope.

## Procedure

1. **Get one valid signature with its message.** Not a hash, the exact bytes that were signed,
   including any domain separator or chain id. Without the message the mutation is unverifiable.
2. **Mutate V, nothing else.** 27 becomes 28 and the reverse (DEF CON 34, S Simsek, [10:10]). Leave R
   and S untouched.
3. **Ask the verifier, not the UI.** Submit the mutated signature to the endpoint or contract that
   validates it, and record the status and body. Three outcomes matter:
   - accepts it as valid: malleability is live, keep going
   - rejects it with a distinct error: it validates and then compares, note the error text
   - treats it as a different transaction or a different account: that is the replay
4. **Prove a second effect, not a second 200.** Malleability alone is not a bug in most programmes.
   The finding is that the mutated envelope is accepted as a *new* event: a second withdrawal, a
   second credit, a fresh session, a second licence activation. The talk's version is the same
   transfer accepted twice (DEF CON 34, S Simsek, [11:57]).
5. **Stop at one unit of effect.** One duplicated action, then document. Never loop it.
6. **If you cannot show the second effect, write the nonce story instead.** The root cause is a
   verifier that does not bind the signature to a server-side nonce or idempotency key, so the
   recommendation is the same either way: store a server-side nonce, and compare parsed (r, s), never
   the encoded string.

## Evidence and impact

What makes this reportable is an effect the programme cares about, and on most web programmes that is
financial or account state, not cryptography. For blockchain targets the talk's own context applies:
signatures and their R, S, V values sit in public explorers and indexers, which is what makes the
replay practical (DEF CON 34, S Simsek, [11:38]).

Keep the evidence to: the original signed message, the mutated one differing in one byte, the
verifier's response to each, and the single duplicated effect. No chain dumps.

## Automatable vs not

Automatable:
- flipping V on a captured signature and diffing the verifier's response
- scanning a codebase for signature comparisons done on encoded strings instead of parsed r, s
- after the talk: the same linter run over LLM-generated verifier code, which is the paper's point

Not automatable:
- deciding whether a second acceptance is a new effect or an idempotent replay
- judging whether the programme's scope covers the asset at all. Most exclude blockchain and DoS.

## Pitfalls

- This is a low-yield skill on a typical web bounty. Signature surfaces are rare in scope, and the
  programmes that have them usually exclude the chains involved. Check scope before spending time.
- The talk's loss figures are ASR-garbled, so they are not quoted here and must not be repeated as
  fact without checking a primary source.
- V is not the only malleability route. Any normalisation applied before hashing (whitespace, key
  order, number formatting) reopens the same class, and that part is not in this talk.
- A 200 on the mutated signature is not impact on its own. That is the whole difference between an
  informational and a paid finding.

## Caption ledger

| Timestamp | Exact caption line |
|---|---|
| [06:33] | This one is representing an anatomy of the signatures. |
| [09:09] | And they found that if you are able to change the constant of V |
| [10:10] | which is the V value, it's already changed to 27 to 28. |
| [11:38] | But as I said, all of these values are publicly available. |
| [11:57] | And then they are applying to the replay attack to these |
| [14:21] | It's flagged as a vulnerable. |
| [15:05] | In the LLM models, we gave us our two prompts to generating to the |

## Garbled or unusable

This transcript is local ASR, not captions, so it is worse than usual:

- "the cultic and the lattice systems" is the classic and the lattice systems.
- "applicative curve" is elliptic curve throughout.
- "the L2 in of that signature" is a second signature.
- "ex coordinates", "transposable", "row sunnatures" are all curve and signature terms rendered wrong.
- The loss figures for the two incidents are not recoverable from this audio and are deliberately
  omitted.
- The talk names a public repository of a live scanner, but the repository name is only shown as a QR
  code, so it is not cited here.

## Related

- `graphql-access-control-hunting`: same discipline of proving a second effect rather than a status.
- `shadow-webhook-hunting`: signed deliveries are the other place an r/s pair decides trust.
