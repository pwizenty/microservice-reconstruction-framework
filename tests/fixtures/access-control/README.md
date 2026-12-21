# Fixture: access-control

## Origin and licence
Hand-written for this test suite, not taken from any external system. No
third-party licence applies. The shapes are the ones Lakeside Mutual's four
`WebSecurityConfiguration` classes use - a whitelist constant, a
method-limited matcher, `anyRequest().authenticated()` last, CSRF switched
off, and a chain that declares no authorization at all - without copying any
of its code.

Compared by `tests/test_golden.py` against `expected.json`, which the Spring
and the Java plugin produce on their own: the facts live on the microservice
and its operations, so no compose file is needed.

## What it exercises

Smell §3.1 of Ponce et al. (2022), *Insufficient access control*: whether a
service restricts who may invoke which of its operations. Spring states that
at two levels, and the fixture has a service per shape of the chain.

| Service | Exercises |
|---|---|
| `guarded` | the full chain, lambda style. `requestMatchers(HttpMethod.OPTIONS, "/**")` becomes a rule with `method`; the four patterns of `AUTH_WHITELIST` become four rules with `declaredOpen = true`; `hasRole("ADMIN")` carries its role, `hasAnyAuthority("REPORT_READ", "EXPORT_READ")` over two patterns carries both on each; `anyRequest().authenticated()` is reported under the pattern `anyRequest`. `csrf(AbstractHttpConfigurer::disable)` and `@EnableMethodSecurity` go onto the chain fact |
| `guarded`'s controller | the three method-security annotations under one aspect: `@PreAuthorize("hasRole('ADMIN')")`, `@Secured({"ROLE_ADMIN", "ROLE_OPS"})` - an array, joined - and `@RolesAllowed("ADMIN")`, each with its `mechanism`. The fourth operation carries none |
| `guarded`'s precision | `registerCorsConfiguration("/customers*", …)` and `addFilter(filter)` are in the same class and are **not** rules |
| `open` | a chain with no `authorizeHttpRequests` at all: `authorization = none`, no rule. This is the shape of two of Lakeside Mutual's backends, and it is not the same as a service whose configuration was never read |
| `helper` | what the reader cannot read: `requestMatchers(publicPaths())` and `anyRequest().access(…)`. Both rules are reported with `access = unresolved`, never as open or guarded. No `@EnableWebSecurity`: the bean's return type is what makes the class a configuration, and `methodSecurity = false` |
| `legacy` | the configuration before Spring Security 5.7: `extends WebSecurityConfigurerAdapter`, `authorizeRequests()` without a lambda, `antMatchers`, a single-valued constant (`HEALTH`), `csrf().disable()` at the end of the same statement, `@EnableGlobalMethodSecurity` |

## What it also carries, for §3.8

Every chain here is also read for what it checks on a request
(`RequestAuthentication`, smell §3.8): `guarded` registers `ApiKeyFilter`
inline and reads as `apiKey`; `open`, `helper` and `legacy` register no
filter and read as `mechanism = none`, which is the fact that tells a chain
that states no check from a service whose configuration was never read. The
fixture `request-authentication` exercises the shapes of that reader.

## What it asserts by absence

No rule for a CORS registration, no rule for a filter, and no service with
rules it does not state: `open` carries one `SecurityFilterChain` entry and
nothing else.

Paths in `expected.json` are relative to this fixture directory.
