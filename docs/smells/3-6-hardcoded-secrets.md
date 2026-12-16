# Plan: §3.6 Hardcoded secrets

**Cheapest of the ten, and the only one whose positive case the corpus already
holds.** The reader that would supply the facts is already written; what is
missing is a classifier, two aspects and a rule.

**Status 2026-12-16: done.** Detection, quickfix and verified repair are on
`dev` in both repositories - MRF #22 (`505409b`), LEMMA #28 (`0ab5f7f4`). Three
things differ from the plan below, and the plan is left as written so the
difference stays visible:

- The fact sits on the **operation node** that ships the configuration, not on
  the microservice (§5): the configuration file is what a container ships, and
  the secret store is a deployment concern. So the count is per node - **12
  credentials on 5 nodes over 3 causes**, because the compose file builds
  `customer-core` twice - and a service with no container carries no fact.
- The user chooses the mechanism (`environment`, `sops`, `configtree`,
  `vault`) in the quickfix dialog, and the skill has seven recipes rather than
  four; `verify-refactoring.sh` has a fifth gate that greps the patch for every
  literal the baseline reported.
- After the broker patch RiskManagement's `MessageQueue` reads
  `credentialsConfigured = "false"`, not `"true"` as §9's done-condition
  assumed: the value left `config.json`, and the reader sees no credential
  there at all.

Measured: a generated run of all three causes, 12 → 7 → 2 → 0 credentials in
the repository, every patch REPAIR COMPLETE on five gates
(`../hardcoded-secrets-protocol.md` §10). The §3.7 count stayed at 11.

## 1. The smell

Ponce et al. §3.6: credentials — passwords, tokens, keys — kept in plain form in
source code, configuration or a repository, rather than in a secret store.
Violates confidentiality, integrity and authenticity. 8 of the 58 studies.

Suggested refactoring: **Encrypt Secrets at Rest**, by way of established
security libraries. So the decision a detection has to reach is not "is this
string a secret" alone, but **"is this secret in the repository in a form anyone
reading the repository can use"**.

## 2. What a detection needs

| | |
|---|---|
| Where a credential-shaped property is declared | file, property name, profile |
| Whether its value is a literal or a reference | `sa` versus `${DB_PASSWORD}` versus a vault reference |
| Whether the file is in the repository | a committed `application.properties` versus one mounted at deploy time |
| What kind of credential it is | database, broker, API key, signing key — so a report can be read |

The second row is the whole smell. `spring.datasource.password = sa` and
`spring.datasource.password = ${DB_PASSWORD}` are the same property with the
same name; only one of them is the smell.

## 3. What MRF reads today

`mrf/plugins/service/communication/configuration.py` builds a
`ServiceConfiguration` per service holding **every** property of
`application*.properties` and `application*.yml`, by name, plus a dictionary per
profile. It already distinguishes a literal from a placeholder:
`is_placeholder`, `split_placeholder` and `resolve` exist and are used for the
broker address.

So the input is complete. **Nothing new has to be parsed.** What exists only as a
by-product is the classification: the reader keeps values so that
`server.ssl.client-auth` can be read, not so that a credential can be found.

Two more sources are already opened elsewhere and would widen coverage:
`docker-compose.yml` `environment` blocks (`mrf/utilities/docker.py`) and the
Kubernetes manifests' `env` (not read at all — A4).

## 4. The facts to reconstruct

One fact per credential-shaped property, on the microservice.

| Field | Values | From |
|---|---|---|
| `property` | the property name, e.g. `spring.datasource.password` | the configuration reader |
| `kind` | `database`, `broker`, `apiKey`, `token`, `keyStore`, `unclassified` | a name table |
| `valueForm` | `literal`, `placeholder`, `empty` | `is_placeholder` |
| `placeholder` | the referenced name where `valueForm = placeholder`, else absent | `split_placeholder` |
| `profile` | the profile the property was found under, absent for the default | `profile_properties` |
| `valueSource` | the file the property was read from | the reader |

**The value itself is never reconstructed.** This is a hard rule, not a
preference: a reconstruction that copies `sa` or `b318ad736c6c844b` into MongoDB
and then into a generated model has published the credential into two more
places and made the smell worse. The existing messaging fact sets the precedent —
`credentialsConfigured: true` says a credential exists and never what it is, and
a test asserts that neither `secret` nor `queueuser` reaches the model.

