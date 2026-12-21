# Validation package: resolving Unauthenticated traffic on Lakeside Mutual

The fifth security smell of Ponce et al. (2022) this toolchain takes from
source code to a verified repair, after §3.7, §3.6, §3.1
(`validation/2026-12-16-access-control/`) and §3.2
(`validation/2026-12-17-public-exposure/`). Everything a reviewer needs to
repeat or audit it is in this folder: what was measured, how each number
was produced, every commit involved, the records of the two generated
proposals with their prompts, patches and gate results, the reports and
models before and after, the driver that ran it, the live probe, and what
the evidence does not establish.

> Ponce, Soldani, Astudillo, Brogi: Smells and refactorings for microservices
> security. *JSS* 192 (2022) 111393, **§3.8 Unauthenticated traffic**.
> Suggested refactorings: **Use Mutual TLS** and **Use OpenID Connect**;
> §3 of the paper says both apply.

Written so that a reader can tell a measurement from a claim without reading
the code. As in the §3.2 package, this one has two rounds for one reason:
**the first proposal passed every gate while the stack it was probed in
accepted nobody**, the probe was given a second direction, and the second
proposal passed the stronger probe. Both rounds are recorded.

## 1. The pipeline, and where the smell is decided

```
source code ──MRF──▶ MongoDB ──LEMMA──▶ models ──validator/detector──▶ report ──skill──▶ patch ──verify──▶ verdict
             facts              generate            judge                        propose          measure
```

