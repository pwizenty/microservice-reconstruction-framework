# Request authentication, the facts

What MRF reconstructs for security smell **§3.8 Unauthenticated traffic**
(Ponce et al. 2022), why it reads what it reads, and what it measured on
Lakeside Mutual. The LEMMA half - the aspects, the rule, the warning and the
repair - follows in that repository; this document is the MRF half, as
`access-control.md` is for §3.1 and `exposure.md` for §3.2.

> Ponce, Soldani, Astudillo, Brogi: Smells and refactorings for microservices
> security. *JSS* 192 (2022) 111393, **§3.8 Unauthenticated traffic**.
> Suggested refactorings: **Use Mutual TLS** and **Use OpenID Connect**, and
> §3 of the paper says both apply.

The plan this implements is `smells/3-8-unauthenticated-traffic.md`. Where
the implementation differs from it, the difference is stated here.

## 1. What decides the smell

A microservice accepts a request without establishing who sent it, from
outside the application or from another of its microservices. The paper
names two refactorings and insists on both, so the smell has two halves and
a system is clean only with both:

| Half | Says | Reconstructed before this | Now |
|---|---|---|---|
| the transport authenticates the caller | the connector demands a client certificate | `ServerEndpoint.clientAuth`, `GrpcServer.clientAuth` (§3.7) | unchanged |
| the application authenticates the request | a filter or a mechanism of the chain reads a credential from every request | nothing | one `RequestAuthentication` per check, and one saying `none` |
| the caller sends a credential | an interceptor writes it into a header of every outgoing request | nothing | one `CallCredential` per interceptor |

§3.1 reads the same chain for *who may invoke what* and this reader for *who
is asking*. They are different facts: Lakeside Mutual's two unguarded
backends have a chain with no authorization rule **and** no filter, and the
two facts say so separately; its Customer Core has `anyRequest().authenticated()`
**and** an API-key filter, and the first is a comment without the second.

**Where the smell is decided**: in LEMMA, over these facts and over
`clientAuth` of the service's connectors (ADR-0009). An API key over a
plaintext channel and mutual TLS without any request check are both still
the smell by the paper's reading, and both are judgements the rule makes
over facts that say only what the sources write.

## 2. What MRF reads

`mrf/plugins/service/spring/authentication.py`, from the Spring plugin, so a
run with `-p Java Spring` carries the facts. The names are in
`mrf/utilities/authentication.py`. Everything is read **by name from the
source text**, as `security.py` reads the authorization rules of the same
chain, and attached to the microservice whose package the class shares.

**The callee half, `RequestAuthentication`.** For every security
configuration class (the three signs `security.py` already uses), the
registering calls `addFilter`, `addFilterBefore`, `addFilterAfter` and
`addFilterAt` are found in the text and their first argument is resolved to
a class within the configuration: constructed inline, held in a local or
field, or returned by a bean method of the class. The chain's own mechanisms
count as checks too: `httpBasic`, `oauth2ResourceServer`, `x509`,
`formLogin`, unless the argument switches them off.

| Key | Values | From |
|---|---|---|
| `mechanism` | `apiKey` · `bearerToken` · `basic` · `oidc` · `mutualTls` · `session` · `none` · `unresolved` | the filter class's name, then the names of the properties the filter itself reads or is constructed with; the chain call for a chain mechanism |
| `filter` | the class as the chain names it | where the check is a filter |
| `headerProperty` | the property naming the header | the `${...}` placeholders of the filter class and the configuration class, the first with *header* in its name |
| `keySetProperty` | the property holding the accepted set, **by name only** | the first other placeholder that §3.6's `is_credential` accepts |
| `scope` | `allRequests` · `pathPattern` · `unresolved` | whether the chain is limited by `securityMatcher` or one of the matcher-restriction calls |
| `pattern` | the paths, comma-separated | where `scope = pathPattern` |
| `enforcement`, `authorityProperty` | where the check decides and whom it asks | §3.10's keys, `centralized-authorization.md` |
| `valueSource` | the configuration class | |

**`mechanism = none` is the fact the plan did not have.** A configuration
class whose chain registers no filter and enables no mechanism yields one
entry saying so. The plan's rule read *no fact* as *never looked at*, which
on Lakeside Mutual would have left exactly the two unguarded backends
invisible: their chains were read and state no check, and that is the smell,
not an absence of evidence. §3.2's `NodeExposure` taught the same lesson.

**The caller half, `CallCredential`.** For every class implementing
`ClientHttpRequestInterceptor` (RestTemplate), Feign's `RequestInterceptor`
or `ExchangeFilterFunction` (WebClient), the header writes `set`, `add`,
`header`, `setBearerAuth` and `setBasicAuth` are read. A write counts where
its header is a literal, a constant of `HttpHeaders`, or a field read from a
property whose name says *header*, and its value references a configured
property or starts with a scheme.

| Key | Values | From |
|---|---|---|
| `credentialKind` | `apiKey` · `bearerToken` · `basic` · `unresolved` | the name of the property the value is taken from, else the scheme the value starts with, else the helper (`setBasicAuth`, `setBearerAuth`) |
| `header` | the header name | where written as a literal or a constant |
| `headerProperty` | the property naming the header | where read from a field |
| `credentialProperty` | the property the credential is taken from, **by name only** | the `@Value` field the value expression references |
| `valueSource` | the interceptor class | |

**No credential value is ever reconstructed.** `apikey.validkeys` and
`apikey.value` appear by name; a literal in the interceptor is reported as
its kind and nothing else, and `tests/test_request_authentication.py`
asserts that the literal is not in the fact.

