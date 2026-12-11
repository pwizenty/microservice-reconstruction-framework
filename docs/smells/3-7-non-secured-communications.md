# Plan: §3.7 Non-secured service-to-service communications

**The only one of the ten that is in production**, end to end: facts in MRF,
aspects in LEMMA, a detection rule, a report, a refactoring and a verification.
This file records what exists so the other nine can be compared against
something real, and plans the remainder.

The design documents are `../s2s-communication-plugin-plan.md` (the fact and the
aspect), `../async-communication-plan.md` (the messaging half) and
`../node-plugin-plan.md` (the Node half). This is the status and the rest.

## 1. The smell

Ponce et al. §3.7, quoted because one clause decides whether the facts are
evidence:

> This smell occurs whenever two microservices in an application interact
> without enacting a secure communication channel, **even if they are within the
> same network**.

**32 of the 58 studies** — the broadest coverage of all ten. The paper's own
explanation: "the more a security smell is related to service interactions, the
higher is its coverage".

Refactoring: **Use Mutual TLS**, preferred over plain TLS because

> each microservice can legitimately identify the microservice it is talking to

So TLS mitigates the confidentiality and integrity half, and **only
`clientAuth = need` evidences the authentication half.**

## 2. What is reconstructed, and where it is judged

| Fact | Carries | Module |
|---|---|---|
| `ServiceCall`, `ServiceCallEndpoint` | what a service calls | `service/communication/detectors/` |
| `ServiceCommunicationTransport` | the scheme a caller uses | the same |
| `ServerEndpoint` | per connector: `port`, `protocol`, `tlsEnabled`, `clientAuth`, `valueSource` | `service/communication/server.py` |
| `MessageChannel` | a queue leg: role, queue, broker, scheme | `service/communication/broker.py` |
| `GrpcServer` | `host`, `port`, `transportSecurity`, `clientAuth` | `service/node/javascript.py` |
| `MessageQueue` | `broker`, `queue`, `scheme`, `credentialsConfigured`, `transportSecurity` | the same |

All six are declared in the four technology models and judged by
`NonSecuredCommunicationDetector`, with `ChannelVerdict` shared between the
detector and the editor's validator so the two cannot drift.

## 3. What it reports, measured

On Lakeside Mutual at `622632f`:

```text
3 synchronous calls   CustomerManagement, CustomerSelfService, PolicyManagement → CustomerCore
6 queue channels      CustomerSelfService ↔ PolicyManagement (5), PolicyManagement → RiskManagement
1 gRPC endpoint       RiskManagement serves 0.0.0.0:50051 bound with createInsecure
1 leg to the broker   RiskManagement consumes newpolicies over STOMP
                      ─────
                      11 findings over 4 root causes
2 deployment nodes    SpringBootAdmin and Proxy deploy no reconstructed microservice
```

Four causes: the connectors of `CustomerCore` (3), the broker over TCP (6), the
connectors of `RiskManagement` (1), the broker over STOMP (1).

**Eleven findings come from ten channels, not eleven** — one interaction group
has two connectors. The units are kept apart deliberately: findings ≠ channels ≠
interaction groups ≠ monitoring paths.

## 4. What the history of this smell taught the other nine

Each of these cost real time and is why the corresponding rule appears in
`README.md`:

| | |
|---|---|
| **An undeclared aspect is dropped silently.** | `GrpcServer` and `MessageQueue` were reconstructed and never reached a model, so the count was 9 and nothing said two channels had not been looked at. Rule 2 |
| **"Looked at and clean" is not "never looked at".** | The report now counts services with no communication fact, separately from undecided channels. Rule 3 |
| **A client with no service model at all is invisible.** | The monitoring server and the NGINX demonstration are real clients of a judged connector and have no model to miss a fact in. `DeploymentCoverage` answers the coverage question from the deployment instead, as *potential unmodelled clients*, never as findings |
| **One end of a queue is not both.** | A broker offers one connector per transport, and the two ends of one queue may use different ones — TCP for the Java producers, STOMP for the Node consumer. Two legs, two causes, two patches |
| **A falling finding count is a weak condition.** | It holds while the addressed cause still has findings, and it holds when the reconstruction stopped seeing a channel. The verification now asks whether *that cause* is gone |
| **A repair can break something no finding reports.** | Resolving the Customer Core's connector breaks the monitoring scrape, in neither direction visible as a finding. `monitoring-regression.md` records it end to end |

## 5. What remains, from backlog A

| # | Fact | Needs | Size |
|---|---|---|---|
| A2 | `clientCertificateConfigured`, `verificationWeakened` | name-based detection of `TrustAllStrategy`, `NoopHostnameVerifier`, `InsecureTrustManagerFactory`; SSL bundle and `SSLContext` analysis | medium |
| A3 | Spring relaxed binding (`CUSTOMERCORE_BASEURL` → `customercore.baseURL`) | an explicit name mapping | small |
| A4 | Mesh `meshType`, `sidecarInjected`, `peerAuthenticationMode`, `destinationRuleTlsMode` | reading `kubernetes/manifests/**`, which MRF does not do at all | large |
| A5 | Resolved URL and target identity | the operation phase's results in the service phase — a fourth phase or a second method | large |
| A6 | One link per profile, with the active one marked | profile files plus `SPRING_PROFILES_ACTIVE` | medium |
| A7 | Several pieces of evidence per fact | a nested structure, which `Data.values` cannot hold. **Needs an ADR** | large |
| A8b | Kafka `security.protocol`, and a gRPC **client** call | further detectors. The only gRPC caller here is a command line tool, which B2 reconstructs nothing for | medium |

