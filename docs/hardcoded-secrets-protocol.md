# Protocol: resolving Hardcoded secrets on Lakeside Mutual

The second security smell of Ponce et al. (2022) this toolchain takes from
source code to a verified repair, after *Non-Secured Service-to-Service
Communications* (`experiment-protocol.md`). Everything a validation package
needs to repeat or audit it: what was measured, how each number was produced,
every commit involved, the environment, and what the evidence does not
establish.

> Ponce, Soldani, Astudillo, Brogi: Smells and refactorings for microservices
> security. *JSS* 192 (2022) 111393, **§3.6 Hardcoded Secrets**. Suggested
> refactoring: **Encrypt Secrets at Rest**.

Written so that a reader can tell a measurement from a claim without reading
the code. Where this protocol differs from the §3.7 one, the difference is
stated.

## 1. The pipeline, and where the smell is decided

```
source code ──MRF──▶ MongoDB ──LEMMA──▶ models ──validator/detector──▶ report ──skill──▶ patch ──verify──▶ verdict
             facts              generate            judge                        propose          measure
```

| Step | Tool | What it does for §3.6 |
|---|---|---|
| Reconstruct | MRF, Docker plugin | one `ConfiguredCredential` fact per credential-shaped property of the configuration a container ships: `property`, `kind`, `valueForm`, `placeholder`, `hasDefault`, `profile`. **Never the value.** On the operation node, because the configuration file is what the container ships |
| Generate | LEMMA reconstruction | the fact becomes an operation aspect on the container in `operation/architecture.operation`, declared in `deployment_base.technology` |
| Judge | LEMMA `HardcodedSecretsDetector` (command line) and `HardcodedSecretsValidator` (editor), both through `CredentialVerdict` | `literal` → finding; `placeholder` → clean; `placeholder` with `hasDefault` → finding; `empty` → not decidable; node without the fact → counted apart. Findings group by the store: `credential:<kind>` |
| Propose | skill `resolve-hardcoded-secrets` | the refactoring procedure, four recipes, the definition of done in MRF's recognition rules |
| Verify | `verify-refactoring.sh` | five gates: clean build, in-place build, the cause gone, the system starts, **and no literal value of the baseline on an added line** |

The split is ADR-0009's: MRF states facts, LEMMA decides the smell, the AI or
a person proposes, the toolchain measures. ADR-0010 admits a proposal only
when verified.

## 2. Inputs

| | |
|---|---|
| Sample system | Lakeside Mutual, upstream `master` = `357ca2d`, evaluated on `622632f` (five Dockerfiles changed to a base image that still exists; no configuration line differs from `master`) |
| Reconstruction | `uv run mrf -r -p Java Spring Communication Docker Protobuf Node -t <worktree>` |
| Database | MongoDB `mrf`, dropped before the run (`db.dropDatabase()`), so the documents are this run's only |
| Models | `de.fhdo.lemma.reconstruction/tools/reconstruct.sh --target <folder>`; 5 domain, 5 service, 1 operation model |
| Detection | `de.fhdo.lemma.servicedsl.smells/tools/detect-smells.sh <folder> --report <file>`; the folder holds the operation model, which the credential rule reads |

The credentials the sample holds, as the sources state them at `622632f`
(public development values of a published sample; quoted here because the
reconstruction deliberately does not carry them):

| Cause | File | Property |
|---|---|---|
| `credential:database` | `customer-core`, `customer-management-backend`, `customer-self-service-backend`, `policy-management-backend` / `src/main/resources/application.properties` | `spring.datasource.password = sa` |
| `credential:apiKey` | `customer-core` | `apikey.validkeys=b318ad736c6c844b;999ab497f8ec1052;9b93ebe19e16bbbd` |
| | the three callers | `apikey.value=<one of the three>` |
| `credential:broker` | `customer-self-service-backend`, `policy-management-backend` | `spring.activemq.password=secret` |
| not read | `risk-management-server/config.json` | `"password": "secret"` |

