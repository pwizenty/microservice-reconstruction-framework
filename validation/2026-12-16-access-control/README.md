# Validation package: resolving Insufficient access control on Lakeside Mutual

The third security smell of Ponce et al. (2022) this toolchain takes from
source code to a verified repair, after *Non-Secured Service-to-Service
Communications* (§3.7, `docs/experiment-protocol.md`) and *Hardcoded
secrets* (§3.6, `docs/hardcoded-secrets-protocol.md`). Everything a reviewer
needs to repeat or audit it is in this folder: what was measured, how each
number was produced, every commit involved, the records of the two
generated proposals with their prompts, patches and gate results, the
reports and models before and after, the driver that ran it, and what the
evidence does not establish.

> Ponce, Soldani, Astudillo, Brogi: Smells and refactorings for microservices
> security. *JSS* 192 (2022) 111393, **§3.1 Insufficient access control**.
> Suggested refactoring: **Use OAuth 2.0**.

Written so that a reader can tell a measurement from a claim without reading
the code. Where this run differs from the §3.6 protocol, the difference is
stated.

## 1. The pipeline, and where the smell is decided

```
source code ──MRF──▶ MongoDB ──LEMMA──▶ models ──validator/detector──▶ report ──skill──▶ patch ──verify──▶ verdict
             facts              generate            judge                        propose          measure
```

| Step | Tool | What it does for §3.1 |
|---|---|---|
| Reconstruct | MRF, Spring plugin (`mrf/plugins/service/spring/security.py`) | reads each service's Spring Security configuration by name: one `AccessRule` fact per pattern of the filter chain (`pattern`, `access`, `role`, `method`, `declaredOpen`), one `SecurityFilterChain` fact per configuration class (`authorization`, `csrfDisabled`, `methodSecurity`), and `mechanism` on the `PreAuthorize` fact of an annotated operation. No dataflow; what it cannot read is `unresolved` |
| Generate | LEMMA reconstruction | the facts become aspects on the microservice and its operations in `service/*.services`, declared in `spring.technology` |
| Judge | LEMMA `InsufficientAccessControlDetector` (command line) and `InsufficientAccessControlValidator` (editor), both through `AccessVerdict` | per operation, the first matching rule deciding as Spring decides: a chain with no authorization → finding on every operation; inline `permitAll` → finding; `permitAll` from a named constant → open on purpose, listed; `authenticated`/`hasRole`/`hasAuthority` or an honoured `PreAuthorize` → guarded; unresolved, unreadable or unmatched → not decidable; no chain fact → not looked at. Findings group by the service: `access:<Service>` |
| Propose | skill `resolve-insufficient-access-control` | the refactoring procedure, four recipes, the definition of done in MRF's recognition rules; the user's list of operations to stay open |
| Verify | `verify-refactoring.sh` | the four gates - clean build, in-place build, the cause gone, the system starts - and two checks inside the smell gate: **whitelist**, nothing declared open the request did not name; **readable**, the chain still reconstructs as rules |

The split is ADR-0009's: MRF states facts, LEMMA decides the smell, the AI
proposes, the toolchain measures. ADR-0010 admits a proposal only when
verified.

## 2. Inputs

| | |
|---|---|
| Sample system | Lakeside Mutual, upstream `master` = `357ca2d`, evaluated on `622632f` (five Dockerfiles changed to a base image that still exists; no Java source or configuration line differs from `master`) |
| Worktree | branch `e2e/access-control` of the local clone of `github.com/Microservice-API-Patterns/LakesideMutual`, from `622632f`; each proposal based on the commit the previous one was applied as |
| Reconstruction | `uv run mrf -r -p Java Spring Communication Docker Protobuf Node -t <worktree>`, into a dropped database before every run |
| Models | `de.fhdo.lemma.reconstruction/tools/reconstruct.sh --target <folder>`; 5 domain, 5 service, 1 operation model |
| Detection | `de.fhdo.lemma.servicedsl.smells/tools/detect-smells.sh <folder> --deployment <folder>/operation --report <file>` |
| Proposer | the LEMMA quickfix path - `RefactoringRequests.ofAccess`, `PromptBuilder`, `ClaudeCliProposer`, `ProposalRecord`, `ProposalApplier` - driven headlessly by `driver/E2eAccessProposer.java`, which passes the dialog's one answer as an argument. The dialog itself was not exercised |
| Operations to stay open | **none**, for both causes. The experiment's choice, not a finding of the detection: it asks the proposer to close every reported operation, which is the strictest reading of the smell and the one the gates can measure |
| Model | `claude-fable-5-1`, Claude Code CLI 2.1.292, `--permission-mode acceptEdits`, 45 minutes limit |

