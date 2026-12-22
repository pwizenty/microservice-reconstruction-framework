# Where authorization is enforced, the facts

What MRF reconstructs for security smell **§3.10 Centralized authorization**
(Ponce et al. 2022), why it reads what it reads, and what it measured on
Lakeside Mutual. The LEMMA half - the rule over the system, the warning and
the repair - follows in that repository; this document is the MRF half, as
`unauthenticated-traffic.md` is for §3.8, whose fact this one extends.

> Ponce, Soldani, Astudillo, Brogi: Smells and refactorings for microservices
> security. *JSS* 192 (2022) 111393, **§3.10 Centralized authorization**:
> *"the microservice-based application only handles authorization centrally,
> typically at the edge, while it does not enact any fine-grained
> authorization control at the microservices-level."* Suggested refactoring:
> **Use Decentralized Authorization** - token-based authorization enforced by
> each microservice, with a dedicated authorization server as the issuer.

The plan this implements is `smells/3-10-centralized-authorization.md`. The
plan read the smell as the *decision* being taken in one place and proposed
counting services that ask an authority; the paper's definition, checked
against its own text and against OWASP's microservices guidance, is
narrower and different: authorization enforced **only at the edge**, with
the services behind it checking nothing themselves and trusting the gateway
on its identity alone - the confused deputy. Central issuing and central
policy management are part of the cure, not the smell. Where this document
differs from the plan, that is why.

## 1. What decides the smell

Two facts, one per side of the gateway:

| Side | Says | Reconstructed before this | Now |
|---|---|---|---|
| the edge | the gateway or reverse proxy decides about a request before it forwards it | `NodeRole` (§3.2) said which node is the edge, nothing said what it checks | `EdgeAuthorization` on every edge node: `enforced`, `none`, `unresolved` |
| each service | the service checks the request itself | `RequestAuthentication` (§3.8): `mechanism`, `none` for a chain that checks nothing | unchanged, plus `enforcement` and `authorityProperty` as information |

**Where the smell is decided**: in LEMMA, over both models (ADR-0009). The
edge enforces and a service behind it checks nothing: that service trusts
the gateway alone, and the system has the smell. The edge enforces and
every service checks too: defence in depth, clean. No edge enforcement:
whatever the services do not check is §3.8's and §3.1's finding, not this
one. An edge whose configuration the repository does not hold: not
decidable.

## 2. What MRF reads

### The edge half: `EdgeAuthorization`

`mrf/plugins/operation/docker/edge.py`, from the Docker plugin, on every
Compose service whose `NodeRole` is `gateway` or `reverseProxy`, so a run
with `-p Docker` carries it. The names are in `mrf/utilities/exposure.py`.

The files the edge reaches are read as text, by name: the configuration
files mounted through `volumes:` (a file, or every `.conf`, `.properties`,
`.yml` below a mounted directory) and the ones below the build context.

| Key | Values | From |
|---|---|---|
| `authorization` | `enforced` · `none` · `unresolved` | a directive that makes the edge decide before it forwards; a configuration read with none; no configuration in the repository |
| `mechanism` | `authRequest` · `basic` · `jwt` · `lua` · `oidc` · `oauth2`, comma-separated | nginx `auth_request`, `auth_basic`, `auth_jwt`, `access_by_lua`, `oidc`; a Spring Cloud Gateway (`spring.cloud.gateway` in its properties) with `spring.security.oauth2`, `TokenRelay`, `SecurityWebFilterChain` or `oauth2ResourceServer` |
| `valueSource` | the configuration file; the Compose file where none was found | |

**`unresolved` is the honest answer for an image-only gateway.** A Traefik
or Kong container configured through labels, a mounted volume from outside
the repository, a gateway whose rules live in a database: the file that
would say is not there to read, and the rule withholds the verdict rather
than counting the edge as checking nothing.

### The service half: two keys on `RequestAuthentication`

Read by §3.8's reader (`mrf/plugins/service/spring/authentication.py`) and
kept as information, not as the verdict:

| Key | Values | From |
|---|---|---|
| `enforcement` | `local` · `delegated` · `unresolved`; absent on a check of mechanism `none` | a resource server with `opaqueToken`, `introspectionUri(...)` or Spring's `opaquetoken.introspection-uri` property delegates; with `jwt`, `issuerUri(...)`, `jwkSetUri(...)` or the `jwt.*` properties decides locally; a filter class holding an HTTP client delegates, any other named filter decides locally; `httpBasic`, `formLogin`, `x509` decide locally |
| `authorityProperty` | the property naming the issuer, key set or introspection endpoint, **by name only** | the builder's placeholder, else Spring's own property, else the filter's placeholder whose name says *uri*, *url*, *introspect*, *issuer*, *authority* or *endpoint* |