`kind` comes from a name table in a new `mrf/utilities/secrets.py`, in the style
of `sping.py`: suffixes (`password`, `secret`, `token`, `apikey`, `api-key`,
`credentials`, `private-key`, `keystore-password`) and known full names
(`spring.datasource.password`, `spring.activemq.password`). A property that
matches no entry yields **nothing** rather than `unclassified` — reporting every
property as a possible secret is how a detection becomes unread.

## 5. The LEMMA side

One aspect, not single-valued — a service has several credentials:

```text
// One credential-shaped configuration property of a service, and whether its
// value is in the repository or referenced from the environment. The value is
// deliberately absent: see MRF's secrets reader.
aspect ConfiguredCredential for microservices {
    string property;
    string kind;
    string valueForm;
    string placeholder;
    string profile;
}
```

`valueSource` stays undeclared, as it is for `ServerEndpoint` and the two Node
aspects: the reconstruction records an absolute path and a generated model has to
be identical on every machine.

Declared in each of the four technology models under `service aspects`, beside
`ServerEndpoint`.

## 6. The detection rule

In `de.fhdo.lemma.servicedsl.smells`, a second detector beside
`NonSecuredCommunicationDetector`, sharing nothing but the report:

| Input | Outcome |
|---|---|
| `valueForm = literal` | **finding**. The credential is in the repository |
| `valueForm = placeholder` | judged clean. Resolution is the deployment's business, and A5 is what would check it |
| `valueForm = empty` | **not decidable** — an empty password is either a real default or a value supplied elsewhere |
| a service with no `ConfiguredCredential` at all | **never looked at**, counted separately. A service may genuinely have no credential, and a service whose configuration was not read looks identical |

Root cause for grouping: `credential:<kind>`, because the refactoring acts per
store — moving every `spring.datasource.password` to a secret store is one piece
of work regardless of how many services declare one.

## 7. What the corpus offers

Measured on Lakeside Mutual at `622632f`:

```text
spring.datasource.password = sa          customer-core, customer-management-backend,
                                         policy-management-backend
spring.activemq.password = secret        policy-management-backend,
                                         customer-self-service-backend
apikey.validkeys = b318ad736c6c844b;…    customer-core      (three literal keys)
apikey.value = 9b93ebe19e16bbbd          customer-management-backend
apikey.value = 999ab497f8ec1052          policy-management-backend
token.header = X-Auth-Token              customer-self-service-backend  (not a secret —
                                         a header name, and the classifier must not
                                         report it)
```

**Nine literal credentials across five services, and one near-miss that tests
the classifier's precision.** `apikey.header=Authorization` and
`token.header=X-Auth-Token` match a naive `*key*`/`*token*` pattern and are not
credentials; both must be judged clean, which is why the name table keys on the
property's last segment rather than on a substring.

No service uses a placeholder for a credential, so **the negative case needs a
fixture** — one service with `${DB_PASSWORD}` and one with a vault reference.

## 8. Cost and dependencies

| | |
|---|---|
| New MRF code | `mrf/utilities/secrets.py` (name table), one detector in the communication plugin, one meta-data fact |
| New LEMMA code | one aspect in four technology models, one detector, report section, fixture |
| Depends on | nothing. Not A5, not A7 — one fact carries one property and one source |
| Blocks | nothing |
| Size | small. Smallest of the ten |

## 9. The resolution

The fourth step, built the way §3.7's is (ADR-0010): an AI authors a patch in
a throwaway worktree, the toolchain re-reconstructs the system and decides
whether the cause is gone. Nothing below changes the model, and nothing is
applied to the user's tree.

**Refactoring**: *Encrypt Secrets at Rest* — in practice, the credential leaves
the repository and reaches the process from a secret store or the environment,
and the configuration keeps only a reference.

**One invocation covers one cause, `credential:<kind>`**: every
`spring.datasource.password` of the system in one patch, every broker
credential in another. The store decides the recipe, not the service.

**Skill**: `resolve-hardcoded-secrets`, beside
`resolve-non-secured-communication` in `refactoring-plugin/skills/`, citing
§3.6. Its references, by where the credential has to go:

