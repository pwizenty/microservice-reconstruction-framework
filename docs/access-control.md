# Access control, the facts

What MRF reconstructs for security smell **§3.1 Insufficient access control**
(Ponce et al. 2022), why it reads what it reads, and what it measured on
Lakeside Mutual. The LEMMA half - the aspects, the rule, the warning and the
repair - follows in that repository; this document is the MRF half, as
`hardcoded-secrets.md` §3 is for §3.6.

> Ponce, Soldani, Astudillo, Brogi: Smells and refactorings for microservices
> security. *JSS* 192 (2022) 111393, **§3.1 Insufficient access control**.
> Suggested refactoring: **Use OAuth 2.0**.

The plan this implements is `smells/3-1-insufficient-access-control.md`. Where
the implementation differs from it, the difference is stated here.

## 1. What decides the smell

A microservice that does not restrict who may invoke which of its operations.
Spring states the restriction at two levels:

| Level | Written as | Reconstructed before this | Now |
|---|---|---|---|
| per operation | `@PreAuthorize`, `@Secured`, `@RolesAllowed` on the method | `@PreAuthorize` only, as the operation aspect `PreAuthorize` | all three, under the one aspect, with `mechanism` naming which |
| per path | `authorizeHttpRequests(...)` in the `SecurityFilterChain` the service builds | nothing | one `AccessRule` fact per pattern, and one `SecurityFilterChain` fact per chain |

The second row is the one that matters. Lakeside Mutual guards eight
operations with `@PreAuthorize` and nearly everything else through the chain,
so a detection built on the annotation alone reports a system that does
authorize as one that does not - a false positive on almost every operation
of the only system whose positive case is real.

**Where the smell is decided**: in LEMMA, over these facts (ADR-0009). Whether
`/customers/{id}` falls under `/customers/**` is a judgement about which
operations a rule covers; the reader reports the pattern as written.

## 2. What MRF reads

`mrf/plugins/service/spring/security.py`, from the Spring plugin, so a run
with `-p Java Spring` carries the facts. The names are in
`mrf/utilities/security.py`.

**Read by name, from the source text.** The chain is a builder call; a Java
parse tree represents it as nested method invocations with no cheaper shape
than the text, and the Node reader (`javascript.py`) had already shown that
an API name is evidence enough. The reader finds `authorizeHttpRequests(` or
`authorizeRequests(`, takes the statement it belongs to - a lambda keeps the
rules inside the call, the legacy chain continues behind it, the statement's
end covers both - and inside it reads every *matcher* followed by its
*terminal*:

| Matcher | Yields |
|---|---|
| `requestMatchers("/a/**", "/b/**")`, `antMatchers`, `mvcMatchers`, `regexMatchers` | one rule per string literal |
| `requestMatchers(HttpMethod.OPTIONS, "/**")` | the rule carries `method = OPTIONS` |
| `requestMatchers(AUTH_WHITELIST)` | one rule per literal the constant is initialised with, each `declaredOpen = true` |
| `anyRequest()` | one rule under the pattern `anyRequest` - its own name, because it is not the same matcher as `/**` |
| `requestMatchers(publicPaths())`, a constant initialised from a call | one rule under the text as written, `access = unresolved` |

| Terminal | `access` |
|---|---|
| `permitAll()` | `permitAll` |
| `authenticated()`, `fullyAuthenticated()` | `authenticated` |
| `denyAll()` | `denyAll` |
| `hasRole("A")`, `hasAnyRole("A", "B")` | `hasRole`, with `role = A` or `A,B` |
| `hasAuthority`, `hasAnyAuthority` | `hasAuthority`, likewise |
| `access(...)`, `hasIpAddress(...)`, `anonymous()`, `rememberMe()`, `not()`, nothing | `unresolved` |