**A2 is the cheapest and the most useful**: a channel with TLS and
`TrustAllStrategy` on the caller is not protected, and today the detection would
judge it clean. That is a false negative in the rule's own territory, which is
worse than any missing fact in the other nine plans.

## 6. What it cannot see, stated

- **A service mesh.** The paper's smell is absent where a mesh secures the
  channel; A4, and neither sample has one.
- **The resolved target.** Which concrete service a call reaches, through the
  deployment's environment; A5.
- **Weakened verification on the Java side.** A2. A Node service's is read.
- **A queue leg's client authentication.** `MessageChannel` and `MessageQueue`
  carry `scheme` and `transportSecurity` and **no client-auth fact in any
  state**. `needClientAuth=true` on the broker is runtime evidence only, and the
  mutual half of a queue channel is therefore not decidable from the models.
- **Several pieces of evidence per fact.** A7.

## 7. What the corpus can and cannot test

**Neither sample system configures TLS at all** — eleven services across
Lakeside Mutual and park-and-charge, every one a plaintext main connector and no
management port. So the rule's *negative* case, a system that does not smell, is
reachable only through a fixture, and the fixtures under
`de.fhdo.lemma.servicedsl.smells/test/` carry TLS, a TLS broker and a callee with
both kinds of connector for that reason.

The secured states were produced by the five recorded proposals and measured, not
assumed: mutual TLS reached on all three protocols, verified in both negative
directions — a client certificate from an authority no service trusts is refused
over REST, STOMP and gRPC alike, and so is a server addressed under a name its
certificate does not carry.

## 8. The resolution, as built

The step the other nine plans copy. Designed in
`../../../lemma/docs/smell-resolution-plan.md`, decided in ADR-0010, used from
Eclipse or a shell as `../../../lemma/docs/smell-resolution-guide.md` describes.
What each of the other nine states in its own "The resolution" section, this
one has in production:

| | §3.7 |
|---|---|
| Unit | one root cause: a server and its callers, or a broker and its clients. `endpoint:<service>`, `broker:<transport>` |
| Skill | `resolve-non-secured-communication` in `de.fhdo.lemma.servicedsl.smells/refactoring-plugin/`, five recipes under `references/` |
| Invariants | system prompt: never edit a model, never a mesh, remove the plaintext connector rather than supplement it, mutual rather than TLS, the suite passes on a clean checkout with no key material |
| Done | `ServerEndpoint` with `tlsEnabled = true` and `clientAuth = need`, every `ServiceCall` on `https`; a broker with no plaintext connector left, clients on `ssl://`; a gRPC endpoint with `transportSecurity = "tls"` and client auth required |
| Gates | `tools/verify-refactoring.sh`: the cause's findings gone, build in the worktree, build on a clean checkout, the system starts |
| Probes | both negative directions: a certificate from an untrusted authority refused over REST, STOMP and gRPC; a server under the wrong name refused |
| Record | one folder per proposal under MRF `refactorings/`: request, constraints, a verbatim copy of the skill, model and CLI version, both SHAs, the patch, the verdict |
| Measured | rc1 and rc2 on 2026-10-13, rc2b, rc5 and the Node causes since; all re-verified against the final detector on 2026-10-21; `GATES PASSED` |

Three things the other plans inherit from this one without restating them:

- **A falling count is not done.** Gate 1 asks whether *that cause* has no
  finding left, and the §3.8 plan shows why a count can fall for the wrong
  reason.
- **"Builds in the worktree" and "builds on a clean checkout" are separate
  gates**, because rc2 passed the first and failed the second on a key store
  the repository does not carry.
- **The probe is the refactoring.** Every plan's gate 4 names a request that
  must now be refused, or now be accepted, from outside the patched tree.

## 9. Not in this plan

- **§3.8**, which the same refactoring serves and which has its own file.
- **Broker-side enforcement.** Whether ActiveMQ requires the credential a
  producer configures is in the broker's configuration, which MRF does not read.
- **Anything about the quickfix.** ADR-0010, and the proposal proposes; it never
  applies.

## 10. Open questions

- **Does A2 change any existing verdict on the sample?** Neither sample uses
  `TrustAllStrategy`, so probably not — which means A2's value is in rules
  applied to other systems, and it should be built with a fixture rather than
  justified by this corpus.
- **Should the queue legs' missing client-auth fact be reported as undecided
  rather than judged on transport alone?** Today a TLS broker leg is `notMutual`,
  which is correct but reads as if the models had said something about client
  authentication. **Recommendation:** keep `notMutual` and add a sentence to the
  report naming the legs where the mutual half was not decidable at all.
