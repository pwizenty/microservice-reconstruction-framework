# Plan: §3.10 Centralized authorization

**Rides on §3.1's facts.** It needs one additional fact and a counting rule, and
it is the only smell in this folder whose subject is the *system* rather than a
service or a channel.

## 1. The smell

Ponce et al. §3.10: authorization decisions are taken in one central component,
so every service depends on it and a compromise of it compromises all of them.
Violates authenticity. **19 of the 58 studies.**

Suggested refactoring: **Use Decentralized Authorization** — each microservice
decides for itself, typically by verifying a token it was handed rather than
asking a central service whether the caller may proceed.

**The smell is the inverse of most of this folder.** Elsewhere, more
configuration is better. Here, a system where exactly one component authorizes
is the smell, and a system where every service does is clean.

## 2. What a detection needs

| | |
|---|---|
| Where authorization is enforced, per service | §3.1's `AccessRule` and `PreAuthorize` |
| **How** it is enforced: locally, or by calling another service | missing, and it is the whole smell |
| Which service, if any, is the authorization authority | derivable from the row above |
| How many services enforce locally | counting |

Row two is the distinction §3.1 deliberately does not draw. `authenticated` in a
filter chain says *that* a caller must be authenticated; it does not say whether
the service verifies a signature itself or asks a central service.

## 3. What MRF reads today

Nothing for this. §3.1 is not built yet either, so this plan is **blocked on
§3.1** and should not be started before it.

What already exists and helps: `ServiceCall` and `ServiceCallEndpoint` give
every outgoing call of a service, so a call to an authorization service is
visible as a call — the missing part is recognising it *as* one.

## 4. The facts to reconstruct

One field added to §3.1's `AccessRule`, and one new fact.

**Added to `AccessRule`:**

| Field | Values | From |
|---|---|---|
| `enforcement` | `local`, `delegated`, `unresolved` | which mechanism the chain uses |

`local` where the service verifies by itself — a JWT decoder, a signature key, an
API-key comparison against its own configured set. `delegated` where the chain
calls out — an introspection endpoint, a remote proxy, a `RestTemplate` inside a
filter.

**New, on the microservice**, where a token is verified locally:

| Field | Values | From |
|---|---|---|
| `mechanism` | `jwt`, `opaqueToken`, `apiKey`, `session`, `unresolved` | names in the filter or decoder configuration |
| `issuerProperty` | the property naming the issuer or JWK set, where one exists | the configuration reader |
| `introspectionEndpoint` | the URL property where the token is checked remotely | the configuration reader |
| `valueSource` | the file | the reader |

Read by name, as everywhere else: `JwtDecoder`, `NimbusJwtDecoder`,
`oauth2ResourceServer`, `jwkSetUri`, `introspectionUri`, `OpaqueTokenIntrospector`,
`spring.security.oauth2.resourceserver.*`.

## 5. The LEMMA side

```text
// extended by §3.1's plan, one more field
aspect AccessRule for microservices {
    string pattern;
    string access;
    string role;
    string declaredOpen;
    string enforcement;            // new here
}

// new
aspect TokenVerification<singleval> for microservices {
    string mechanism;
    string issuerProperty;
    string introspectionEndpoint;
}
```

`TokenVerification` is single-valued: a service verifies one way, and a service
that verifies two ways is a case worth failing on rather than modelling.

## 6. The detection rule

The subject is the system, so the rule counts across models:

| Input | Outcome |
|---|---|
| every service with an `AccessRule` has `enforcement = local` | judged clean — authorization is decentralized |
| **one** service enforces locally and every other `delegated` call points at it | **finding**, one for the system, naming that service as the authority |
| some local, some delegated | **finding**, listing which services delegate — partial centralization is still the dependency the paper describes |
| no service declares an `AccessRule` | **not decidable**. This is the common case until §3.1 lands and should read as such, never as clean |
| `enforcement = unresolved` anywhere | that service is **not decidable**, and the system verdict is withheld rather than computed from the rest |

Root cause: `authorization:system`, a single cause, because the refactoring is
one architectural change.

**One finding for the system, not one per service.** Eleven services delegating
to one authority is one architectural problem; reporting it eleven times would
make it look eleven times worse than §3.7's eleven channels, which really are
eleven separate pieces of work.

## 7. What the corpus offers

**Little, and the plan has to say so.** Lakeside Mutual has no authorization
server, no OAuth 2.0, no JWT issuer. Its three backends compare an API key
against a list each holds in its own `application.properties` — which is, by
this smell's definition, **decentralized**: no service asks another whether a
caller may proceed.

So the sample's expected verdict is *clean*, and clean for a reason that looks
nothing like the refactoring the paper prescribes: not decentralized
authorization by design, but no central authority to depend on. **The positive
case — a system that smells — is fixture-only**, and so is a realistic clean
case with a token issuer.

park-and-charge offers nothing either.

This is the weakest-tested plan in the folder, and that is a reason to do it
last among the medium-cost ones, not a reason to skip it: the rule is small and
the fact is shared with §3.1.

## 8. Cost and dependencies

| | |
|---|---|
| New MRF code | one field in §3.1's reader, one new fact, names in `mrf/utilities/security.py` |
| New LEMMA code | one field, one aspect in four technology models, a system-level detector — the first one that is not per channel or per service |
| Depends on | **§3.1, hard.** Without `AccessRule` there is nothing to add `enforcement` to |
| Blocks | nothing |
| Size | medium, and small once §3.1 exists |

## 9. Not in this plan

- **Judging whether a central authorization server is well built.** Out of scope
  by the paper's own framing.
- **Policy content.** What the rules say, as opposed to where they are decided.
- **A service mesh's authorization policy.** A4, and this corpus has no mesh.
- **Spring Cloud Gateway as an authority.** If a gateway authorizes on behalf of
  everything behind it, that is this smell — but reading a gateway's own routing
  and filter configuration is a separate reader, and §3.2's `role = gateway`
  fact is what a later step would hang it on.

## 10. Open questions

- **Is "no authorization anywhere" clean or not decidable?** A system with no
  `AccessRule` at all has a §3.1 problem, not a §3.10 one, and reporting it as
  centralization would be wrong. **Recommendation:** not decidable, with the
  report pointing at §3.1's findings so the reader is not left wondering.
- Does an API key compared against a locally configured list count as
  authorization at all, or only as authentication? It carries no roles and makes
  no per-operation decision. **Recommendation:** treat it as `local` enforcement
  for this smell and let §3.1 report the absence of per-operation rules — but
  flag it in the report, because calling it decentralized authorization
  flatters it.