**`declaredOpen` is the field that keeps this honest.** Lakeside Mutual's
self-service backend lists `/cities/**` in an `AUTH_WHITELIST`; that is a
decision someone made and wrote down, and a detection that cannot tell it
from an unconfigured path reports the same finding for a deliberate choice
and an oversight. A name-based reader cannot know *why* a constant exists,
so the criterion is the one it can see: the pattern came from a named
constant of the class rather than from an inline literal.

**The chain fact.** One `SecurityFilterChain` entry per configuration class,
because a chain that declares no rule is a fact of its own: in Spring
Security 6 it means every request is permitted, and that is not the same as
a service whose configuration was never read.

| Key | Values | Says |
|---|---|---|
| `authorization` | `configured` · `none` · `unresolved` | rules were read · the chain opens no authorize block at all · it opens one the reader could not read (`authorizeHttpRequests(this::rules)`) |
| `csrfDisabled` | `true` · `false` | `csrf(AbstractHttpConfigurer::disable)`, `csrf(c -> c.disable())` or `csrf().disable()` is in the chain. The plan's §11 asked whether this belongs in the smell; it is reconstructed as a field and the smell decision leaves it alone |
| `methodSecurity` | `true` · `false` | `@EnableMethodSecurity` or `@EnableGlobalMethodSecurity` is on the class. Without one a `@PreAuthorize` is a comment, so the LEMMA side needs this before it counts the annotation |
| `valueSource` | the file | |

A class is a security configuration by any of three signs: `@EnableWebSecurity`,
a bean method returning `SecurityFilterChain`, or `extends
WebSecurityConfigurerAdapter`. It belongs to the microservice whose package
it shares, as a controller does; one that no reconstructed microservice
claims is logged and dropped rather than attached to a guess.

**The method-security annotation.** `@Secured` and `@RolesAllowed` join
`@PreAuthorize` under the one aspect, each with `mechanism = preAuthorize |
secured | rolesAllowed`. `@Secured({"ROLE_A", "ROLE_B"})` writes its roles as
an array, which the literal reader of the other annotations does not open;
here the array is joined with a comma, because the roles are the value.

### What it deliberately does not do

- **No dataflow.** A chain built in a helper method, a matcher fed from a
  call, a constant initialised from elsewhere: `unresolved`. The three test
  classes of `tests/test_access_rules.py` under *what cannot be read* assert
  that none of them is reported as open and none as guarded.
- **No CORS, no filters, no session policy.** They sit in the same statement
  as the rules; `registerCorsConfiguration("/customers*", …)` is not a rule
  and the test asserts it. The API-key filter of the three backends is §3.8's.
- **No `@PostAuthorize`, `@PreFilter`, no SpEL evaluation.** The expression
  of a `@PreAuthorize` is carried as text; what it means is not decided.
- **No judgement.** No fact is named `insecure`, nothing carries a severity.

## 3. What it measured on Lakeside Mutual

At `622632f`, with `-p Java Spring`, from the sources alone:

```text
4 configuration classes, one per Spring backend       4 SecurityFilterChain facts
                                                       25 AccessRule facts
CustomerCore          configured   11 rules   10 whitelisted permitAll, anyRequest authenticated
CustomerSelfService   configured   14 rules   OPTIONS /** permitAll, 12 whitelisted permitAll,
                                              anyRequest authenticated
CustomerManagement    none          0 rules   the chain authorizes nothing
PolicyManagement      none          0 rules   the chain authorizes nothing
RiskManagement        no fact                 a Node service; this reader is Spring's

csrfDisabled = true on all four, methodSecurity = true on all four
0 unresolved rules
37 operations, 8 with a method-security annotation - all eight @PreAuthorize("isAuthenticated()")
                                                      in CustomerSelfService
```

**The two chains that authorize nothing are the finding the plan predicted.**
Their own comment says it: *"In this case, the API is accessible without
authentication."* `POST /policies` on the policy-management backend is
reachable by anyone who reaches the port, which is what §3.8's probe measured
live; the fact that will let the detection say so is `authorization = none`
on a service with twelve operations.

