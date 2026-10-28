# Plan: §3.1 Insufficient access control

**Second cheapest, and the one with the best return**: its facts are also the
input to §3.10 *Centralized authorization*, and half the input to §3.8
*Unauthenticated traffic*. One reader, three smells.

## 1. The smell

Ponce et al. §3.1: a microservice does not restrict who may invoke which of its
operations, so any caller that reaches it may do anything it offers. Violates
confidentiality. **25 of the 58 studies** — tied for the second-broadest
coverage in the review.

Suggested refactoring: **Use OAuth 2.0**, a design-pattern implementation. The
paper's point is that access control has to be *enacted and verifiable per
request*, not that a service is behind a firewall.

## 2. What a detection needs

| | |
|---|---|
| Which operations an interface offers | **reconstructed** — `Interface`, `Operation` |
| Whether a rule guards an operation | partly — `@PreAuthorize` is detected |
| Whether a rule guards a *path* rather than an operation | missing. Spring Security configures `/customers/**` in a class, not on a method |
| Which paths are deliberately open | missing. An `AUTH_WHITELIST` is an explicit decision and reads as its opposite if not seen |
| Where the rule is enforced | missing, and it is what §3.10 needs |

Row three is the gap that matters. Lakeside Mutual guards almost nothing with
`@PreAuthorize`; it configures a `SecurityFilterChain` per service. **A detection
built only on the method annotation would report nearly every operation of the
system as unguarded, which is a false positive on a system that does authorize.**

## 3. What MRF reads today

| | |
|---|---|
| `@PreAuthorize` on a method | `sping.py`'s `OPERATION_ANNOTATIONS`, reconstructed as an operation aspect and declared in the technology models as `PreAuthorize<singleval> for operations { string value; }` |
| Everything else | nothing. No security-configuration class is read, no filter chain, no whitelist |

Measured on Lakeside Mutual: `@PreAuthorize` in **3 files**,
`@EnableWebSecurity` in **4**, `permitAll` and `authenticated` in **2 each**. So
the annotation path covers a small minority of the real decisions.

## 4. The facts to reconstruct

Two facts, at two levels, because the system states the rule at two levels.

**On the operation** — extend what exists rather than replace it:

| Field | Values | From |
|---|---|---|
| `expression` | the annotation's own text, verbatim | `@PreAuthorize`, `@Secured`, `@RolesAllowed` |
| `mechanism` | `preAuthorize`, `secured`, `rolesAllowed` | which annotation it came from |
| `valueSource` | the file | the reader |

**On the microservice** — the per-path rules of its security configuration, not
single-valued:

| Field | Values | From |
|---|---|---|
| `pattern` | the path pattern, e.g. `/customers/**` | the `SecurityFilterChain` / `HttpSecurity` chain, or a whitelist constant |
| `access` | `authenticated`, `permitAll`, `denyAll`, `hasRole`, `hasAuthority`, `unresolved` | the terminal call of the chain |
| `role` | the role or authority where the access rule names one | the call's argument |
| `declaredOpen` | `true` where the pattern comes from a whitelist constant rather than a chain call | the reader |
| `valueSource` | the file | the reader |

**`declaredOpen` is the field that keeps this honest.** Lakeside Mutual's
self-service backend lists `/cities/**` in an `AUTH_WHITELIST`; that is a
decision someone made and wrote down, and a detection that cannot tell it from
an unconfigured path reports the same finding for a deliberate choice and an
oversight.

Read by **name**, as `javascript.py` reads a gRPC credential and as A2 reads
`TrustAllStrategy`: `requestMatchers`, `antMatchers`, `authorizeHttpRequests`,
`permitAll`, `authenticated`, `hasRole`, `hasAuthority`, `csrf`, and the
whitelist constant's initialiser. **Not** a dataflow analysis of the chain —
`.and()` chains, variables and helper methods will defeat it, which is exactly
why `unresolved` is in the `access` vocabulary.

## 5. The LEMMA side

`PreAuthorize` already exists. One field is added to it and one aspect is new:

```text
// extended
aspect PreAuthorize<singleval> for operations {
    string value<mandatory>;
    string mechanism;              // new: which annotation stated it
}

// new — one per path rule, so not single-valued
aspect AccessRule for microservices {
    string pattern;
    string access;
    string role;
    string declaredOpen;
}
```

Adding a field to an existing aspect is additive and cannot invalidate a model
that does not set it. `AccessRule` goes beside `ServerEndpoint` in all four
technology models.

## 6. The detection rule

| Input | Outcome |
|---|---|
| an operation whose path matches a rule with `access = authenticated`/`hasRole`/`hasAuthority`, or which carries a `PreAuthorize` | judged clean |
| an operation whose path matches a rule with `access = permitAll` and `declaredOpen = false` | **finding** — open, and nothing says that was intended |
| `access = permitAll` and `declaredOpen = true` | judged clean, **and listed**. A deliberate exception belongs in the report, because the sum of the exceptions is the actual attack surface |
| an operation matching no rule, in a service that declares at least one `AccessRule` | **finding** — the service authorizes, and this operation fell through |
| an operation in a service with no `AccessRule` and no `PreAuthorize` at all | **not decidable**. Either nothing guards it or nothing was read |
| a service with no `AccessRule` facts | **never looked at**, counted separately |

Root cause: `access:<service>`, since the refactoring is one filter chain per
service.

**Pattern matching has to be done in LEMMA, not MRF.** Deciding whether
`/customers/{id}` falls under `/customers/**` is a judgement about which
operations are covered, and ADR-0009 puts judgements on that side. MRF reports
the pattern as written.

## 7. What the corpus offers

| | |
|---|---|
| Positive cases | 4 services with `@EnableWebSecurity`; `@PreAuthorize` in 3 files; `permitAll` and `authenticated` in 2 each |
| The near-miss that matters | `POST /policies` on `policy-management-backend` is reachable **without authentication** — its own configuration says the API is accessible without authentication — while the same service authorizes other paths. A rule that reads only the annotation sees nothing here; a rule that reads the chain reports it |
| The deliberate exception | `GET /cities/{postalCode}` is in the self-service backend's `AUTH_WHITELIST`, measured live as `200 {"cities":["Zürich"]}` without a credential |
| The API-key layer | the three backends check an API key in a filter, not in Spring Security. **This plan does not read it**, and §3.8 is where it belongs |

So the sample tests precision and recall of the chain reader, which is the whole
risk of this plan.

## 8. Cost and dependencies

| | |
|---|---|
| New MRF code | a configuration-class reader in `mrf/plugins/service/spring/` (name-based), `mrf/utilities/security.py` for the names, one new meta-data fact, one extended one |
| New LEMMA code | one new aspect in four technology models, one field added, a detector with path matching, report section, fixtures |
| Depends on | nothing hard. A7 would let one `AccessRule` carry both the chain file and the whitelist file as evidence; without it, the whitelist's own file wins |
| Blocks | **§3.10 entirely**, and half of §3.8 |
| Size | medium. The chain reader is the work; everything else is mechanical |

## 9. Not in this plan

- **Any dataflow.** The reader matches API names in source text. A chain built in
  a helper method or from a loop yields `unresolved`.
- **Method security beyond the three annotations.** `@PostAuthorize`,
  `@PreFilter` and SpEL evaluation are out.
- **Whether a role is the right role.** `hasRole("ADMIN")` guarding a customer
  lookup is a modelling error, not this smell.
- **The API-key filter.** §3.8.
- **OAuth 2.0 or OIDC configuration.** §3.8 and §3.9 both need it; reading it
  once there is better than reading it twice here.

## 10. Open questions

- **Does an `AccessRule` belong on the microservice or on the interface?** The
  filter chain is per service and the patterns cut across interfaces, so the
  microservice is the honest home — but then the detection has to match patterns
  against operation paths, which needs the REST path aspects to be read on the
  LEMMA side. They are. **Recommendation:** microservice.
- Should `csrf().disable()` be reported here? It is a real weakening and it is
  one name away in the same chain. **Recommendation:** reconstruct it as a field
  on a separate fact and leave the smell decision out of this plan, since the
  paper's §3.1 is about who may invoke what.
