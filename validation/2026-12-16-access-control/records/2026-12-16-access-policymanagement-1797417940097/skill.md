---
name: resolve-insufficient-access-control
description: Apply the refactoring "Use OAuth 2.0" - in practice, close the operations a microservice's filter chain leaves open - for security smell §3.1 of Ponce et al. (2022). Use when LEMMA's smell detection reports Insufficient access control and a patch resolving it is wanted.
---

# Resolve insufficient access control

## What you are resolving

A microservice does not restrict who may invoke which of its operations, so
any caller that reaches it may do anything it offers. Ponce et al. (2022),
*Smells and refactorings for microservices security*, JSS 192:111393, §3.1.
The refactoring the paper prescribes is **Use OAuth 2.0**: access control
enacted and verifiable per request. On a system that already authorizes per
service - Spring Security, a filter chain per service - the patch is narrower
than the headline: **close the operations that the chain leaves open, and
state the deliberate exceptions as such.** Introducing an authorization
server where none exists is §3.9's and §3.10's refactoring in disguise, and
this skill does not do it alone.

A `SecurityFilterChain` that declares no `authorizeHttpRequests` at all is
the smell on every operation of the service. A `requestMatchers("/x/**").permitAll()`
written inline is the smell on every operation under `/x`. The same
`permitAll` over a pattern from a named constant - `AUTH_WHITELIST` - is a
decision somebody wrote down, and the detection lists it as an exception
rather than reporting it.

## What you are given

The finding, and the facts as the reconstructed LEMMA service model states
them: the `SecurityFilterChain` and `AccessRule` aspects on the microservice,
and for each reported operation its method, its address and, where it has
one, its `PreAuthorize` aspect. They deliberately carry **no file paths**:
locate the configuration class yourself from the service name - it is the
class annotated `@EnableWebSecurity` or the bean returning
`SecurityFilterChain`, usually `WebSecurityConfiguration` - and the
controllers from the interface and operation names.

You are given one **root cause**, not one operation: the filter chain of one
service, `access:<Service>`, with every operation of that service the
detection reported. Fix all of it in one chain.

**The request names the operations that are to stay open**, if any. Only
those may be opened on purpose. Everything else the detection reported is
closed.

## Procedure

1. **Map the cause to files.** Open the service's security configuration
   class and the controllers of the reported operations. Read which
   operations the frontends and the other services actually call, and with
   which credential - the request names what the system already uses.
2. **Read the matching recipe** in `references/`, by what the chain looks
   like.
3. **Close the open operations in the chain**, `references/spring-filter-chain.md`:
   a chain with no `authorizeHttpRequests` gets one that ends in
   `anyRequest().authenticated()`; an inline `permitAll` that was not meant
   becomes `authenticated()` or a role; a rule is added **before**
   `anyRequest()`, never after it.
4. **State the exceptions as such**, `references/declared-exceptions.md`:
   every operation the request names as *to stay open* goes into a named
   constant of the configuration class - `AUTH_WHITELIST` or a name like it
   - and that constant is what the matcher names. The reconstruction reads
   the constant and reports `declaredOpen = true`; an inline literal stays a
   finding.
5. **Prefer the chain over the annotation.** `@PreAuthorize` on a method
   (`references/method-security.md`) is for the operation a path rule would
   cover too broadly, and it takes effect only with `@EnableMethodSecurity`
   on the configuration class. Do not resolve a service by annotating every
   controller method.
6. **Keep the authentication the system has.** A service that checks an API
   key in a filter, or a token filter in front of the chain, keeps it; the
   chain's `authenticated()` is what that filter's result is checked
   against. Where the request names an issuer, `references/oauth2-resource-server.md`.
7. **Compile and test** each affected service with its own `./mvnw`. A test
   that called an operation without a credential now gets `401`; give it
   the credential the test's own configuration provides, never
   `permitAll`.

## Recipes

| What the chain looks like | Recipe |
|---|---|
| No `authorizeHttpRequests` at all, or an inline `permitAll` | `references/spring-filter-chain.md` |
| An operation that is to stay open | `references/declared-exceptions.md` |
| One operation under a path the chain guards too broadly | `references/method-security.md` |
| A system with an OpenID Connect issuer | `references/oauth2-resource-server.md` |

## Definition of done

Stated in the recognition rules of the Microservice Reconstruction Framework,
because the patch is verified by re-reconstructing the system and re-running
detection. If MRF cannot read the change, the refactoring cannot be shown to
have worked - however correct it is.

**For the cause you were given:**
- the service's `SecurityFilterChain` reconstructs with
  `authorization = "configured"` - **not** `unresolved`: a chain rewritten
  into a helper method, a matcher fed from a method call or a terminal the
  reader does not name (`access(...)`, `hasIpAddress(...)`) reads as
  unresolved, which makes the service *not decidable* and the cause neither
  gone nor present. The verify step treats that as a failure, because the
  patch made the system less readable to the toolchain
- every operation the detection reported matches an `AccessRule` with
  `access` in `{authenticated, hasRole, hasAuthority}` or carries a
  `PreAuthorize` with `methodSecurity = true` on the chain
- every remaining `permitAll` has `declaredOpen = true`, and covers only the
  operations the request named as to stay open
- the chain ends in `anyRequest().authenticated()` or `anyRequest().denyAll()`

**And, not negotiable:**
- the test suite of every affected service passes on a **clean checkout of
  the patch**
- the system starts under `docker compose`, a request to a closed operation
  without a credential answers `401` or `403`, and a request to a declared
  exception still answers as it did before

## Pitfalls

Each one produces a patch that clears the finding and resolves nothing, or
that the toolchain cannot read.

- **Resolving a finding by whitelisting it.** Moving `/policies` into
  `AUTH_WHITELIST` makes `declaredOpen = true` and clears the finding while
  the door is still open. `declaredOpen` exists to record a decision a
  person made; a patch that makes the decision for them widens the attack
  surface. Only the operations the request names may be whitelisted, and the
  verify step diffs the whitelist against the request.
- **`permitAll` to make a test pass.** Update the test's credentials instead.
- **A chain the reader cannot read.** Patterns in a helper method, a
  `Customizer` built elsewhere, `access(new WebExpressionAuthorizationManager(...))`:
  all `unresolved`. Keep the matcher-terminal pairs in the one
  `authorizeHttpRequests` lambda, patterns as string literals or a
  `String[]` constant in the same class.
- **A rule after `anyRequest()`.** Spring rejects it at startup; the start
  gate catches it, the compile does not.
- **The wrong role.** `hasRole("ADMIN")` on a customer lookup clears the
  finding and breaks the frontend that calls it as a customer. The start
  gate catches the start, not the use; the request carries the roles the
  system already uses - read them from the user store and the token filter
  before choosing one.
- **An annotation without method security.** `@PreAuthorize` with no
  `@EnableMethodSecurity` on the configuration class is a comment, and the
  detection reports the operation as still open.

## Never

- Never open an operation the request did not name as to stay open.
- Never weaken a credential check, remove a filter or disable CSRF to make a
  request succeed.
- Never edit a `.services`, `.data` or `.operation` file. They are
  reconstructed output, not input.
- Never introduce an authorization server, an issuer or a user store the
  system does not have. That is another smell's refactoring.
