# Plan: §3.9 Multiple user authentication

**The only smell whose subject is a set of services**, and the only one where
the fact needed is *where a human is asked for credentials* rather than what a
service requires of another service.

## 1. The smell

Ponce et al. §3.9: more than one microservice authenticates end users, so a user
presents credentials several times and each implementation is a separate place
to get wrong. Violates authenticity. **21 of the 58 studies.**

Suggested refactoring: **Use a Single Sign-On**, which the paper notes is itself
`Add an API Gateway` plus `Use OpenID Connect` — so this smell shares a
refactoring with §3.2 and one with §3.8.

## 2. What a detection needs

| | |
|---|---|
| Which services authenticate an **end user** | missing |
| How each does it | missing |
| Whether an identity provider exists and which services delegate to it | missing |
| Which services merely *verify* a credential issued elsewhere | §3.8's `RequestAuthentication` |

The last row is the distinction the whole plan turns on. **Verifying a token is
not authenticating a user.** A service that checks a JWT is a consumer of an
authentication that happened elsewhere; a service that holds a user store and
compares a password *is* an authentication point. Count the second kind only, or
every service in a well-built system becomes a finding.

## 3. What MRF reads today

Nothing for this. Nothing in the reconstruction distinguishes a user from a
calling service, and nothing reads a user store.

What helps indirectly: the domain phase reconstructs JPA entities, so a
`UserAccount` or `Credential` entity is already in the data models, and the
technology models already declare `UserDetails<singleval> for types,
domainParameters` — a leftover from the predecessor workflow that no MRF plugin
produces. That aspect is the shape of the answer, and nothing fills it.

## 4. The facts to reconstruct

One fact on the microservice, single-valued — a service is an authentication
point or it is not:

| Field | Values | From |
|---|---|---|
| `role` | `authenticates`, `verifies`, `none`, `unresolved` | which names appear |
| `mechanism` | `passwordStore`, `ldap`, `oidcClient`, `samlClient`, `unresolved` | the names below |
| `userStore` | `jpa`, `inMemory`, `external`, `unresolved` | the `UserDetailsService` implementation |
| `passwordEncoder` | the encoder class name, e.g. `BCryptPasswordEncoder`, absent where none | by name |
| `loginPath` | the path where credentials are accepted, where one is stated | the mapping annotations |
| `valueSource` | the file | the reader |

Read by name: `AuthenticationManager`, `UsernamePasswordAuthenticationToken`,
`UserDetailsService`, `DaoAuthenticationProvider`, `PasswordEncoder`,
`BCryptPasswordEncoder`, `formLogin`, `httpBasic`,
`spring.security.oauth2.client.*`.

**`passwordEncoder` is reconstructed even though this smell does not use it** —
it is the one fact §3.4 *Own crypto code* can get almost free, and reading it
here costs a line. §3.4's plan says so too.

## 5. The LEMMA side

```text
// Whether a service authenticates end users itself, or only verifies a
// credential issued elsewhere.
aspect UserAuthentication<singleval> for microservices {
    string role;
    string mechanism;
    string userStore;
    string passwordEncoder;
    string loginPath;
}
```

The existing `UserDetails` aspect is **left alone**. It applies to types, no
plugin produces it, and overloading it would mix a predecessor's vocabulary with
this one.

## 6. The detection rule

System-level, like §3.10:

| Input | Outcome |
|---|---|
| exactly one service with `role = authenticates` | judged clean |
| two or more | **finding**, one for the system, naming every one of them |
| one or more `authenticates` plus any number of `verifies` | judged clean — that is the single-sign-on shape |
| zero `authenticates` and at least one `verifies` | judged clean. The identity provider is outside the reconstructed system, which is a legitimate architecture and must not read as a finding |
| any `unresolved` | **not decidable**, and the system verdict is withheld |
| no `UserAuthentication` facts at all | **never looked at** |

Root cause: `userAuthentication:system`.

**Two is the threshold, not one.** The smell is *multiple*, and a single
authentication point is the refactored state.

## 7. What the corpus offers

Measured on Lakeside Mutual at `622632f`: **exactly two services** reference
`AuthenticationManager`, `UsernamePasswordAuthenticationToken` or a login path —
`customer-core` and `customer-self-service-backend`. `BCrypt` appears in **4**
files.

So the expected verdict is a **finding**, with those two named, and the sample is
a genuine positive case for a smell whose refactoring it has not applied. That
makes this plan better testable than §3.10, which has no positive case at all.

The negative case — one authentication point, others verifying — is
fixture-only, as is any OIDC client configuration.

park-and-charge: not surveyed for this. **Do not assume**; it is a single-domain
Spring system and may authenticate nowhere, which would be the
`zero authenticates` row and worth having as a third data point.

## 8. Cost and dependencies

| | |
|---|---|
| New MRF code | one reader over the security configuration and the user-details implementation, names in `mrf/utilities/security.py`, one meta-data fact |
| New LEMMA code | one aspect in four technology models, a system-level detector, report section, two fixtures |
| Depends on | §3.1 shares the configuration-class reader. Building §3.1 first makes this a small addition rather than a second reader |
| Blocks | gives §3.4 its `passwordEncoder` fact for free |
| Size | medium, or small after §3.1 |

## 9. Not in this plan

- **Whether the single sign-on is correctly implemented.**
- **Session management, token lifetime, refresh.**
- **A frontend's login screen.** Backlog B1 keeps frontends out of the
  reconstruction, and the credential is accepted by a backend regardless of
  which page collected it. All three of this sample's frontends have a login
  view and none is a finding.
- **User stores outside the repository**, such as an LDAP directory the
  configuration only names.

## 10. Open questions

- **Does a service that authenticates users *and* verifies tokens count once or
  twice?** `role` is single-valued, so a decision is forced. **Recommendation:**
  `authenticates` wins, since that is the fact the smell counts.
- Should the finding name the two services, or the system only? Naming them is
  more useful and makes the finding look like several. **Recommendation:** one
  finding, both services in its reason text, as §3.10 does for delegating
  services.