The access control the sample states at `622632f`, as the sources state it
(quoted here because the models carry no file paths):

| Service | `WebSecurityConfiguration` | What the chain says |
|---|---|---|
| `customer-core` | `AUTH_WHITELIST` (10 patterns) `.permitAll()`, `anyRequest().authenticated()`, an API-key filter | configured |
| `customer-self-service-backend` | `OPTIONS /**` and `AUTH_WHITELIST` (12 patterns) `.permitAll()`, `anyRequest().authenticated()`, a token filter; eight `@PreAuthorize("isAuthenticated()")` | configured |
| `customer-management-backend` | no `authorizeHttpRequests` - *"In this case, the API is accessible without authentication."* | **none** |
| `policy-management-backend` | no `authorizeHttpRequests` - the same comment | **none** |
| `risk-management-server` | Node, Express; no Spring Security | no fact |

## 3. Baseline, measured

`reports/smells-0-base.md`, from the unpatched `622632f`:

| | |
|---|---|
| §3.7 findings | 11 (unchanged by this work) |
| §3.6 credentials kept in the repository | 12 (unchanged) |
| **Operations anyone may invoke** | **18**, on 2 services, 2 causes: `access:PolicyManagement` 12, `access:CustomerManagement` 6 |
| Operations judged guarded | 15: CustomerCore 7 behind `anyRequest().authenticated()`, CustomerSelfService 8 by `@PreAuthorize` |
| Operations open on purpose | 4: CustomerSelfService's whitelist - `/customers`, `/cities`, `/insurance-quote-requests`, `/auth` |
| Operations that could not be judged | 0 |
| Services with no access-control fact | 1: RiskManagement |

Two measurements the plan named before the detection existed are among
these: `POST /policies`, which §3.8's live probe reached without a
credential, is one of the eighteen; `GET /cities/{postalCode}`, measured
live as `200` without one, is one of the four declared exceptions.

## 4. Proposals

Two, one per cause, stacked, **generated by the model** through the quickfix
path - unlike the §3.6 protocol's first two, which were written by hand -
with *no operation to stay open*. Each proposal saw the tree the previous
one left.

| Record | Cause | Base | Sample commit | Turns | Duration | Cost | Patch |
|---|---|---|---|---|---|---|---|
| `records/2026-12-16-access-policymanagement-1797417940097` | `access:PolicyManagement`, 12 operations | `622632f` | `7c4b0a2` | 83 | 1029 s | 5.88 USD | 576 lines, 12 files |
| `records/2026-12-16-access-customermanagement-1797418459844` | `access:CustomerManagement`, 6 operations | `7c4b0a2` | `91c7e36` | 89 | 513 s | 5.52 USD | 784 lines, 16 files |

What each patch does, in the proposer's own account (`notes.md`): the
service performed no authentication of its own, so the chain alone could
not close anything without choosing a credential. The proposer chose the
one the system already uses against its backends - the bearer API key the
Customer Core checks with `APIKeyAuthFilter` and `APIKeyAuthenticationManager`,
and which `FAQ.md` documents as the smoke test of the Policy Management
backend itself - and copied that mechanism into the service: a filter, a
manager, `apikey.validkeys` in `application.properties` with one key per
client, and `authorizeHttpRequests` with `requestMatchers(AUTH_WHITELIST).permitAll()`
(Swagger, actuator, the H2 console) followed by `anyRequest().authenticated()`.
The three frontends that call the two backends send the key from their
`.env`. A `@WebMvcTest` per service asserts `401` without a key, with an
unknown key and with a key lacking the `Bearer ` prefix, and `200` with a
valid one. No authorization server, issuer or user store was introduced.

The chains after the patches, as the models state them
(`models/2-after-CustomerManagement/*.services`): PolicyManagement
`authorization = "configured"`, seven whitelist rules `declaredOpen = true`
and `anyRequest` `authenticated`; CustomerManagement the same shape with
nine whitelist rules. Zero `unresolved`.


## 5. Verification, measured

Each record verified by `verify-refactoring.sh` against the models of the
tree it was made for, `--base` at its base commit, the system
re-reconstructed into a dropped database and re-judged
(`records/*/verification.md`, second run):