### What it deliberately does not do

- **No dataflow.** A filter from a helper, a matcher fed from a call, a header
  set from an expression the reader cannot follow: `unresolved`, never a
  check and never none.
- **Nothing of what a filter does inside.** Whether `ApiKeyAuthFilter`
  compares against the right set, whether the token's signature is checked:
  a name in the sources is the evidence, and §10 of the plan says so.
- **No `FilterRegistrationBean`.** A filter registered outside the security
  chain is a servlet filter, not a Spring Security one; stated as a limit.
- **No service without a security configuration class.** A Spring service
  with `spring-boot-starter-security` on the classpath and no configuration
  gets Spring's default basic authentication; one without the starter gets
  nothing. The sources alone do not tell the two apart, so the reader says
  nothing and the LEMMA side counts the service as *not looked at*.
- **No judgement.** No fact is named insecure, nothing carries a severity,
  and `none` is a description of the chain.

## 3. What it measured on Lakeside Mutual

At `622632f`, with all six plugins, from the sources alone:

```text
4 services with a security configuration, 4 RequestAuthentication, 4 CallCredential

CustomerCore          apiKey        APIKeyAuthFilter, apikey.header, apikey.validkeys, allRequests
CustomerSelfService   bearerToken   AuthenticationTokenFilter, token.header, no key set (the key is built in code), allRequests
CustomerManagement    none          the chain registers nothing - "the API is accessible without authentication"
PolicyManagement      none          the same
RiskManagement        no fact       Node, no Spring Security configuration

callers   CustomerManagement  apiKey x2 (RestTemplate HeaderRequestInterceptor, Feign APIKeyRequestInterceptor), apikey.header, apikey.value
          PolicyManagement    apiKey (RestTemplate)
          CustomerSelfService apiKey (RestTemplate)
```

**Two of four Spring backends check nothing**, which is the finding the plan
predicted for `POST /policies`, measured live as `200` without a credential
during the §3.7 work. **The plan's §7 misstated the corpus**: it says all
three backends check an API key in a filter; only the Customer Core does,
the Self-Service backend checks its own users' token, and the two others
are callers that send a key and callees that demand none. The caller half is
complete - every service that calls the Customer Core sends what it demands
- so no mismatch is expected on this system.

### Reproducing it

```sh
cd <mrf> && uv run mrf -r -p Java Spring Communication Docker Protobuf Node -t <LakesideMutual at 622632f>
# then in mongosh, database mrf:
db.microservice.find({"data.name": {$in: ["RequestAuthentication", "CallCredential"]}}, {name: 1, "data.values": 1})
```

Or without a database, as `tests/test_request_authentication.py` does for
the fixture: `reconstruct_pipeline(fixture)["microservices"]` and read each
service's `data`.

## 4. The LEMMA half, measured

On the models generated from the run above (LEMMA `feat/unauthenticated-traffic`):

```text
Services accepting unauthenticated requests                     3
  a request check over an unauthenticated transport             1   CustomerCore: an API key over plaintext, called by three services - the transport half, §3.7's endpoint:CustomerCore
  called by no other service and checking nothing               2   CustomerManagement, PolicyManagement
  mutual TLS but no request check                               0
Services judged authenticated                                   1   CustomerSelfService, a user token on a service no service calls
Not decidable / no fact                                         0 / 1   RiskManagement, Node
Callers not sending what the callee demands                     0   the three callers of the Core all send its key
§3.7 11, §3.6 12, §3.1 18, §3.2 6, unchanged
```

**The rule departs from the plan in its first column.** The plan required
both halves of every service. The paper assigns mutual TLS to the traffic
between microservices and OpenID Connect to the user context, so a service
no reconstructed microservice calls is judged on the request half alone:
its clients are browsers and command lines, which hold no client
certificate. Without that, the two frontend-facing backends would have
demanded mutual TLS of a browser.

**Two generated proposals**, both from `622632f`, both for
`authentication:PolicyManagement`, both the system's own API-key filter
copied into the service with the accepted set from the environment: 3 → 2,
and §3.1's 18 open operations → 6 on the way, with §3.6 staying at 12 -
where §3.1's own proposal for the same service had paid with a literal key.
The first passed every gate under a stack whose accepted set was empty, so
a filter refusing everyone would have passed too; the probe now sets the
declared variables to a throwaway key and demands an answer with it. The
first proposal fails that probe for declaring no variable; the second
declares them and passes both directions. Records, reports, models, driver
and what is not established: `../validation/2026-12-21-unauthenticated-traffic/`.

## 5. Where its view ends

- **Spring only.** A Node service's Express middleware says the same thing in
  another language; the Node plugin reads the transport (`clientAuth` on
  `GrpcServer`) and nothing above it.
- **A name is the evidence.** `AuditFilter` reads as `unresolved`, and a
  filter called `ApiKeyAuthFilter` that checks nothing reads as a check.
- **The configuration class is the unit.** Two filters in one class share
  its properties; the reader names the first header and the first key set
  it sees for each, and says so in the fixture's README.
- **One evidence per fact.** A7.

## 6. What it cost

| | |
|---|---|
| New code | `mrf/plugins/service/spring/authentication.py` (reader), `mrf/utilities/authentication.py` (names) |
| Changed | `spring_plugin.py`: one method and the lookup of a class's source by name |
| Fixture | `tests/fixtures/request-authentication`: six services, one per shape; `access-control` gains one `RequestAuthentication` per service |
| Tests | `tests/test_request_authentication.py`, 43 tests |
| Not needed | an ADR: no dependency, persistence, plugin API or model changes |