A service that introspects a token at an authority still enforces at the
service level; the paper's smell is not about that. The keys stay because
they answer the question a reviewer asks next - *where* does this service's
check decide, and whom does it depend on - and because the plan's bottleneck
reading of §3.10 is not wrong about the dependency, only about what the
smell is.

### What it deliberately does not do

- **No nginx grammar.** A directive in a comment counts; a directive behind
  an `include` of a file outside the repository does not. Stated as the
  limit of a text reader.
- **No labels, no database.** A gateway configured through container labels
  or a management API is `unresolved`.
- **No judgement.** `enforced` is not *centralized*; an edge that checks is
  defence in depth until the services behind it are read.
- **No dataflow in the service half**, as §3.8 states.

## 3. What it measured on Lakeside Mutual

At `622632f`, with all six plugins, from the sources alone:

```text
1 edge node of 11                 Proxy, reverseProxy, the NGINX load-balancing demonstration of the Customer Core
  EdgeAuthorization               none - customer-core/nginx-loadbalancing/nginx/nginx.conf proxies and checks nothing

4 services with a RequestAuthentication
  CustomerCore          apiKey        local    checks itself
  CustomerSelfService   bearerToken   local    checks itself
  CustomerManagement    none          -        checks nothing
  PolicyManagement      none          -        checks nothing
  RiskManagement        no fact       -        Node
```

**No authorization is enforced at the edge**, so by the paper's definition
the smell is not there to find: the two services that check nothing are
not trusting a gateway, they are open, which §3.8 and §3.1 report. After
§3.2's gateway proposal (`validation/2026-12-17-public-exposure/`) the same
holds - the generated nginx gateway forwards and checks nothing - and
*that* is the system on which this smell would appear the moment someone
put the API-key check into the gateway instead of the services.

**The positive case is fixture-only.** `tests/fixtures/edge-authorization`
holds an edge with `auth_request`, one that forwards everything, and one
with no configuration; `tests/fixtures/centralized-authorization` holds the
service-side shapes.

### Reproducing it

```sh
cd <mrf> && uv run mrf -r -p Java Spring Communication Docker Protobuf Node -t <LakesideMutual at 622632f>
# then in mongosh, database mrf:
db.operation.find({"data.name": "EdgeAuthorization"}, {name: 1, "data.values": 1})
db.microservice.find({"data.name": "RequestAuthentication"}, {name: 1, "data.values": 1})
```

## 4. The LEMMA half

Built on LEMMA's `feat/centralized-authorization`: `EdgeAuthorization` as
an operation aspect, one rule `AuthorizationVerdict` over the edge nodes of
the operation model and the services of the service models, one cause
`authorization:system`, a warning on the edge node's `EdgeAuthorization`
aspect in the `.operation` editor, and the resolution path. **A generated
proposal is not measured**: the clean end-to-end run on Lakeside Mutual
(`../validation/2026-12-21-centralized-authorization/`) ends at the
detection with *no edge enforces authorization*, the proposer reports
*nothing to resolve*, and the fixtures are models, not a system that runs.
Measuring one needs a runnable fixture system with a gateway that
authorizes and services that do not, which the backlog lists as one shared
item with §3.9 and §3.8's OpenID Connect case.

**Open, to return to (2026-12-22).** §3.10 is not finished: the rule has judged only a system that does not have the smell, and no generated proposal has been measured. It is done when the positive path has run end to end on the runnable fixture system (backlog A'': a gateway that authorizes in front of services that do not) and a measured proposal is recorded in `../validation/`.

## 5. Where its view ends

- **Compose only.** A Kubernetes ingress with an auth annotation says the
  same thing in another file; A4.
- **The configuration file is the evidence.** A directive the repository
  does not hold is not seen; a gateway from an image alone is `unresolved`.
- **The service half is Spring only**, as §3.8 states.
- **One evidence per fact.** A7.

## 6. What it cost

| | |
|---|---|
| New code | `mrf/plugins/operation/docker/edge.py` (the edge reader); two keys and three tables for the service half in `mrf/utilities/authentication.py` and two functions in `authentication.py` |
| Changed | `docker_plugin.py`: one call per edge node; `spring_plugin.py`: the module's property names handed to the §3.8 reader |
| Fixture | `tests/fixtures/edge-authorization` (three edges), `tests/fixtures/centralized-authorization` (three service shapes); `docker-minimal` and `exposure` gain `EdgeAuthorization` on their edge nodes, `request-authentication` and `access-control` gain `enforcement` |
| Tests | 17 in `tests/test_edge_authorization.py`, 13 in `tests/test_request_authentication.py` |
| Not needed | an ADR: no dependency, persistence, plugin API or model changes |