**The deliberate exception the plan named is there**: `/cities` and
`/cities/**` are two of the self-service backend's twelve whitelisted
patterns, each `declaredOpen = true`, and `GET /cities/{postalCode}` was
measured live as `200` without a credential. A detection that reports it has
to list it as a declared exception, not as a finding.

**The annotation path covers eight of thirty-seven operations.** That is the
number the plan's warning was about: a detection on the annotation alone
would report twenty-nine operations of a system that authorizes through its
chains, and six of CustomerCore's seven are behind `anyRequest().authenticated()`.

**Twenty-two of twenty-five rules are whitelist entries**, which is to say
most of what the chains state is the attack surface the system admits to:
Swagger, actuator, the H2 console, the web-services endpoint, and for the
self-service backend its own public API. Whether that list is right is a
review question; the reconstruction makes it a list.

### Reproducing it

```sh
cd <mrf> && uv run mrf -r -p Java Spring -t <LakesideMutual at 622632f>
# then in mongosh, database mrf:
db.microservice.find({"data.name": "AccessRule"}, {name: 1, "data.values.pattern": 1})
```

Or without a database, as `tests/test_access_rules.py` does for the fixture:
`ReconstructionHandler(files, [PluginType.JAVA, PluginType.SPRING]).reconstruct_start()`
and read `reconstructed_service[*].data`.

## 4. The LEMMA half, measured

On the models generated from the run above (LEMMA `feat/access-control`,
all six plugins, the operation model beside the service models):

```text
Operations anyone may invoke       18   CustomerManagement 6, PolicyManagement 12 - the two chains with authorization = none
Operations judged guarded          15   CustomerCore 7 behind anyRequest().authenticated(), CustomerSelfService 8 by @PreAuthorize
Operations open on purpose          4   CustomerSelfService's whitelist: /customers, /cities, /insurance-quote-requests, /auth
Operations not decidable            0
Services with no access-control fact 1  RiskManagement, Node
§3.7 findings 11 and §3.6 credentials 12, unchanged
```

Two causes, `access:CustomerManagement` and `access:PolicyManagement`. The
declared exceptions include `GET /cities/{postalCode}`, measured live as
`200` without a credential; the findings include `POST /policies`, measured
live as reachable without one. The two measurements the plan named are the
two the detection now explains.

The resolution, measured: two generated proposals through the LEMMA
quickfix path, 18 → 6 → 0, both REPAIR COMPLETE on six gates, at the price
of two §3.6 findings the patches introduce. The protocol and every artefact
are the validation package `validation/2026-12-16-access-control/`.

## 5. Where its view ends

- **Spring only.** RiskManagement is Node and Express; whether its router
  guards anything is a reader this does not have. Counted apart in LEMMA.
- **One evidence per fact.** A rule read from a constant names the class
  file, not the constant; A7 in the backlog would let it name both.
- **A path pattern is text.** `/customers/**` is reported as written; matching
  it against `GET /customers/{id}` is the LEMMA side's work and the plan's §6.
- **A filter is not read.** CustomerCore's API-key filter is what actually
  authenticates its callers; `anyRequest().authenticated()` is what the chain
  says. The two agree here, and §3.8 is where the filter is read.

## 6. What it cost

| | |
|---|---|
| New code | `mrf/plugins/service/spring/security.py` (reader), `mrf/utilities/security.py` (names), `mrf/utilities/source_text.py` (the call splitter, moved out of the Node reader) |
| Changed | `spring_plugin.py`: one method and one branch; `sping.py`: two annotation names |
| Fixture | `tests/fixtures/access-control`: four services, four shapes of chain |
| Tests | `tests/test_access_rules.py`, 30 tests; `rest-technology` gains `mechanism` on its one `PreAuthorize` |
| Not needed | an ADR: no dependency, persistence, plugin API or model changes |