| Gate | `access:PolicyManagement` | `access:CustomerManagement` |
|---|---|---|
| clean: applies to a clean checkout, build green | PASS | PASS |
| inplace: build in the working tree | PASS - no key material to generate, so the clean build is the build in place | PASS, likewise |
| smell: the cause gone, the count fallen | PASS, 18 → 6, `access:PolicyManagement` none left | PASS, 6 → 0, `access:CustomerManagement` none left |
| whitelist: nothing declared open the request did not name | PASS | PASS |
| readable: the chain still reconstructs as rules | PASS | PASS |
| starts: the system comes up, no peer lost | PASS | PASS |
| **Verdict** | **REPAIR COMPLETE**, 6 passed, 0 failed, 0 skipped | **REPAIR COMPLETE**, 6 passed, 0 failed, 0 skipped |

The first verification of each record read NOT MEASURED with five gates
passed and the in-place gate skipped: a patch that generates no key
material has no in-place build distinct from the clean one, and the gate
reported that as a skip, which the verdict reads as "not measured". The
gate was corrected to pass on the clean gate's verdict in that case (LEMMA
`e7633c7e`), both records were re-verified, and `verification.md` keeps
both runs with a note. Nothing about the patches changed between the runs.

The three reports, stage by stage:

| Stage | Commit | Operations anyone may invoke | Guarded | Open on purpose | §3.6 credentials in the repository | §3.7 findings |
|---|---|---|---|---|---|---|
| baseline | `622632f` | 18 | 15 | 4 | 12 | 11 |
| after `access:PolicyManagement` | `7c4b0a2` | 6 | 27 | 4 | 13 | 11 |
| after `access:CustomerManagement` | `91c7e36` | **0** | **33** | 4 | **14** | 11 |

Not decidable 0 and services with no access-control fact 1 (RiskManagement)
at every stage.

**What the whitelist check measured, and what it did not.** The check
compares the operations listed as *open on purpose* for the service before
and after the patch, against the record's `keepOpen`. Both patches added a
whitelist constant - Swagger, actuator, the H2 console - and none of those
paths is an operation of the service model, so no declared-open operation
appeared and the check passed. The constants are visible in the models as
`AccessRule` facts with `declaredOpen = true` and are listed in section 6.

Cost of the run: 11.40 USD, 172 turns, 26 minutes of proposing; about 32
minutes end to end including the three reconstructions and the four
verifications.


## 6. What the evidence does and does not establish

**Established, at the model level.** After the two patches no operation
of Lakeside Mutual's Spring services may be invoked by anyone who reaches
the service: 18 → 6 → 0, the four declared exceptions unchanged, the two
causes gone, and the chains readable - the toolchain can still tell what
they state.

**Established by the gates.** See section 5: whether the patched system
builds from a clean checkout, builds in place, still starts, and whether
the proposer declared anything open the request did not allow.

**Not established.** Four things, each the limit of a different part:

- *That the refactoring is the paper's.* Ponce et al. prescribe **Use OAuth
  2.0**; the patches enact access control per request with an API key,
  which is what the sample already does for the Customer Core and what the
  skill prescribes for a system without an issuer. Per-request, verifiable,
  and not OAuth 2.0. The skill records the OAuth 2.0 resource server recipe
  and does not use it on a corpus without an issuer.
- *That the trade-off is acceptable.* **Each patch introduced a §3.6
  finding**: a literal `apikey.validkeys` in the service's
  `application.properties`, and the keys in the frontends' `.env` files,
  which the reconstruction does not read. The report says so - credentials
  kept in the repository rose 12 → 13 → 14 - and that is the toolchain
  working as designed: resolving one smell with the system's own mechanism
  inherits that mechanism's smell. The §3.6 resolution path exists and
  would move them; it was not run here, because this package measures one
  smell.
- *That the frontends still work.* The start gate brings the system up and
  reads its logs; it does not drive a browser. The patches change three
  frontends' API clients to send the key, and a `@WebMvcTest` per backend
  answers `200` to a valid key, but no gate here exercised a frontend
  against a patched backend.
- *That the whitelist is right.* `/console/**` - the H2 console - is
  declared open on both services, copied from the Customer Core's own
  whitelist. The detection lists it as open on purpose because a named
  constant says so; whether the H2 console belongs on a production
  whitelist is a review question the detection cannot answer, and the
  package puts it in front of the reviewer.

