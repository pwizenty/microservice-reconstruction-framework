# Hardcoded secrets, end to end

The second security smell the toolchain decides, after
*Non-Secured Service-to-Service Communications*. Smell **§3.6 of Ponce et al.
(2022)**, and the first one whose positive case the sample system already holds,
which is why it was built first of the nine that were planned in
[`smells/`](smells/).

> Ponce, Soldani, Astudillo, Brogi: Smells and refactorings for microservices
> security. *JSS* 192 (2022) 111393, §3.6. Suggested refactoring:
> **Encrypt Secrets at Rest**.

The plan this implements is [`smells/3-6-hardcoded-secrets.md`](smells/3-6-hardcoded-secrets.md).
This file is what was built, what it measured, and where its view ends.
The repair of the sample system and its measurement are in
[`hardcoded-secrets-protocol.md`](hardcoded-secrets-protocol.md), written for a
validation package.

## 1. What decides the smell

A credential - a password, a token, a key - kept in plain form in the source
code, the configuration or the repository instead of in a secret store. So the
question a detection has to answer is not "is this string a secret" but
**"is this secret in the repository in a form anyone reading the repository can
use"**.

One field answers it:

```properties
spring.datasource.password = sa              # the finding
spring.datasource.password = ${DB_PASSWORD}  # the same property, not the smell
```

Same name, same kind of store, same service. Only the first one puts the
credential where anyone who can clone the repository holds it.

## 2. The split

ADR-0009, unchanged: **MRF collects facts, LEMMA decides the smell.** So MRF
reports that a property is credential-shaped and what form its value has, and
nothing in MRF is named `insecure` or carries a severity.

| | |
|---|---|
| MRF | `ConfiguredCredential` on the **operation node** that deploys the service: `property`, `kind`, `valueForm`, `placeholder`, `hasDefault`, `profile`, `valueSource` |
| LEMMA | `HardcodedSecretsDetector`, over the operation model: literal is a finding, placeholder is clean unless it carries a default, empty is not decidable, and a node with no fact at all is *not looked at* |

**Why the node and not the microservice.** The configuration file is what the
container ships, and the secret store the refactoring moves a value into is a
deployment concern: `docker-compose.yml` `secrets:`, an `env_file`, a
Kubernetes `Secret`. A service model says what a service offers and requires;
where its credentials sit is a property of how it is deployed. So the fact is
reconstructed by the Docker plugin, for every service module below a
container's build directory, and lives in the `operation` collection and the
operation model. The consequence is stated rather than hidden: **a service
with no container in a compose file carries no credential fact**, and a run
without the Docker plugin reconstructs none.

## 3. What MRF reads

**Nothing new is parsed.** `mrf/plugins/service/communication/configuration.py`
already builds a `ServiceConfiguration` per service holding every property of
its `application*.properties` and `application*.yml` by name, with a dictionary
per profile and the file each property came from, and it already distinguishes a
literal from a placeholder - `is_placeholder`, `split_placeholder` - because the
broker address needed that.

What was added is the classification and the form:

| File | What it holds |
|---|---|
| `mrf/utilities/secrets.py` | the name tables and the vocabulary, as `sping.py` holds Spring's |
| `mrf/plugins/service/communication/credentials.py` | `configured_credentials`, `is_credential`, `kind_of`, `value_form` |
| `credentials.py` | `credential_data`, the fact as meta-data, which the Docker plugin attaches |
| `docker_plugin.py` | one `Data` entry per credential on the container, for every service module below its build directory |

### The classifier keys on segments, not substrings

Three tables, in this order:

1. a **last segment that makes the property no credential** whatever precedes
   it: `header`, `expiration`, `username`, `user`, `url`, `alias`, `algorithm`
   and the rest. `token.header` is a header name;
2. a **last segment that names a credential on its own**: `password`, `secret`,
   `client-secret`, `private-key`, `validkeys`, `token`, `keystore-password` …;
3. an **owner segment** that names a credential whose last segment only says
   *value*: `apikey.value`, `token.value`.

A property matching none of them yields **nothing** rather than a credential of
unknown kind. Reporting every property as a possible secret is how a detection
becomes unread.

Rule 1 exists because of the sample system rather than in theory. Lakeside
Mutual declares five properties that match a substring pattern over `key`,
`token` or `user` and are not credentials:

```properties
apikey.header=Authorization          # four services declare this
token.header=X-Auth-Token
token.expiration=604800
spring.datasource.username=sa
spring.activemq.user=queueuser
```

A substring classifier would report more false positives than findings on the
one system whose positive case is real.

`kind` - `database`, `broker`, `apiKey`, `token`, `keyStore`, `unclassified` -
comes from a prefix table, longest match first, because the prefix names the
store: `spring.datasource.password` and `spring.activemq.password` are the same
last segment under two different stores, and the store is what a refactoring
moves. `unclassified` is kept rather than guessed: a property whose name says it
is a credential and not which kind is still a finding.

### The value is never reconstructed

A hard rule, not a preference. Not as a field, not as evidence, not truncated.
A reconstruction that copies `sa` into MongoDB and from there into a generated
model has published the credential into two more places and made the smell
worse. The messaging fact set the precedent - `MessageQueue` reports
`credentialsConfigured` and never what the credential is - and two tests assert
it here:

- `tests/test_configured_credentials.py` asserts that no value of the fixture
  reaches the facts, over the whole serialised model;
- the LEMMA suite asserts that no value reaches the report.

The name a placeholder *references* is reported, because it says where the
credential is expected to come from, which is architecture information. The
default inside a placeholder - `${DB_PASSWORD:fallback}` - is a value, so it
stays out; *that* there is one is reported as `hasDefault = true`, because a
default is the credential in the repository for whoever runs the system
without setting the name, and the detection has to be able to judge it.

## 4. What the LEMMA side does

A fact that no technology model declares as an aspect is dropped from every
generated model, silently and by design. So the aspect comes first - in
`deployment_base.technology`, as an **operation aspect for containers and
infrastructure nodes**, because the fact sits on the node:

```text
aspect ConfiguredCredential for containers, infrastructure {
    string property;
    string kind;
    string valueForm;
    string placeholder;
    string hasDefault;
    string profile;
}
```

Not `<singleval>`: a container ships several credentials, and
`checkAspectUniqueness` of the Operation DSL would make the second one
unrepresentable. `valueSource` stays undeclared, as it does for
`ServerEndpoint`: the reconstruction records an absolute path and a generated
model has to be identical on every machine.