Ten properties in four files. The reconstruction reports **twelve** facts,
because `docker-compose.yml` builds `customer-core` twice (`customer-core` and
the NGINX demonstration's `app`) and each container ships the configuration.
The Node consumer's `config.json` is not a file the reader opens; its
container is counted as *no credential fact*, not as clean.

## 3. Baseline, measured

`smells-baseline.md` in the rc6 record, from the unpatched `622632f`:

| | |
|---|---|
| §3.7 findings | 11 (unchanged by this work) |
| Credentials kept in the repository | **12**, on 5 nodes, 3 causes |
| Referenced from the environment | 0 |
| Not decidable | 0 |
| Nodes with no credential fact | 3: `RiskManagementServerContainer`, `Proxy`, `SpringBootAdmin` |

Causes: `credential:apiKey` 5 findings on 5 nodes, `credential:database` 5 on
5, `credential:broker` 2 on 2.

**The sample's own comment agrees with the finding.** Above `apikey.validkeys`
the authors wrote: *"API keys should not be hardcoded in a real application
but injected by the container or managed in a data store. We provide it here
for convenience."*

## 4. Proposals

Two, one per cause, stacked, **written by hand** with the skill as the
checklist rather than generated by the model. The §3.7 protocol's runs were
model-generated; these are not, and that is the first difference to state
when the two are compared. The skill was followed step by step and every
constraint of `constraints.md` was obeyed; the toolchain measured the result
the same way it measures a generated patch.

| Record | Cause | Sample commit | Changes |
|---|---|---|---|
| `refactorings/2026-12-14-rc6-credential-database` | `credential:database` | `6d9618a` on `622632f` | 14 files, +105/−8: four `application.properties`, `docker-compose.yml`, `.gitignore`, `.env.example`, `scripts/generate-secrets.sh`, three test profiles, one test annotation, `README.md`, `REFACTORING-NOTES.md` |
| `refactorings/2026-12-14-rc7-credential-apikey` | `credential:apiKey` | `20b2cbd` on `6d9618a` | four `application.properties`, `docker-compose.yml`, `.env.example`, the generator, three test profiles, the notes |

What a patch does, in one sentence each: the literal becomes `${NAME}` with
no default; the deployment forwards `NAME` from a gitignored `.env`;
`.env.example` lists the names; a generator writes development values; tests
that start a context get a test-only value in test scope. For the API key,
both ends move: the Customer Core's accepted list and each caller's key, and
the generator derives the list from the keys so the pair stays consistent.

`credential:broker` was **not** resolved. Its repair has a third end the
reconstruction does not see - the Node consumer's `config.json` - and the
recipe for it (`node-config.md`) is untested; it is left as the next proposal
rather than folded into these two.

## 5. Verification, measured

On the tree with rc6 and rc7 applied, reconstructed into a dropped database,
generated and judged exactly as the baseline (`smells-after.md`,
`architecture-after.operation` in the rc6 record):

| Gate | Result | How |
|---|---|---|
| **smell** | **12 → 2** credentials in the repository; `credential:database` and `credential:apiKey` have no finding left; `credential:broker` still 2; **10 referenced** from the environment, 0 not decidable, the same 3 nodes without a fact | detection over the regenerated operation model |
| **secrets** | none of the four literal values (`sa`, the three keys) appears on an added line of either patch | `grep` over `patch.diff`, the check `verify-refactoring.sh` gate 5 performs |
| **clean** (partial) | `./mvnw test` green in all four Java services, with no `.env` present, no `Could not resolve placeholder` | run in the patched worktree, **not yet in a fresh worktree**, which is what the gate proper does |
| **inplace** | not run | — |
| **starts** | not run | `verify-refactoring.sh` runs it; the script finds `scripts/generate-secrets.sh` as it finds a certificate generator |

So the model-level claim is established and the build claim is nearly so;
the runtime claim is not yet. The record says *not run*, not *passed*.

The generated operation model after the patch, for the Customer Core
container (`architecture-after.operation`):

```
deploymentBase::_aspects.ConfiguredCredential(property = "apikey.validkeys", kind = "apiKey", valueForm = "placeholder", placeholder = "CUSTOMER_CORE_API_KEYS");
deploymentBase::_aspects.ConfiguredCredential(property = "spring.datasource.password", kind = "database", valueForm = "placeholder", placeholder = "CUSTOMER_CORE_DB_PASSWORD");
```

## 6. What the evidence does and does not establish

**Established, at the model level.** After the two patches the repository
states no database password and no API key; it states a name for each. The
detection decides exactly this question and nothing else.

**Not established.** Three things, each the limit of a different part:

- *That the value rests encrypted.* The paper's refactoring is **Encrypt
  Secrets at Rest**, and its sources add: never alongside the application,
  never in the repository, never through environment variables. The patches
  satisfy the second; the values sit in a plain `.env` beside the application
  and reach the process as environment variables. The toolchain cannot see
  the difference between an environment variable and a vault, and a `source`
  fact on `ConfiguredCredential` is the addition that would let it. The three
  steps that close the gap - SOPS with age, Docker secrets with Spring
  `configtree`, Vault through Spring Cloud Vault - are designed in
  `encryption-at-rest.md` of the rc6 record and not applied.
- *That the deployment does not put a literal back.* A placeholder is judged
  clean even when a committed compose file sets `DB_PASSWORD=sa` beside it.
  Gate 5 catches this for the values the baseline reported; a value that was
  never a finding is not looked for.
- *That the Node consumer and the broker are handled.* `credential:broker`
  remains, and `config.json` is outside the reader's view in both states.

**Twelve, not ten.** A credential is counted once per node that ships it. A
reader who compares with the §3.7 figures should know that §3.7 counts
channels and this counts facts per node; neither is a count of configuration
lines.

## 7. Environment

| | |
|---|---|
| MRF | `728825b`, branch `feat/hardcoded-secrets` |
| LEMMA | `b183ea99`, branch `feat/hardcoded-secrets`; `de.fhdo.lemma.operationdsl.extractor` compiled headlessly by `tools/check.sh`, not yet rebuilt in Eclipse |
| Sample | `622632f`; patches `6d9618a`, `20b2cbd` on branch `refactoring/2026-12-14-rc6-credentials` of the local clone of `github.com/Microservice-API-Patterns/LakesideMutual` |
| Java | OpenJDK 21.0.12.1 |
| Maven | wrapper, Apache Maven 3.8.5; Spring Boot 3.3.4 |
| Python | 3.13.15 under uv 0.13.1 |
| MongoDB | 7.0.43 in Docker 29.8.2 |
| Eclipse | Xtext 2.44.0 bundles as the headless classpath |
| Machine | one developer machine, macOS 27.0, arm64; every step sequential |
| Date | 2026-12-14 |

## 8. Reproducing it

From a clone of the three repositories at the commits above, with Docker
running:

```sh
# 0. a clean copy of the sample, and an empty database
git -C <LakesideMutual> worktree add <clean> 622632f
docker run -d --name mrf-mongo -p 27017:27017 mongo:7
docker exec mrf-mongo mongosh --quiet mrf --eval 'db.dropDatabase()'

# 1. baseline
cd <mrf> && uv run mrf -r -p Java Spring Communication Docker Protobuf Node -t <clean>
<lemma>/de.fhdo.lemma.reconstruction/tools/reconstruct.sh --target <models>
<lemma>/de.fhdo.lemma.servicedsl.smells/tools/detect-smells.sh <models> --report <models>/smells.md
#    expect: Credentials kept in the repository | 12

# 2. the patches
git -C <clean> apply <mrf>/refactorings/2026-12-14-rc6-credential-database/patch.diff
git -C <clean> apply <mrf>/refactorings/2026-12-14-rc7-credential-apikey/patch.diff

# 3. after
docker exec mrf-mongo mongosh --quiet mrf --eval 'db.dropDatabase()'
cd <mrf> && uv run mrf -r -p Java Spring Communication Docker Protobuf Node -t <clean>
<lemma>/de.fhdo.lemma.reconstruction/tools/reconstruct.sh --no-build --target <models-after>
<lemma>/de.fhdo.lemma.servicedsl.smells/tools/detect-smells.sh --no-build <models-after> --report <models-after>/smells.md
#    expect: Credentials kept in the repository | 2, referenced | 10

# 4. the remaining gates
cd <lemma>/de.fhdo.lemma.servicedsl.smells
tools/verify-refactoring.sh --proposal <mrf>/refactorings/2026-12-14-rc6-credential-database \
    --source <LakesideMutual> --base 622632f --models <models> --mrf <mrf>
```

The detection is deterministic: the same sources yield the same twelve facts
and the same two causes every run. The patches are recorded, so step 2 is a
replay rather than a repetition; a model-generated proposal for the same
request would be a different experiment, and none has been run.

## 9. Artefacts

| Where | What |
|---|---|
| `refactorings/2026-12-14-rc6-credential-database/` | `request.md`, `constraints.md`, `skill.md` (verbatim copy), `model.txt` (results), `patch.diff`, `smells-baseline.md`, `smells-after.md`, `architecture-before.operation`, `architecture-after.operation`, `encryption-at-rest.md` |
| `refactorings/2026-12-14-rc7-credential-apikey/` | `constraints.md`, `skill.md`, `model.txt`, `patch.diff` |
| `docs/hardcoded-secrets.md` | the design and the measurement of the detection |
| `docs/smells/3-6-hardcoded-secrets.md` (branch `docs/smell-reconstruction-plans`) | the plan, written before the detection existed |
| LEMMA `de.fhdo.lemma.reconstruction/test/expected/lakeside-mutual/operation/architecture.operation` | the accepted operation model, guarding that the facts reach the model with their values |
| LEMMA `de.fhdo.lemma.servicedsl.smells/test/fixtures/credentials.operation` | the fixture the rule is tested against, every outcome once |

## 10. Addendum, 2026-12-15: a generated run of all three causes

Section 8 closes with *none has been run*. One has since, and it changes two
statements above: a model-generated proposal exists for every cause, and the
`inplace` and `starts` gates have passed for a credential patch.

**How it differs from sections 4 and 5.** The three proposals were generated
by the model, not written by hand; they went through the LEMMA quickfix path
- `RefactoringRequests.ofCredentials`, `PromptBuilder`, `ClaudeCliProposer`,
`ProposalApplier` - driven headlessly by a small Java driver that passes the
dialog's two answers as arguments. The dialog itself was not exercised. One
worktree of `622632f`; each proposal based on the commit the previous one was
applied as; mechanism `configtree` (Docker secrets, Spring `configtree`) for
every cause; model `claude-fable-5-1`, Claude Code CLI 2.1.292. After each
patch the tree was reconstructed into a dropped database, generated and judged
as in section 8, and `verify-refactoring.sh` ran with `--base` at the patch's
base commit.

| Stage | Base | Commit | Kept in repository | Referenced | §3.7 findings |
|---|---|---|---|---|---|
| baseline | — | `622632f` | 12 | 0 | 11 |
| `credential:database` | `622632f` | `64ed9e8` | 7 | 5 | 11 |
| `credential:apiKey` | `64ed9e8` | `681ff1d` | 2 | 10 | 11 |
| `credential:broker` | `681ff1d` | `4fd0d11` | **0** | **12** | 11 |

Not decidable 0 and nodes with no credential fact 3 at every stage.

| Proposal | Turns | Duration | Cost | Patch | Verdict |
|---|---|---|---|---|---|
| database | 126 | 690 s | 6.59 USD | 488 lines, 13 files | REPAIR COMPLETE, 5 passed, 0 failed, 0 skipped |
| apiKey | 103 | 439 s | 4.37 USD | 569 lines, 14 files | REPAIR COMPLETE, 5 passed, 0 failed, 0 skipped |
| broker | 140 | 737 s | 6.85 USD | 440 lines, 10 files | REPAIR COMPLETE, 5 passed, 0 failed, 0 skipped |

**What it establishes beyond section 6.** The build gates and the start gate
hold for a credential patch, three times, from a clean checkout. The broker
cause, left open in section 4, is resolved at the model level.

**What it still does not establish.** `configtree` moves a value into a Docker
secrets file the deployment mounts; that is out of the repository and out of
the environment, but not encrypted at rest, so the first bullet of section 6
stands. And after the broker patch the Node consumer's `MessageQueue` fact
reads `credentialsConfigured = "false"` where the baseline read `"true"`: the
patch moved the value out of `config.json`, and the reader, which never opened
the value, now sees no credential there at all. The detection counts the node
as *no credential fact* in both states; whether the Node service still
authenticates to the broker was confirmed only by the `starts` gate, which
reports no unreachable peer, not by a fact.

**Environment.** MRF `b3a162e`, LEMMA `6b20c234`, both branch
`feat/hardcoded-secrets`; otherwise as section 7. Date 2026-12-14, about 40
minutes end to end including the three reconstructions and verifications.

**Artefacts.** Not in this repository. The three records - `request.md`,
`constraints.md`, `skill.md`, `patch.diff`, `notes.md`, `model.txt`,
`result.json`, `verification.md` each - sit beside the sample's clone in
`lemma-refactorings-e2e/`, and the three commits on its branch
`e2e/hardcoded-secrets`. The four reports and operation models of the stages
were kept with the driver, outside both repositories.