| Step | Tool | What it does for §3.8 |
|---|---|---|
| Reconstruct | MRF, Spring plugin (`mrf/plugins/service/spring/authentication.py`) | reads each service's security configuration by name: one `RequestAuthentication` per filter the chain registers or mechanism it enables (`mechanism`, `filter`, `headerProperty`, `keySetProperty`, `scope`), one with `mechanism = none` for a chain that registers neither; and one `CallCredential` per HTTP-client interceptor that writes a credential header (`credentialKind`, `header`/`headerProperty`, `credentialProperty`). Property names only, never a value |
| Generate | LEMMA reconstruction | the facts become aspects on the microservice in `service/*.services`, declared in `spring.technology` |
| Judge | LEMMA `UnauthenticatedTrafficDetector` (command line) and `UnauthenticatedTrafficValidator` (editor), both through `AuthenticationVerdict` | per service, from three facts: what its connectors demand of a client (`clientAuth` of `ServerEndpoint`, §3.7's fact; a plaintext connector demands nothing), what its chain checks on the request, and whether another reconstructed microservice calls it (`ServiceCall`). A service another service calls is clean only with both halves; a service no service calls is judged on the request half alone, because its clients hold no client certificate. Cause `authentication:<Service>`, naming §3.7's `endpoint:<Service>` as the transport half |
| Propose | skill `resolve-unauthenticated-traffic` | the two halves and who delivers each, the procedure, four recipes, the definition of done in MRF's recognition rules; the proposer declares under `## Probes` the key variables and the URLs |
| Verify | `verify-refactoring.sh` | the four gates - clean build, in-place build, the cause gone, the system starts - two checks inside the smell gate: **mismatch**, no reconstructed caller left sending nothing its callee demands; **nosecret**, the credentials kept in the repository did not rise; and **probes**: every declared URL refuses a request without a credential and answers one with the throwaway key the stack was given |

The split is ADR-0009's: MRF states facts, LEMMA decides the smell, the AI
proposes, the toolchain measures. ADR-0010 admits a proposal only when
verified.

## 2. Inputs

| | |
|---|---|
| Sample system | Lakeside Mutual, upstream `master` = `357ca2d`, evaluated on `622632f` (five Dockerfiles changed to a base image that still exists; no Java source or configuration line differs from `master`) |
| Worktree | branch `e2e/unauthenticated-traffic` of the local clone of `github.com/Microservice-API-Patterns/LakesideMutual`, reset to `622632f` before each round; the two proposals are independent, both based on `622632f` |
| Reconstruction | `uv run mrf -r -p Java Spring Communication Docker Protobuf Node -t <worktree>`, into a dropped database before every run |
| Models | `de.fhdo.lemma.reconstruction/tools/reconstruct.sh --target <folder>`; 5 domain, 5 service, 1 operation model |
| Detection | `de.fhdo.lemma.servicedsl.smells/tools/detect-smells.sh <folder> --deployment <folder>/operation --report <file>` |
| Proposer | the LEMMA quickfix path - `RefactoringRequests.ofAuthentication`, `PromptBuilder`, `ClaudeCliProposer`, `ProposalRecord`, `ProposalApplier` - driven headlessly by `driver/E2eAuthenticationProposer.java`. The §3.8 quickfix has no dialog: the paths that stay open are §3.1's declared exceptions, which the facts state |
| Cause | `authentication:PolicyManagement`, the request half: the backend behind `POST /policies`, measured live during the §3.7 work as `200` without a credential |
| Model | `claude-fable-5-1`, Claude Code CLI 2.1.345, `--permission-mode acceptEdits`, 45 minutes limit |

What the sample states at `622632f`, as the sources state it (quoted here
because the models carry no file paths):

| Service | Request check | Connectors | Called by |
|---|---|---|---|
| `customer-core` | `APIKeyAuthFilter` reading `apikey.header`, accepted set `apikey.validkeys` | plaintext 8110 | the three other Spring backends, each sending `Bearer ${apikey.value}` |
| `customer-self-service-backend` | `AuthenticationTokenFilter`, a user token in `token.header` | plaintext 8080 | no service; the self-service frontend |
| `customer-management-backend` | none - *"the API is accessible without authentication"* | plaintext 8100 | no service; the customer-management frontend |
| `policy-management-backend` | none, the same comment | plaintext 8090 (+ the embedded broker) | no service over HTTP; two frontends |
| `risk-management-server` | Node, no Spring configuration | gRPC 50051 | no fact |

## 3. Baseline, measured

`reports/smells-1-0-base.md`, from the unpatched `622632f`
(`reports/smells-2-0-base.md`, from the same tree, is identical):

| | |
|---|---|
| §3.7 findings | 11 (unchanged by this work) |
| §3.6 credentials kept in the repository | 12 |
| §3.1 operations anyone may invoke | 18 |
| §3.2 nodes reachable from outside | 6 (unchanged) |
| **Services accepting unauthenticated requests** | **3**: CustomerCore, CustomerManagement, PolicyManagement |
| of which, mutual TLS but no request check | 0 |
| of which, a request check over an unauthenticated transport | 1: CustomerCore - an API key over plaintext, called by three services; the transport half is §3.7's `endpoint:CustomerCore` |
| of which, called by no other service and checking nothing | 2: CustomerManagement, PolicyManagement |
| Services judged authenticated | 1: CustomerSelfService - a user token on a service no service calls |
| Services whose authentication could not be judged | 0 |
| Services with no authentication fact | 1: RiskManagement |
| Callers not sending what the callee demands | 0: all three callers of the Core send its key |

## 4. Proposals

Two, **both generated by the model** through the quickfix path, both from
`622632f`, both for `authentication:PolicyManagement`, missing half
`request`. They are not stacked: round 2 is a repetition of round 1 after
the probe and the skill were changed.

| Round | Record | Sample commit | Turns | Duration | Cost | Patch |
|---|---|---|---|---|---|---|
| 1 | `records/2026-12-21-authentication-policymanagement-1797865571630` | `d6fd540` (tag `e2e-authentication-round1`) | 75 | 388 s | 4.54 USD | 482 lines, 12 files |
| 2 | `records/2026-12-21-authentication-policymanagement-1797866885429` | `beb46f8` | 111 | 850 s | 7.24 USD | 670 lines, 19 files |

Both patches enact the same design, in the proposers' own accounts
(`notes.md`): the mechanism the system already uses for service-to-service
requests - the Customer Core's pre-authenticated API-key filter - copied
into the Policy Management backend as `APIKeyAuthFilter` and
`APIKeyAuthenticationManager`, constructed inline in the chain bean from
`@Value("${apikey.header}")` and `@Value("${apikey.validkeys}")`,
registered with `addFilter`, followed by `anyRequest().authenticated()`,
with `httpBasic` and `formLogin` disabled so Spring's generated password
cannot stand in. The accepted set is a placeholder with **no default**,
filled from the environment through the Compose file and a Kubernetes
Secret created out of band; an empty set rejects everyone. No path is
exempted, because the service has no whitelist constant of its own: the
actuator, the OpenAPI document and Swagger UI are closed too, and both
notes say that Spring Boot Admin, which polls `/actuator/**` without a
key, now sees the instance as unauthorized. The two browser frontends that
call the service send the key from their own environment, injected at
container start by `react-env`, never from a literal. No service calls the
backend over HTTP, so no `CallCredential` on a backend was needed. Neither
proposal applied mutual TLS, as the request said.

Where the two differ: round 2 adds a `@WebMvcTest` that imports the real
configuration and asserts `401` without a key, `200` with the accepted
one, and an answered preflight - with a key generated per run, so the test
holds no credential - and documents the variables in the READMEs and
`FAQ.md`. And round 2's notes declare, under `## Probes`, the three
environment variables the key lives in beside the URLs; round 1's declare
the URLs alone.

The models after each patch (`models/<round>-1-after/PolicyManagement.services`,
identical between the rounds): `SecurityFilterChain(authorization = "configured")`,
`AccessRule(pattern = "anyRequest", access = "authenticated")`, and
`RequestAuthentication(mechanism = "apiKey", filter = "APIKeyAuthFilter",
headerProperty = "apikey.header", keySetProperty = "apikey.validkeys",
scope = "allRequests")` where the baseline had `authorization = "none"`
and `mechanism = "none"`.

## 5. Verification, measured

Each record verified by `verify-refactoring.sh` against the models of the
baseline, `--base 622632f`, the system re-reconstructed into a dropped
database and re-judged (`records/*/verification.md`). The round-1 record
holds two runs, because the probe changed between them.

| Gate | Round 1, run 1 (probe as built) | Round 1, run 2 (after LEMMA `76bf34c9`) | Round 2 |
|---|---|---|---|
| clean: applies to a clean checkout, build green | PASS | PASS | PASS |
| inplace: build in the working tree | PASS - no key material, the clean build is the build in place | PASS | PASS |
| smell: the cause gone, the count fallen | PASS, 3 → 2, `authentication:PolicyManagement` none left | PASS | PASS |
| mismatch: every reconstructed caller sends what its callee demands | PASS | PASS | PASS |
| nosecret: credentials kept in the repository did not rise | PASS, 12 before, 12 after | PASS | PASS, 12 before, 12 after |
| starts: the system comes up, no peer lost | PASS | PASS | PASS |
| probes | PASS: *every declared URL refuses a request without a credential* - six URLs, all `401` | **FAIL**: *REFACTORING-NOTES.md declares no `- env:` line under `## Probes`, so no key could be supplied and a check that rejects everyone cannot be told from one that works* | PASS: four URLs `401` without a credential **and `200` with the key** supplied through `POLICYMANAGEMENT_APIKEY_VALIDKEYS`, `POLICY_MANAGEMENT_FRONTEND_APIKEY`, `CUSTOMER_SELF_SERVICE_FRONTEND_APIKEY` |
| **Verdict** | **REPAIR COMPLETE**, 7 passed | **GATE FAILED**, 6 passed, 1 failed | **REPAIR COMPLETE**, 7 passed, 0 failed, 0 skipped |

**What the two runs of round 1 say.** Round 1's stack was started by the
verify step with no environment: `APIKEY_VALIDKEYS` unset, the accepted set
empty, the filter refusing everyone. The probe asked whether a request
without a credential is refused, and every URL answered `401` - as a wall
would. The patch was in fact correct; a hand-run probe with a throwaway key
(`driver/live-probe-round1.log`) answered `200` on `/policies` and
`/actuator/health` with either frontend's key, `401` without one, with an
unknown one and with an empty bearer, `401` on `POST /policies` without a
credential, `200` on the CORS preflight, and both frontends' `__ENV.js`
carried their key. But the gate had not measured that, and would have said
REPAIR COMPLETE of a filter that rejected everyone. LEMMA `76bf34c9` gave
the probe its second direction: the notes declare the variables the key
lives in, the verify step sets each to one throwaway key before the stack
starts, and every URL has to answer with it. Run 2 is that probe on the
unchanged round-1 patch: GATE FAILED, because the notes declare no
variable. Round 2, generated with the skill saying so, declares them and
passes both directions.

The reports, stage by stage (`reports/`):

| Stage | Commit | §3.8 findings | Authenticated | §3.1 open operations | §3.1 guarded | §3.6 credentials | §3.7 | §3.2 |
|---|---|---|---|---|---|---|---|---|
| baseline | `622632f` | 3 | 1 | 18 | 15 | 12 | 11 | 6 |
| after round 1 | `d6fd540` | **2** | 2 | **6** | 27 | 12 | 11 | 6 |
| after round 2 | `beb46f8` | **2** | 2 | **6** | 27 | 12 | 11 | 6 |

Two rows beside the smell's own deserve the reader's attention. **§3.1
fell from 18 to 6**: the twelve operations of PolicyManagement that anyone
could invoke are now behind `anyRequest().authenticated()`, which is what
§3.1's own proposal for the same service achieved on 2026-12-16 - and
**§3.6 stayed at 12**, where that proposal raised it to 13 by writing the
key into `application.properties`. The constraint *never introduce the
credential as a literal* was written from that measurement, and this is
the measurement that it held.

Cost of the run: 11.78 USD, 186 turns, 21 minutes of proposing; about 40
minutes end to end including four reconstructions, two verifications in the
pipeline, the re-verification of round 1 and the live probe.

## 6. What the evidence does and does not establish

**Established, at the model level.** After either patch the Policy
Management backend reconstructs with a request check of mechanism `apiKey`
on every request, its chain as configured, and no caller the models know
left without the credential: 3 → 2, the cause gone, nothing moved to a
whitelist, nothing weakened elsewhere.

**Established by the gates and the probes.** For round 2: the patched
system builds from a clean checkout with Java 21, starts, refuses every
declared URL without a credential and answers each with the key the stack
was given, kept the repository's credential count where it was, and left
every reconstructed caller sending what its callee demands. For round 1:
all of that except the second direction of the probe, which the gate of
the time did not ask and the hand-run probe answered.

**Established about the apparatus**, and the reason this package has two
rounds. A probe that measures only *refused without a credential* accepts
a filter that refuses everyone, and the verify step's stack - started with
no environment - is exactly the stack in which such a filter and a working
one look alike. The probe now supplies the key and asks for an answer. It
still probes what the proposer declares: a URL the notes omit is not
probed, and the key reaches only the variables the notes name.

**Not established.** Five things, each the limit of a different part:

- *That the refactoring is the paper's.* Ponce et al. prescribe OpenID
  Connect for the request half; the patches enact a shared API key, which
  is what the sample already does for the Customer Core and what the skill
  prescribes for a system without an issuer. A key authenticates a client
  application, not a user. The skill records the resource-server recipe
  and does not use it on a corpus without an issuer.
- *That the transport half is right for this service.* The rule judged
  PolicyManagement on the request half alone because no reconstructed
  microservice calls it; its clients are the two frontends, over plaintext
  HTTP on a developer's host. Whether the browsers' TLS exists is a fact
  about the deployment in front of the host, which the models do not
  carry. The Customer Core's finding - the transport half, `endpoint:CustomerCore`
  - stays open and is §3.7's, resolved on the `secured` tree of the §3.7
  work and not here.
- *That the frontends work end to end.* The live probe shows both
  frontends' pages and their injected key; it does not drive a browser
  through a call. Round 2's `@WebMvcTest` asserts the backend's answers
  with and without a key, not a frontend's.
- *That monitoring survives.* Both proposers declare that Spring Boot
  Admin, polling `/actuator/**` without a key, now sees the instance as
  unauthorized, and chose not to open the actuator because the service
  declares no whitelist constant. The start gate found no new unreachable
  peer in the logs, and nothing here exercised the admin server's view.
  This is the monitoring regression `docs/monitoring-regression.md`
  describes for §3.7, in its §3.8 form, and the notes name it rather than
  the gate.
- *What the models cannot see.* The embedded broker's connectors on the
  same node, the Node service's gRPC endpoint, and the frontends' own
  requests are not judged by this rule; the two unguarded backends were,
  because their chains were read and state no check.

**The dialog was not exercised.** There is none for §3.8; the quickfix
builds the request directly. The Eclipse route builds it through
`AuthenticationCauseFindings`; it compiled headlessly and has not run in a
workbench.

## 7. Environment

| | |
|---|---|
| MRF | `89c85af`, branch `feat/unauthenticated-traffic` (this package is the commit after it) |
| LEMMA | `76bf34c9`, branch `feat/unauthenticated-traffic`; `tools/check.sh` 517 checks; round 1 proposed and first verified at `ccc8904e`, re-verified at `76bf34c9` |
| Sample | `622632f`; patches `d6fd540` (tag `e2e-authentication-round1`) and `beb46f8` on branch `e2e/unauthenticated-traffic` of the local clone, both children of `622632f` |
| Java, tools | Homebrew OpenJDK 25.0.5.1 / 27.0.1.1 for the Eclipse bundles |
| Java, sample | Microsoft OpenJDK 21.0.12.1 through `LEMMA_BUILD_JAVA_HOME` |
| Maven | wrapper, Apache Maven 3.8.5; Spring Boot 3.3.4 |
| Python | 3.13.15 under uv 0.13.17 |
| MongoDB | 7.0.43 in Docker 29.8.2 |
| Eclipse | Xtext 2.45.0 bundles as the headless classpath |
| Machine | one developer machine, macOS 27.0, arm64; every step sequential |
| Date | 2026-12-21 |

## 8. Reproducing it

From a clone of the three repositories at the commits above, with Docker
and `claude` installed:

```sh
# 0. a clean copy of the sample, and an empty database
git -C <LakesideMutual> worktree add -b e2e/unauthenticated-traffic <worktree> 622632f
docker run -d --name mrf-mongo -p 27017:27017 mongo:7

# 1. baseline
docker exec mrf-mongo mongosh --quiet mrf --eval 'db.dropDatabase()'
cd <mrf> && uv run mrf -r -p Java Spring Communication Docker Protobuf Node -t <worktree>
<lemma>/de.fhdo.lemma.reconstruction/tools/reconstruct.sh --target <models-0>
<lemma>/de.fhdo.lemma.servicedsl.smells/tools/detect-smells.sh <models-0> --deployment <models-0>/operation --report smells-0.md
#    expect: | Services accepting unauthenticated requests | 3 |

# 2. replay a recorded patch (a replay, not a repetition: a new proposal is a new experiment)
git -C <worktree> apply records/<record>/patch.diff && git -C <worktree> commit -am "rc"

# 3. after
#    step 1 again into <models-1>; expect: | Services accepting unauthenticated requests | 2 |

# 4. the gates, with the sample built by its own JDK
export LEMMA_BUILD_JAVA_HOME="$(/usr/libexec/java_home -v 21)"
cd <lemma>/de.fhdo.lemma.servicedsl.smells
tools/verify-refactoring.sh --proposal records/<record> --source <LakesideMutual> --base 622632f --models <models-0> --mrf <mrf>
#    round 1: expect GATE FAILED on probes, no `- env:` line declared
#    round 2: expect REPAIR COMPLETE

# 5. the live probe of round 1 with a throwaway key
bash driver/live-probe.sh     # paths of this machine inside
```

`driver/pipeline.sh` is the script that ran rounds 1 and 2 (`ROUND=1|2`,
`CAUSE=authentication:PolicyManagement`), with the paths of this machine;
`driver/E2eAuthenticationProposer.java` is the headless stand-in for the
quickfix, compiled against `de.fhdo.lemma.servicedsl.smells/.headless/classes`
and the Eclipse jars `tools/check.sh` uses.

## 9. Artefacts

| Where | What |
|---|---|
| `records/<date>-authentication-policymanagement-<id>/` | per round: `request.md` (the finding, the missing half, the facts), `constraints.md`, `skill.md` (verbatim, so round 1's copy predates the `- env:` line), `patch.diff`, `notes.md` (the AI's own account, `REFACTORING-NOTES.md`), `model.txt` (cause, missingHalf, transport cause, model, CLI, turns, duration, cost, base), `result.json`, `verification.md` (two runs for round 1, one for round 2) |
| `reports/smells-<round>-<stage>.md` | the detection reports per round, before and after |
| `models/<round>-<stage>/` | the generated service models of PolicyManagement and CustomerCore per stage; the other models do not change under these patches |
| `driver/` | `pipeline.sh`, `E2eAuthenticationProposer.java`, `pipeline-round1.log`, `pipeline-round2.log`, `verify-round1-keyprobe.log` (run 2), `live-probe.sh`, `live-probe-round1.log` |
| MRF `docs/unauthenticated-traffic.md` | the design and measurement of the facts |
| MRF `docs/smells/3-8-unauthenticated-traffic.md` | the plan, with its status and the departures |
| LEMMA `de.fhdo.lemma.servicedsl.smells/test/fixtures/authentication.services` | the fixture the rule is tested against, every outcome once |
