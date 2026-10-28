# Plan: §3.6 Hardcoded secrets

**Cheapest of the ten, and the only one whose positive case the corpus already
holds.** The reader that would supply the facts is already written; what is
missing is a classifier, two aspects and a rule.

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

## 9. Not in this plan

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

## 10. Open questions

- **Does `apikey.validkeys` holding three keys become one fact or three?** One
  property, one fact, is the cheaper answer and loses the count. Three facts
  need the value split, which is close to handling the value.
- Should a property found only under a non-default profile be a finding at all?
  A credential in `application-test.properties` is in the repository, but it may
  guard nothing. **Recommendation:** report it, with `profile` set, and let the
  reader decide — the alternative is a rule that silently ignores the file where
  most literal credentials live.
