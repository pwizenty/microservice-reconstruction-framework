# Backlog

Work identified but not done, across both repositories of the toolchain:
**MRF** (source code → MongoDB) and **LEMMA**
(`../lemma`, MongoDB → LEMMA models, diagrams).

Each item says what it needs and what it costs, so the list can be ordered by
something other than the order it was written in. Items marked **decision**
need an answer before they can be started; items marked **blocked** cannot be
tested against any system available here.

Last reviewed 2026-12-16.

## Done, for context

So the list below reads as the remainder rather than as the whole picture.

| | |
|---|---|
| Domain, service and operation models | reconstructed end to end, MRF → MongoDB → LEMMA |
| REST technology information | endpoints, verbs, parameter aspects, service aspects |
| Service-to-service dependencies | `required operations` at endpoint level, with a fallback chain |
| Communication transport as a fact | `ServiceCommunicationTransport` on the microservice, ADR-0009 |
| gRPC and Node components | hand-written proto3 parser; Node facts without a JavaScript parser |
| Headless model generation | byte-identical to the wizard |
| Data model diagrams | LEMMA, `de.fhdo.lemma.data.datadsl.diagram`, verified in Eclipse |
| Operation model diagrams | LEMMA, `de.fhdo.lemma.operationdsl.diagram`, verified in Eclipse |
| Server-side communication facts | **A1** below: ports, protocol, TLS, client auth, end to end into a LEMMA aspect |
| Node-side communication facts | **B3** below: a gRPC endpoint and a broker leg, their transport read from the sources by name, declared as LEMMA aspects and judged. Two channels of Lakeside Mutual that the detection had never seen |
| Service model diagrams | LEMMA, `de.fhdo.lemma.servicedsl.diagram`, verified in Eclipse |
| Contribution against the predecessor, measured | `contribution-delta.md`: what MRF adds that the earlier workflow could not express, in numbers, with text ready for §I and §V |
| Mutual authentication, both negative directions | measured 2026-10-22 on `be2fe7f`, each case with its positive control in the same container run: a client certificate from a second authority no service trusts is refused over REST, STOMP and gRPC alike, and so is a server addressed under a name its certificate does not carry. Plus a business event from the **application's own** producer through the secured broker to the Node consumer, all eight compared fields matching, and the one interaction that had no functional evidence. Probes and tables in `saner2027-evidence` |
| Experiment protocol | `experiment-protocol.md`: all ten generation runs including the three not reported, the thirty verification entries and why they exist, the environment, the seven defects found in the measuring apparatus, and the consolidated evidence |
| Monitoring regression, found and repaired | `monitoring-regression.md`: resolving the Customer Core's connector breaks the monitoring scrape, which no finding reports in either direction. Caught by the declared-loss field, quantified by a runtime test, and repaired by rc5 - the first proposal whose input is a declared loss rather than a finding |
| Channel inventory, by hand | `channel-inventory-lakeside-mutual.md`: every communication path of Lakeside Mutual at `622632f`, enumerated from the sources without consulting the reconstruction. Fourteen in scope, ten carried by the models, and the four that are not are all the monitoring channels |
| **Hardcoded secrets, §3.6, end to end** | the second smell resolved the whole way, 2026-12-16 (MRF #22, LEMMA #28): `ConfiguredCredential` facts on the operation node - never the value - the aspect, the detector and the editor warning deciding through one `CredentialVerdict`, a quickfix that asks which store to move and where the values should rest, the skill `resolve-hardcoded-secrets` with seven recipes, and a fifth verification gate that greps the patch for the baseline's literals. Measured on Lakeside Mutual: 12 credentials on 5 nodes over 3 causes, and a generated run of all three causes, 12 → 7 → 2 → 0, every patch REPAIR COMPLETE. `hardcoded-secrets.md`, `hardcoded-secrets-protocol.md` |
| **Insufficient access control, §3.1, end to end** | the third smell resolved the whole way, 2026-12-16 (MRF #24, LEMMA #30): the Spring filter chain read by name into `SecurityFilterChain` and `AccessRule` facts, `declaredOpen` for a whitelisted pattern, `@Secured` and `@RolesAllowed` joining `@PreAuthorize` under one aspect; detector and editor warning deciding per operation through one `AccessVerdict` with Ant-style path matching, an unmatched operation undecided because Spring 5 and 6 disagree; a quickfix that asks which operations stay open, the skill `resolve-insufficient-access-control`, and two gates (`whitelist`, `readable`). Measured on Lakeside Mutual: 18 operations anyone may invoke on 2 services, 15 guarded, 4 open on purpose; two generated proposals, 18 → 6 → 0, both REPAIR COMPLETE. `access-control.md`, `validation/2026-12-16-access-control/` |
| **Unauthenticated traffic, §3.8, end to end** | the fifth smell resolved the whole way, 2026-12-21: `RequestAuthentication` per filter the chain registers or mechanism it enables - `none` for a chain that registers neither - and `CallCredential` per client interceptor, property names only; detector and editor warning deciding per service through one `AuthenticationVerdict` over the request check, the connectors' `clientAuth` and whether another service calls it; a quickfix without a dialog, the skill `resolve-unauthenticated-traffic` with four recipes, two checks and a probe that supplies a throwaway key and asks for refusal without it and an answer with it. Measured on Lakeside Mutual: 3 services accepting unauthenticated requests, two generated proposals for PolicyManagement, 3 → 2 each, the first passing a one-direction probe under an empty accepted set, the second passing both directions; §3.1 18 → 6 on the way, §3.6 unchanged at 12. `unauthenticated-traffic.md`, `validation/2026-12-21-unauthenticated-traffic/` |
| **Centralized authorization, §3.10, built - open** | the sixth smell detected, 2026-12-21, after a correction: the plan read §3.10 as the decision taken in one place, the paper defines it as authorization enforced only at the edge with the services trusting the gateway. `EdgeAuthorization` on each gateway or reverse proxy, read by name from its nginx or Spring Cloud Gateway configuration; `enforcement` and `authorityProperty` on §3.8's fact as information; the first rule whose subject is the system, `AuthorizationVerdict` over the edge nodes of the operation model against the services, one cause `authorization:system`, a warning on the edge node's aspect in the operation editor, a quickfix, the skill `resolve-centralized-authorization`, three gate checks and §3.8's probe past the edge. Lakeside Mutual: one edge, the demonstration proxy, enforcing nothing - not applicable, with the two open backends pointed at §3.8. `centralized-authorization.md`, `validation/2026-12-21-centralized-authorization/`. **Open, to return to**: a measured proposal on the runnable fixture system (A'') is still owed before §3.10 counts as done |
| Deployment coverage of the detection | `detect-smells.sh --deployment` compares the operation model against the service models and reports every node deploying no reconstructed microservice as a *potential unmodelled client*. On Lakeside Mutual: the monitoring server and the NGINX demonstration - the two real clients of the Customer Core's connector that the models do not carry |

## A. Security smell: the rest of the facts

The smell is **Non-Secured Service-to-Service Communications**, §3.7 of Ponce
et al. (2022) — see `security-smells.md` for the paper's ten smells, their
refactorings, and what each would need from the reconstruction. The fact list
below comes from Philip's task document rather than from the paper, which is why
some names do not appear there.

One fact is reconstructed today. `s2s-communication-plugin-plan.md` §6 lists the
others; this is them, ordered by what they cost rather than by the task
document's order.

| # | Fact | Needs | Size |
|---|---|---|---|
| ~~A1~~ | ~~Server `port`, `protocol`, `tlsEnabled`, `clientAuth`, `valueSource`~~ | **done.** One `ServerEndpoint` record per connector rather than an `additionalPlaintextPort` field, and a non-single-valued LEMMA aspect so a second connector is representable | — |
| A2 | `clientCertificateConfigured`, `verificationWeakened` | name-based detection of `TrustAllStrategy`, `NoopHostnameVerifier`, `InsecureTrustManagerFactory`; SSL bundle and `SSLContext` analysis | medium |
| A3 | Spring relaxed binding (`CUSTOMERCORE_BASEURL` → `customercore.baseURL`) | an explicit name mapping; only needed once the host matters | small |
| A4 | Mesh `meshType`, `sidecarInjected`, `peerAuthenticationMode`, `destinationRuleTlsMode` | reading `kubernetes/manifests/**`, which MRF does not do at all today | large |
| A5 | Resolved URL and target identity, via Compose `environment`/`env_file`, Kubernetes `env`, ConfigMaps | the operation phase's results — so a fourth phase, or a second method like `assign_deployed_services` | large |
| A6 | One link per profile, with the active one marked | profile-specific files plus `SPRING_PROFILES_ACTIVE` from the deployment | medium |
| A7 | Several evidence records per fact | a nested structure, which `Data.values` cannot hold — **this is where a fourth collection and an ADR become necessary** | large |
| A8a | **Asynchronous links** — JMS/ActiveMQ producers and consumers, the queue and the broker's transport | planned in `async-communication-plan.md`; six messaging interactions in Lakeside Mutual, none reconstructed today | medium |
| A8b | Kafka `security.protocol`, and a gRPC *client* call | further detectors. **Partly unblocked**: gRPC is not absent after all - Lakeside Mutual serves it from `risk-management-server`, and the server half is reconstructed since B3. What is still missing is the client half, and its only caller here is `risk-management-client`, which B2 reconstructs nothing for. Kafka remains blocked | medium |

**A1 is done.** It needed no new mechanism, and it completes the client/server
pair of which only the client half existed. **A2 is now the cheapest step**: the
client-certificate and weakened-verification facts, by name-based detection of
`TrustAllStrategy`, `NoopHostnameVerifier` and `InsecureTrustManagerFactory`.

**A8a is now the next step rather than A2**: a detection rule for smell 3.7 has
to see every interaction, and the six messaging links of Lakeside Mutual are
missing from the facts entirely — a false negative in the system the rule is
meant to judge. See `async-communication-plan.md`.

Worth knowing before planning the rest: **neither sample system configures TLS
at all.** Eleven services between Lakeside Mutual and park-and-charge, every one
a plaintext main connector and no management port. So every TLS-positive path is
reachable only through a fixture, and A2's positive cases will be too.

A7 is the one that forces an architectural decision rather than an addition:
the flat `Data.values` is the reason a fact can carry only one piece of
evidence today.

## A'. The other nine smells, planned

`smells/` holds one plan per smell of Ponce et al. (2022): the facts MRF would
have to reconstruct, the aspects a LEMMA technology model would have to declare,
the detection rule's three outcomes, and what the available systems can test.
Ordered by cost rather than by section number.

| § | Smell | Needs that does not exist yet | Size |
|---|---|---|---|
| ~~3.6~~ | ~~Hardcoded secrets~~ | **done, 2026-12-16.** See the table above and `smells/3-6-hardcoded-secrets.md` | — |
| ~~3.1~~ | ~~Insufficient access control~~ | **done, 2026-12-16** (MRF #24, LEMMA #30; `access-control.md`, `smells/3-1-insufficient-access-control.md`): facts, aspects, detector, editor warning, quickfix, skill and gates. 18 open operations on Lakeside Mutual, taken to 0 by two generated proposals, both REPAIR COMPLETE (`validation/2026-12-16-access-control/`) | — |
| ~~3.2~~ | ~~Publicly accessible microservices~~ | **done, 2026-12-21** (`exposure.md`, `smells/3-2-publicly-accessible-microservices.md`, `validation/2026-12-17-public-exposure/`): facts, aspects, detector, editor warning, quickfix, skill, two gate checks and a route probe. 6 nodes reachable from outside on Lakeside Mutual → 0 over two generated proposals; the first passed every gate and failed every route, the probe was strengthened, the second passed it and a live probe | — |
| 3.10 | Centralized authorization | **built, 2026-12-21 - OPEN, to return to** (`centralized-authorization.md`, `smells/3-10-centralized-authorization.md`): the paper's smell is authorization enforced at the edge alone with the services trusting the gateway - not a missing central authority, which the plan had misread. `EdgeAuthorization` on each gateway or reverse proxy, read by name from its configuration; `enforcement` and `authorityProperty` on §3.8's fact as information; a system-level rule over edge against services with the one cause `authorization:system`, a warning on the edge node, quickfix, skill, three checks (`rules`, `nokey`, `edge`) and §3.8's probe aimed past the edge. No edge of Lakeside Mutual enforces, so the smell is not there to find; a measured proposal waits for the runnable fixture system (A''). **What remains**: run the positive path end to end on that system, measure one generated proposal, record it in `validation/`; only then strike this row | medium |
| ~~3.8~~ | ~~Unauthenticated traffic~~ | **done, 2026-12-21** (`unauthenticated-traffic.md`, `smells/3-8-unauthenticated-traffic.md`, `validation/2026-12-21-unauthenticated-traffic/`): `RequestAuthentication` per check or `none`, `CallCredential` per interceptor; a rule over both halves that judges a service no service calls on the request half alone; two checks (`mismatch`, `nosecret`) and a probe in both directions. 3 services on Lakeside Mutual → 2 over two generated proposals, §3.1 18 → 6 on the way with no new §3.6 finding | — |
| 3.9 | Multiple user authentication | a user-store reader. Shares 3.1's reader | medium |
| 3.5 | Non-encrypted data exposure | **decision**: where a sensitivity marking comes from. Guessing from field names is excluded | large |
| 3.4 | Own crypto code | an import and dependency reader, and a shape matcher that is not name-based | large |
| 3.3 | Unnecessary privileges | **A4**, and the corpus declares none of the eight keys it would read | large |

**3.6, 3.1, 3.2 and 3.8 are done**, each measured end to end on Lakeside
Mutual; **3.10 is built but open**: measured only on a system that does not
have it, to be returned to once the runnable fixture system exists.
**3.9 is the next medium one**, and it needs the same runnable fixture
system a measured 3.10 proposal needs. **3.3 is the only one that cannot be
tested either way** against anything available here.

Two cross-cutting items the plans keep arriving at: **A7**, because several
facts want more than one piece of evidence, and the open question of whether the
operation DSL accepts aspects on containers, which 3.2 has answered: it does.

### A''. The campaign: every smell resolved on one tree

**After the separate smells, not before.** Each smell so far was resolved on
its own branch from `622632f`, one or two causes, to show its path works.
What has not been shown is the system with every finding of every detected
smell resolved on one tree - the *secured* Lakeside Mutual the thesis can
hold up - and that needs a driver the per-smell pipelines do not have.

| | |
|---|---|
| What it does | detect, pick the next cause by a fixed order, propose with that smell's skill, verify with `verify-refactoring.sh` against the models of the proposal's base, stack the commit, repeat; one final run of all five detections and every smell's probes on the result |
| The order, and why | **3.8 first**: the request check on the two backends also closes 3.1's 18 operations, without the literal key 3.1's own proposals introduced, so 3.1 needs no proposal. **3.7 next**: the four channel causes and the monitoring fix (the five recorded proposals of the `secured` tree), which turns the Customer Core's 3.8 finding into authenticated. **3.6 after 3.7**, because mutual TLS brings key stores and their passwords into the configuration. **3.2 last**, because the gateway changes every frontend URL and published port, and every earlier probe would otherwise be re-declared |
| What exists | one headless driver and one pipeline per smell under the validation packages' `driver/`; `base` on every record; the verify script per cause type |
| What is missing | the loop, the cause order, a run folder per campaign, and the final cross-smell report. Beside it, the **runnable fixture system** - an authorization server with introspection and signed tokens, three services, Compose - that a measured §3.10 proposal (a gateway that authorizes in front of services that do not), §3.9 and §3.8's OpenID Connect case all need |
| Cost | about 12 proposals at 5 to 7 USD, 3 to 4 hours wall time with verifications |
| Stays non-zero by design | 3.1's four operations open on purpose, 3.2's three frontends published, and what the models do not carry: the gateway-to-backend hop, the frontends' TLS, the Node service's request check |
| Size | medium |

## B. Node plugin, steps 3 and 4

Steps 1 and 2 are done. `node-plugin-plan.md` §8 holds the questions.

| # | Item | Note |
|---|---|---|
| B1 | The frontends | **decision**: reconstruct nothing, or their outgoing calls as `EXTERNAL` facts? Nothing is the honest default; the calls are architecture information no other plugin will see. Points at "nothing", given that frontend UI elements are already kept out of operation models |
| B2 | `risk-management-client` | **decision**: a command line tool, not a service. Nothing, or a `utility` microservice? Recommendation: reconstruct nothing and record why |
| ~~B3~~ | ~~A JavaScript parser for `createInsecure()` and the subscription~~ | **done, 2026-10-21, without a parser.** `mrf/plugins/service/node/javascript.py` reads the transport of a Node service's channels by name - `ServerCredentials.createInsecure`/`createSsl`, the `ssl` option of a connection, a protected broker scheme - as A2 reads `TrustAllStrategy` on the Java side. Scanning source text for an API name is not parsing, so ADR-0003 is untouched and no ADR was needed. `GrpcServer` and `MessageQueue` now carry `transportSecurity`, `clientAuth` where a client certificate is required, and the file as `valueSource` |

## C. Operation model diagrams

The third diagram family, in LEMMA: containers, deployment, `default values`.
Unplanned, no questions outstanding, and it would complete the set. Smaller than
the service diagrams were — the operation models are simpler, and the
reader-plus-graph pattern is now proven twice.

Worth knowing before planning it: an operation model's references into service
models are cross-model references, so the same constraint applies — they do not
resolve outside a running Xtext and have to be read from the parse tree. See
`../lemma/docs/service-diagram-plan.md` §3.

## D. Diagram follow-ups

Noticed while building the two diagram bundles; none of them is a defect.

| # | Item | Note |
|---|---|---|
| D1 | Transport security on dependency edges, and `PreAuthorize` on operations | declined deliberately in the interview because the smell work comes later. One annotation each on top of the existing graph, so this is the first thing to pick up once **A** lands |
| D2 | `examples/parking-spaces` draws five microservices side by side at 14.6:1 | inherent to a model that declares five in one file; would need one diagram per microservice, which contradicts one diagram per model |
| D3 | Dependency diagrams are written beside the **first** selected model | arbitrary when selecting across folders; a folder picker or a fixed name would fix it |
| D4 | `PlantUmlRenderer` and `tools/check-bundle-requires.py` are shared by requiring the data diagram bundle | deliberate at two consumers; a third would justify `de.fhdo.lemma.diagram.common` |
| D5 | Parameter aspects (`RequestParam`, `PathVariable`, `RequestBody`, `Valid`) on the interface diagram | declined as the detail most likely to crowd the picture; the graph already carries them |
| D6 | Linking an operation's parameter type to its class in the data model diagram | would mean one picture spanning both model kinds |

## E. Debt and housekeeping

| # | Item | Note |
|---|---|---|
| E1 | MRF known issues | already listed in `CLAUDE.md` under *Known issues*, to be fixed when the area is touched rather than as a campaign. The `sping.py` → `spring.py` rename wants a dedicated commit |
| E2 | Plugin registration still hand-wired, against **Accepted** ADR-0002 | all ten ADRs are now Accepted (2026-10-13), so the three-place wiring - `PluginType`, the CLI `choices`, the handler's phase branch - is a deviation rather than a pending question. Migrating to entry points in `pyproject.toml` removes it |
| E3 | `../lemma/de.fhdo.lemma.servicedsl.extractor` build config contradicts itself | `build.properties` says `output.. = bin/`, the committed `.classpath` says `target/classes`. The local working copy fixes it but also carries m2e entries, which is why it has been kept out of commits. Wants the output-folder change alone, in its own commit |
| E4 | `temp.txt` in the LEMMA working copy | pre-existing, untracked |
| ~~E5~~ | ~~**Lakeside Mutual cannot be built as a container system**~~ | **done, 2026-10-14.** Its Dockerfiles named `openjdk:21-slim-buster`, withdrawn from Docker Hub, so the system could not be built patched or unpatched. Fixed in the sample's own repository on `fix/container-base-images`: the five Java services build on `eclipse-temurin:21-jdk` and run on `:21-jre`, neither of which sets a `WORKDIR`, so the `file:./certs/...` paths of the mutual-TLS work still resolve. The *system starts* gate now runs, and a refactoring reached **VERIFIED** |

## What this list does not contain

Publication and evaluation work: which systems to reconstruct for the thesis,
what to measure, and what to compare against. That is not derivable from the
code and belongs with the author.