**The dialog was not exercised.** The driver passed its one answer - no
operation stays open - as an argument. The Eclipse route builds the same
request through `AccessCauseFindings` and `OpenOperationsDialog`; both
compiled headlessly and neither has run in a workbench.


## 7. Environment

| | |
|---|---|
| MRF | `8e1e17e`, branch `feat/access-control` |
| LEMMA | `7b1f5ffb`, branch `feat/access-control`; the smells bundles compiled headlessly by `tools/check.sh` (354 checks), the UI bundle compiled headlessly once, not rebuilt in Eclipse |
| Sample | `622632f`; patches `7c4b0a2`, `91c7e36` on branch `e2e/access-control` of the local clone |
| Java | OpenJDK 21.0.12.1 |
| Maven | wrapper, Apache Maven 3.8.5; Spring Boot 3.3.4 |
| Python | 3.13.15 under uv 0.13.1 |
| MongoDB | 7.0.43 in Docker 29.8.2 |
| Eclipse | Xtext 2.44.0 bundles as the headless classpath |
| Machine | one developer machine, macOS 27.0, arm64; every step sequential |
| Date | 2026-12-16 |

## 8. Reproducing it

From a clone of the three repositories at the commits above, with Docker
and `claude` installed:

```sh
# 0. a clean copy of the sample, and an empty database
git -C <LakesideMutual> worktree add -b e2e/access-control <worktree> 622632f
docker run -d --name mrf-mongo -p 27017:27017 mongo:7

# 1. baseline
docker exec mrf-mongo mongosh --quiet mrf --eval 'db.dropDatabase()'
cd <mrf> && uv run mrf -r -p Java Spring Communication Docker Protobuf Node -t <worktree>
<lemma>/de.fhdo.lemma.reconstruction/tools/reconstruct.sh --target <models-0>
<lemma>/de.fhdo.lemma.servicedsl.smells/tools/detect-smells.sh <models-0> --deployment <models-0>/operation --report smells-0.md
#    expect: | Operations anyone may invoke | 18 |

# 2. replay the recorded patches (a replay, not a repetition: a new proposal is a new experiment)
git -C <worktree> apply records/<policy-management record>/patch.diff && git -C <worktree> commit -am "rc8"
git -C <worktree> apply records/<customer-management record>/patch.diff && git -C <worktree> commit -am "rc9"

# 3. after
#    steps 1 again into <models-2>; expect: | Operations anyone may invoke | 0 |

# 4. the gates, per record, against the models of the tree it was made for
cd <lemma>/de.fhdo.lemma.servicedsl.smells
tools/verify-refactoring.sh --proposal records/<record> --source <LakesideMutual> --base <its base> --models <models-of-its-base> --mrf <mrf>
```

`driver/pipeline.sh` is the script that ran all of it, with the paths of
this machine; `driver/E2eAccessProposer.java` is the headless stand-in for
the quickfix, compiled against `de.fhdo.lemma.servicedsl.smells/.headless/classes`
and the Eclipse jars `tools/check.sh` uses. To generate rather than replay,
run it as the script does.

## 9. Artefacts

| Where | What |
|---|---|
| `records/<date>-access-<service>-<id>/` | per proposal: `request.md`, `constraints.md`, `skill.md` (verbatim), `patch.diff`, `notes.md` (the AI's own account, which the second proposal appended to the first's), `model.txt` (cause, keepOpen, model, turns, duration, cost, base), `result.json` (the CLI's raw output), `verification.md` (both runs of the gates). The patches state the API keys they introduce - development values the proposer invented for a published sample, plus the one the sample already documents in `FAQ.md` - which is the §3.6 finding section 6 names |
| `reports/smells-0-base.md`, `smells-1-after-PolicyManagement.md`, `smells-2-after-CustomerManagement.md` | the three detection reports |
| `models/<stage>/` | the generated service models of the two services and `architecture.operation`, per stage |
| `driver/` | `pipeline.sh`, `E2eAccessProposer.java`, `pipeline.log` |
| MRF `docs/access-control.md` | the design and measurement of the facts |
| MRF `docs/smells/3-1-insufficient-access-control.md` | the plan, with its status and the five departures |
| LEMMA `de.fhdo.lemma.servicedsl.smells/test/fixtures/access.services` | the fixture the rule is tested against, every outcome once |