`LemmaOperationGenerator` carries a node's meta-data over as operation aspects
the way the service generator does for a microservice - only what the
deployment technology model declares for the node's join point - and the
operation extractor writes the values (it used to drop every aspect's). In a
generated operation model it reads:

```text
@technology(deploymentBase)
container CustomerCoreContainer
    deployment technology deploymentBase::_deployment.Kubernetes
    with operation environment "openjdk:21-slim-buster"
    deploys CustomerCore::com.lakesidemutual.customercore.CustomerCore {
    aspects {
        deploymentBase::_aspects.ConfiguredCredential(property = "apikey.validkeys", kind = "apiKey", valueForm = "literal");
        deploymentBase::_aspects.ConfiguredCredential(property = "spring.datasource.password", kind = "database", valueForm = "literal");
    }
    default values {
        springApplicationName = "customer-core"
        serverPort = 8110
    }
}
```

`HardcodedSecretsDetector` in `de.fhdo.lemma.servicedsl.smells` then judges the
nodes of the operation model, beside the channel detector judging the service
models and sharing nothing with it but the report and `RootCause`. A run
without an operation model judges no credential and says so:

| `valueForm` | Outcome |
|---|---|
| `literal` | a **finding** |
| `placeholder` | judged clean - what the deployment puts behind the name is the smell one level out |
| `placeholder` with `hasDefault = true` | a **finding**: `${DB_PASSWORD:sa}` is `sa` for whoever does not set the name, so the credential is in the repository under a form that reads as referenced |
| `empty` | **not decidable**: an empty password is a store's default on one system and injected on another |
| no `ConfiguredCredential` on a node | **not looked at**, counted apart |

Three outcomes and a count of what was never looked at, as the channel rule has.
The last row is what keeps the result honest: a node that ships no credential
and a node whose configuration was never read are indistinguishable in the
models, and an infrastructure node is always the second kind.

Findings group by the **store**: `credential:database`, `credential:apiKey`,
`credential:broker`. Moving every database password of a system into a secret
store is one piece of work however many services declare one, and doing it for
the database says nothing about the broker. The limit of that key is the same as
the broker cause's: two unrelated databases group as one cause, because the fact
names the kind of store and not the instance.

## 5. What it measured on Lakeside Mutual

At `622632f`, the unpatched baseline, reconstructed and generated in full:

```text
12 credentials on 5 nodes, every one stated in the repository, over 3 causes

   database   spring.datasource.password   AppContainer, CustomerCoreContainer,
                                           CustomerManagementBackendContainer,
                                           CustomerSelfServiceBackendContainer,
                                           PolicyManagementBackendContainer
   apiKey     apikey.validkeys             AppContainer, CustomerCoreContainer
              apikey.value                 the three other backends
   broker     spring.activemq.password     CustomerSelfServiceBackendContainer,
                                           PolicyManagementBackendContainer

   0 referenced from the environment
   0 not decidable
   3 nodes with no credential fact
```

Twelve rather than the ten properties the configuration files hold, because
the compose file builds the Customer Core twice - `customer-core` and the
NGINX demonstration's `app` - and each container ships the configuration. A
credential is counted once per node that ships it; the causes stay three,
because the cause is the store.

Three things in that result are worth more than the count.

**The sample's own comment agrees with the finding.** All four services carry
this above their API key:

```properties
# API keys should not be hardcoded in a real application but injected by the
# container or managed in a data store. We provide it here for convenience:
apikey.value=…
```

So the smell is not an artefact of the rule; the authors of the system wrote
down that it is one.

**The container with no credential fact is the Risk Management server's, and
that is not clean.** Its service is configured for an authenticated broker -
the `MessageQueue` aspect says `credentialsConfigured = "true"` - and the
credential sits in a `config.json` that the configuration reader does not
read. Counted apart, which is what it is. Had it been reported as clean, the
only service in the system whose credential the reconstruction cannot see
would have been the one the report cleared. The two infrastructure nodes are
counted apart for the same reason: their configuration is their own.

**The negative case is fixture-only.** No service of either sample system states
a credential as a placeholder, exactly as no service of either configures TLS.
So `tests/fixtures/s2s-credentials/` carries the `${DB_PASSWORD}` case, the
empty case, the profile case and the five near-misses, and
`de.fhdo.lemma.servicedsl.smells/test/fixtures/credentials.services` carries
them for the rule.

### Reproducing it

```sh
# 1. The facts, into MongoDB
uv run mrf -r -p Java Spring Communication Docker Protobuf Node -t <LakesideMutual>

# 2. The models, from the database
cd ../lemma/de.fhdo.lemma.reconstruction && tools/reconstruct.sh --target <out>

# 3. Both smells, from the models
cd ../de.fhdo.lemma.servicedsl.smells
tools/detect-smells.sh <out>/service --deployment <out>/operation --report <out>/smells.md
```

## 6. Where its view ends

- **Source code is not scanned.** A password in a `.java` string literal is the
  same smell, and finding it means reading every string literal of the system.
  Configuration is where this system's credentials are.
- **Git history is not read.** A credential removed from `HEAD` but present in
  history is still exposed. That is a repository scanner's job.
- **A placeholder is judged clean even where the deployment supplies a literal.**
  `docker-compose.yml` setting `DB_PASSWORD=sa` is the smell one level out, and
  following it needs the deployment's environment - backlog A5.
- **Only `application*` files are read.** A credential in a `config.json`, a
  Kubernetes manifest or an `env_file` is invisible, which is precisely what
  RiskManagement demonstrates above.
- **Strength is not judged.** `sa` being a weak password is not this smell.
- **`apikey.validkeys` holding three keys is one fact.** One property, one
  finding. Three would need the value split, which is closer to handling the
  value than this reconstruction goes, and the refactoring is the same piece of
  work either way.

## 7. What it cost

| | |
|---|---|
| New MRF code | `mrf/utilities/secrets.py`, `credentials.py`, one method in the plugin |
| New MRF tests | `tests/test_configured_credentials.py`, fixture `s2s-credentials`; 168 → 220 tests |
| New LEMMA code | one aspect in the technology model, `HardcodedSecretsDetector`, one report section, `RootCause.ofCredential` |
| New LEMMA checks | 176 → 207, fixture `credentials.services` |
| Depended on | nothing. Not A5, not A7: one fact carries one property and one source |

Which is what the plan estimated, and the reason this smell was the one to start
with.
