# Reconstruction plans, one per security smell

Ten plans, one for each smell of

> Francisco Ponce, Jacopo Soldani, Hernán Astudillo, Antonio Brogi:
> **Smells and refactorings for microservices security: A multivocal
> literature review.** *The Journal of Systems & Software* 192 (2022) 111393.

Each plan answers two questions: **what would MRF have to read, and what would a
LEMMA model have to declare, for a detection to decide this smell?** And,
since 2026-12-11: **what does resolving it look like, the way §3.7 is
resolved?**
`../security-smells.md` stays the reference for what the paper says;
`../backlog.md` stays the ordered list of work. These are the designs in
between.

| § | Smell | Plan | Reconstructable today | Cost |
|---|---|---|---|---|
| 3.7 | Non-secured service-to-service communications | [3-7](3-7-non-secured-communications.md) | **yes, in production** | the remainder is A2–A8 |
| 3.6 | Hardcoded secrets | [3-6](3-6-hardcoded-secrets.md) | **done, 2026-12-16** - detection, quickfix and verified repair on `dev` (MRF #22, LEMMA #28); 12 → 0 on Lakeside Mutual | — |
| 3.1 | Insufficient access control | [3-1](3-1-insufficient-access-control.md) | **done, 2026-12-16** - detection, quickfix and verified repair on `dev` (MRF #24, LEMMA #30); 18 → 0 on Lakeside Mutual | — |
| 3.2 | Publicly accessible microservices | [3-2](3-2-publicly-accessible-microservices.md) | **done, 2026-12-21** - detection, quickfix and verified repair on `dev` (MRF #26, LEMMA #31); 6 → 0 on Lakeside Mutual over two generated proposals | — |
| 3.10 | Centralized authorization | [3-10](3-10-centralized-authorization.md) | **built, 2026-12-21 - OPEN, to return to** (`../centralized-authorization.md`): `EdgeAuthorization` on the gateway, `enforcement` on §3.8's fact; a system-level rule over edge against services, warning, quickfix, skill and gates. No edge of Lakeside Mutual enforces, so no proposal is measured. **Not finished**: done only when the positive path has run end to end on the runnable fixture system (backlog A'') | medium |
| 3.8 | Unauthenticated traffic | [3-8](3-8-unauthenticated-traffic.md) | **done, 2026-12-21** (`../unauthenticated-traffic.md`, `../../validation/2026-12-21-unauthenticated-traffic/`): facts, aspects, detector, editor warning, quickfix, skill, two checks and a two-direction probe; 3 → 2 on Lakeside Mutual over two generated proposals | — |
| 3.9 | Multiple user authentication | [3-9](3-9-multiple-user-authentication.md) | no | medium |
| 3.5 | Non-encrypted data exposure | [3-5](3-5-non-encrypted-data-exposure.md) | no | large |
| 3.4 | Own crypto code | [3-4](3-4-own-crypto-code.md) | no | large |
| 3.3 | Unnecessary privileges to microservices | [3-3](3-3-unnecessary-privileges.md) | **no, and the corpus has nothing to read** | large |

Ordered by what they cost rather than by section number, so the list can be
worked through from the top.

## The five rules every one of these plans obeys

They are not restated in each file.

**1. MRF collects facts; LEMMA decides the smell.** ADR-0009. A reconstructed
field named `insecure`, a severity, or a boolean called `isSmelly` moves the
decision into the wrong step. Every fact below is something a reader can point
at in a source file.

**2. A fact must be declared as an aspect or it does not exist.** A technology
model is a closed vocabulary, and the generator drops a reference it cannot
resolve — silently and by design. This was measured the hard way: `GrpcServer`
and `MessageQueue` were reconstructed for months and dropped from every
generated model, so Lakeside Mutual's Risk Management server stood in the models
with no communication fact at all and the detection reported nine findings while
saying nothing about two channels it had never looked at. **Every plan here
therefore has a LEMMA section, and no plan is finished without it.**

**3. Three outcomes, never two.** A detection distinguishes
*finding* / *judged clean* / *not decidable from the models*, and a report
additionally counts *never looked at*. A rule that collapses "I looked and found
nothing" into "nothing is wrong" turns a blind spot into a clean bill of health.
Each plan says which inputs put a subject in which bucket.

**4. Absence is not evidence.** No TLS section does not mean plaintext; no
`@PreAuthorize` does not mean unprotected; no `securityContext` does not mean
excessive privilege. Where the sources say nothing, the fact is `unresolved` and
the subject is undecided.

**5. One piece of evidence per fact, until A7.** `Data.values` is flat, so a
fact carries one `valueSource`. Several plans below need more than one, and each
says so; A7 in the backlog is the ADR that would lift the restriction, and it is
the single change that would unblock the most of this list.

## The resolution step, in every plan

Each plan ends its design with a section *The resolution*, shaped on what §3.7
has in production (ADR-0010, `../../../lemma/docs/smell-resolution-plan.md`).
The same workflow for every smell, so a reader can compare them line by line:

| | Fixed across the ten |
|---|---|
| Who acts | an AI, in a throwaway `git worktree` of the system at `HEAD`; the patch is `git diff`. The user's tree and the models are never written |
| Unit | one root cause, with the cause id the detection rule groups by |
| Instruction | invariants in the system prompt, the procedure in a skill `resolve-<smell>` beside `resolve-non-secured-communication`, the finding on stdin |
| Done | stated in **MRF's recognition rules** - the facts the next reconstruction must show - never in the AI's own judgement |
| Gates | the cause's findings **gone** (not fewer), build in the worktree, build on a **clean checkout**, the system starts - plus one probe per smell that must now answer the other way |
| Record | one folder per proposal under MRF `refactorings/`, with a verbatim copy of the skill |

What differs per smell is the table each section fills: the cause, the
recipes, the invariants a patch most plausibly breaks, the done-condition, the
probe, and what the corpus can verify. Four can be verified on Lakeside
Mutual without a fixture - 3.6, 3.8, 3.9 and 3.1 - and 3.2 once deployment
aspects exist; 3.10, 3.5, 3.4 and 3.3 are fixture-only on the resolution side
as they are on the detection side, and their sections say so.

## What the corpus can and cannot test

Measured on Lakeside Mutual at `622632f`, because a plan that cannot be tested
against an available system should say so before it is started.

| | |
|---|---|
| **Rich positive cases** | **3.6** — `spring.datasource.password = sa` in three services, `spring.activemq.password=secret` in two, and literal API keys in `apikey.validkeys` / `apikey.value`. This is the one smell whose *positive* case needs no fixture |
| | **3.2** — eleven published port mappings in `docker-compose.yml`, every service reachable from the host |
| | **3.1 / 3.10** — `@PreAuthorize` in 3 files, `@EnableWebSecurity` in 4, `permitAll` and `authenticated` in 2 each |
| | **3.9** — exactly two services touch user authentication: `customer-core` and `customer-self-service-backend` |
| **Nothing to read at all** | **3.3** — the ten Kubernetes manifests declare no `securityContext`, `serviceAccount`, `runAsUser`, `privileged`, `capabilities`, `resources`, `ingress` or `NetworkPolicy`. Not "the facts are absent so the system is clean": there is nothing in the corpus from which the smell could be decided either way |
| | **3.4** — no hand-rolled cryptography; `BCrypt` appears in 4 files and is an established library, which is the *absence* of the smell |
| | **3.5** — 21 JPA entities, no encryption-at-rest configuration anywhere, and nothing that marks a field sensitive |
| **Fixture-only** | **3.7, 3.8** — neither sample system configures TLS at all, so the secure case is reachable only through a fixture. Eleven services, every one a plaintext main connector |

**park-and-charge adds nothing here.** It is Spring, plaintext throughout, and
has no Kubernetes manifests, no message broker and no gRPC.

## Suggested order, and why

1. ~~**3.6** first.~~ **Done, 2026-12-16.** Facts, aspect, detector, editor
   warning, quickfix and skill are on `dev`, and the sample ran every gate:
   three generated proposals, 12 → 0, each REPAIR COMPLETE. The second smell
   resolved end to end.
2. ~~**3.1** next.~~ **Done, 2026-12-16** (MRF #24, LEMMA #30). The filter-chain
   reader, two aspects, detector and editor warning through one `AccessVerdict`,
   the quickfix that asks which operations stay open, the skill and two gates.
   On the sample: 18 open operations on 2 services, two generated proposals,
   18 → 6 → 0, both REPAIR COMPLETE (`../../validation/2026-12-16-access-control/`).
   Its facts are the input to **3.10**, which is now unblocked.
3. **3.2** after that: ports, operation nodes and the API gateway are
   reconstructed, and what is missing — which node is reachable from outside —
   is A5's resolved-deployment territory, which several later plans also need.
4. **3.8** now that 3.1 has landed, since its two halves are `clientAuth` (done)
   and a token or OIDC check at the edge (3.1's reader).
5. **3.9**, **3.5**, **3.4**, **3.3** last. Each needs a reader MRF does not
   have at all, and the last two cannot be tested against anything available
   here.