| Recipe | Covers |
|---|---|
| `references/spring-placeholder.md` | `${NAME}` in `application.properties`, with a default **only** where the value is not a credential |
| `references/compose-secrets.md` | `secrets:` and `env_file` in `docker-compose.yml`; never a literal under `environment:` |
| `references/node-config.md` | a Node service's `config.json`, which reads from `process.env` instead |
| `references/local-development.md` | an untracked `.env` from a committed `.env.example`, so the system still starts on a clean checkout |

**Invariants, in the system prompt and settled by verification**, not in the
skill:

- Never write the credential value anywhere that is committed. Moving `sa` from
  `application.properties` into `docker-compose.yml` `environment:` is the same
  smell one file further out, and the §4 reader does not see it — so the finding
  would clear while nothing changed. The verify step therefore also greps the
  patch for every literal the baseline reported.
- Never weaken a credential to make a test pass: no empty password, no
  `permitAll`, no disabled API-key filter.
- Never edit a `.services`, `.data` or `.operation` file.

**Definition of done, in MRF's recognition rules**:

| Cause | Done when MRF reconstructs |
|---|---|
| `credential:database` | every `ConfiguredCredential` with `kind = database` has `valueForm = placeholder`, and none `literal` |
| `credential:apiKey` | the same for `kind = apiKey`, on the callee **and** the callers — a key moved out of `customer-core` and left literal in the two services that send it is half a patch |
| `credential:broker` | the same for `kind = broker`, and RiskManagement's `config.json` reads from the environment (its `MessageQueue` still says `credentialsConfigured = "true"`) |

**Gates**, all four, as `verify-refactoring.sh` runs them for §3.7:

1. The cause's findings are **gone** after re-reconstruction and detection —
   not fewer. A count that merely fell means a credential was missed.
2. The build is green in the worktree.
3. The build is green on a **clean checkout** of the patch, with no `.env`
   present. This is where a patch that made a test read a secret file fails.
4. The system starts under compose, with the secrets supplied through the
   mechanism the patch introduced, and the API-key check still answers `401`
   to a request without a key — the probe §3.8's measurement already has.

**What the corpus can verify**: everything. Lakeside Mutual is the one system
whose positive case needs no fixture — ten credentials, three causes, measured —
and after the patch the expected report is `0 literal, 10 placeholder, 0 not
decidable`, with RiskManagement still counted apart because its credential is
not in a file the reader opens. That last line is deliberate: the resolution of
this smell makes RiskManagement neither better nor worse in the report, and a
patch that silently "fixed" the count there would be acting on a service the
detection never looked at, which the preconditions forbid.

**What it cannot verify**: whether the secret store itself is adequate. The
toolchain sees that a value is referenced, never where the reference resolves,
and that is A5's territory.

**Pitfall this smell adds to the folder**: a credential with a default —
`${DB_PASSWORD:sa}` — is a placeholder to the reader and a literal to anyone
who runs the system without setting it. The reader reports `valueForm =
placeholder` and a `default` field is worth adding to the fact before the
resolution ships, so the detection can judge it as what it is.

## 10. Not in this plan

- **Scanning source code for literal credentials.** A password in a `.java`
  string is the same smell, and finding it means reading every string literal in
  the system. Configuration is where this system's credentials actually are, and
  a plan that starts with the harder half delivers nothing.
- **Git history.** A credential removed from `HEAD` but present in history is
  still exposed. That is a repository-scanning tool's job, not a
  reconstruction's.
- **Judging whether a credential is strong.** `sa` being a weak password is not
  this smell.
- **Resolving a placeholder to the value the deployment supplies.** A5. A
  placeholder pointing at an environment variable that `docker-compose.yml`
  then sets to a literal is the smell one level out, and this plan judges it
  clean — stated here so the limit is in the record rather than discovered later.

## 11. Open questions

- **Does `apikey.validkeys` holding three keys become one fact or three?** One
  property, one fact, is the cheaper answer and loses the count. Three facts
  need the value split, which is close to handling the value.
- Should a property found only under a non-default profile be a finding at all?
  A credential in `application-test.properties` is in the repository, but it may
  guard nothing. **Recommendation:** report it, with `profile` set, and let the
  reader decide — the alternative is a rule that silently ignores the file where
  most literal credentials live.
