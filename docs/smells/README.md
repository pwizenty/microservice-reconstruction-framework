# Reconstruction plans, one per security smell

Ten plans, one for each smell of

> Francisco Ponce, Jacopo Soldani, Hernán Astudillo, Antonio Brogi:
> **Smells and refactorings for microservices security: A multivocal
> literature review.** *The Journal of Systems & Software* 192 (2022) 111393.

Each plan answers one question: **what would MRF have to read, and what would a
LEMMA model have to declare, for a detection to decide this smell?**
`../security-smells.md` stays the reference for what the paper says;
`../backlog.md` stays the ordered list of work. These are the designs in
between.

| § | Smell | Plan | Reconstructable today | Cost |
|---|---|---|---|---|
| 3.7 | Non-secured service-to-service communications | [3-7](3-7-non-secured-communications.md) | **yes, in production** | the remainder is A2–A8 |
| 3.6 | Hardcoded secrets | [3-6](3-6-hardcoded-secrets.md) | **the reader already holds every value** | small |
| 3.1 | Insufficient access control | [3-1](3-1-insufficient-access-control.md) | partly — one aspect exists | medium |
| 3.2 | Publicly accessible microservices | [3-2](3-2-publicly-accessible-microservices.md) | partly — ports and nodes exist | medium |
| 3.10 | Centralized authorization | [3-10](3-10-centralized-authorization.md) | partly, on 3.1's facts | medium |
| 3.8 | Unauthenticated traffic | [3-8](3-8-unauthenticated-traffic.md) | half — `clientAuth` exists | medium |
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

1. **3.6** first. The configuration reader in
   `mrf/plugins/service/communication/configuration.py` already holds every
   property of every service, by name and by profile. The smell needs a
   classifier over names it already has, and the sample has a dozen real
   positives. Smallest step with a real result.
2. **3.1** next, because its fact is also the input to **3.10**, and one aspect
   for it already exists (`PreAuthorize` for operations). Two smells for a little
   over one smell's work.
3. **3.2** after that: ports, operation nodes and the API gateway are
   reconstructed, and what is missing — which node is reachable from outside —
   is A5's resolved-deployment territory, which several later plans also need.
4. **3.8** once 3.1 lands, since its two halves are `clientAuth` (done) and a
   token or OIDC check at the edge (3.1's reader).
5. **3.9**, **3.5**, **3.4**, **3.3** last. Each needs a reader MRF does not
   have at all, and the last two cannot be tested against anything available
   here.

