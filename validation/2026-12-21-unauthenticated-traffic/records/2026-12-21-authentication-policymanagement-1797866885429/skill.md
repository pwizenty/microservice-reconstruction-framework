---
name: resolve-unauthenticated-traffic
description: Apply the refactorings "Use Mutual TLS" and "Use OpenID Connect" - make a microservice establish who sent each request it accepts, on the transport and on the request itself - for security smell §3.8 of Ponce et al. (2022). Use when LEMMA's smell detection reports Unauthenticated traffic and a patch resolving it is wanted.
---

# Resolve unauthenticated traffic

## What you are resolving

A microservice accepts a request without establishing who sent it, from
outside the application or from another of its microservices. Ponce et al.
(2022), *Smells and refactorings for microservices security*, JSS
192:111393, §3.8. The paper prescribes two refactorings - **Use Mutual TLS**
and **Use OpenID Connect** - and its §3 says that where a smell lists
several, all of them apply. So the smell has two halves, and a service is
resolved only with both:

| Half | What it establishes | Who delivers it |
|---|---|---|
| transport | the peer holds a certificate the service trusts | §3.7's skill, `resolve-non-secured-communication` |
| request | the request carries a credential the service checks | this skill |

Mutual TLS alone is still the smell: it authenticates a machine, not a
request, and the paper requires both. A request check over plaintext is
still the smell too, and §3.7 reports that channel as well.

In a Spring service the request half is one thing: a filter the security
chain registers (`addFilter`, `addFilterBefore`) that reads a credential
from a header of every request and rejects the request without one, or a
mechanism of the chain itself (`oauth2ResourceServer`, `httpBasic`). The
reconstruction reads that as `RequestAuthentication`, one per check, with
`mechanism = none` where the chain registers nothing; the caller half as
`CallCredential`, one per interceptor that writes the header.

## What you are given

The finding for **one service**, which half is missing (`both`, `request`
or `transport`), and the facts as the reconstructed LEMMA service model
states them: the service's `RequestAuthentication` and `ServerEndpoint`
aspects. They deliberately carry **no file paths**: locate the service's
security configuration class, the properties it reads, and every service
that calls this one yourself. Where the transport half is missing, the
request also names §3.7's cause for the same service.

## Procedure

1. **Read the system's own mechanism.** Before adding anything, find what
   the system already uses to authenticate service-to-service requests: a
   filter on another service, an interceptor on a caller, a documented
   smoke test with a header. Use that mechanism; a second one is a second
   thing to get wrong.
2. **Do the request half**, where it is missing, `references/api-key-filter.md`
   or `references/oidc-resource-server.md`: a filter class registered in
   the service's `SecurityFilterChain` bean, reading the header's name and
   the accepted set from properties, rejecting a request without a valid
   credential with `401`. The paths the service's own whitelist constant
   already declares open (§3.1's declared exceptions) stay open; nothing
   else is exempted.
3. **Do the caller half**, `references/caller-credential.md`: every service
   the models reconstruct as calling this one sends the credential from a
   property, through an interceptor on its HTTP client. A frontend that
   calls the service sends it from its environment.
4. **Keep the value out of the repository.** The accepted set and every
   caller's key are placeholders with no default, filled from the
   environment; the Compose file passes them through from the shell or an
   ignored `.env`. The verify step runs the hardcoded-secrets rule on the
   result and fails the patch when its count rises.
5. **Do the transport half**, where it is missing, `references/transport-half.md`:
   invoke §3.7's skill for the service's cause; never re-implement mutual
   TLS here.
6. **Build and start.** The test suites of the service and of every caller
   pass on a clean checkout, with no `.env`; `docker compose up --build`;
   a request to the service without a credential answers `401`, one with
   the credential answers as before, and a caller's own call still works.
7. **Declare the probes.** In `REFACTORING-NOTES.md`, under a heading
   `## Probes`, first one line naming every environment variable that has
   to hold the key for the stack to work - the service's accepted set and
   each client's key - as `- env: APIKEY_VALIDKEYS, FRONTEND_APIKEY`; then
   one line per URL of the service, as `- http://localhost:<port>/<path>`.
   The verify step sets every named variable to one throwaway key before
   it starts the stack, requests every URL without a credential and
   expects `401` or `403`, and requests it again with
   `Authorization: Bearer <that key>` and expects an answer. A check that
   rejects everyone passes the first and fails the second; the first
   generated proposal on this sample did exactly that under a stack whose
   accepted set was empty.

## Recipes

| What the system looks like | Recipe |
|---|---|
| Other services already check an API key in a filter | `references/api-key-filter.md` |
| An issuer exists, or a JWT the frontends already obtain | `references/oidc-resource-server.md` |
| Callers on `RestTemplate`, Feign or `WebClient` | `references/caller-credential.md` |
| The transport half is missing too | `references/transport-half.md` |

## Definition of done

Stated in the recognition rules of the Microservice Reconstruction Framework,
because the patch is verified by re-reconstructing the system and re-running
detection. If MRF cannot read the change, the refactoring cannot be shown to
have worked - however correct it is.

**For the service you were given:**
- it reconstructs with a `RequestAuthentication` whose `mechanism` is
  `apiKey`, `bearerToken`, `basic` or `oidc` - not `none`, not `unresolved`
  - and `scope = allRequests`: the filter class registered with `addFilter`,
  `addFilterBefore` or `addFilterAfter` in the chain bean, constructed
  inline or held in a local or a bean method of the same class, its header
  and accepted-set properties read with `@Value` in the filter or the
  configuration class
- every service the models reconstruct as calling it carries a
  `CallCredential` of that kind with a `credentialProperty`
- where the transport half was missing: every `ServerEndpoint` of the
  service with `tlsEnabled = true` and `clientAuth = need`, every caller's
  `ServiceCall` to it on `https`

**And, not negotiable:**
- the hardcoded-secrets rule reports no more credentials in the repository
  than before
- the test suite of every affected service passes on a **clean checkout of
  the patch**, with no `.env` and no generated key material
- the system starts with the declared variables set to one key, and every
  URL declared under `## Probes` refuses a request without a credential
  and answers one with that key

## Pitfalls

Each one produces a patch that clears the finding and resolves nothing, or
that the toolchain cannot read.

- **The key as a literal.** The first thing a filter needs is the accepted
  set, and the first place to put it is `application.properties`. That is
  how §3.1's proposals on this sample each introduced a §3.6 finding. A
  placeholder with no default, and the value from the environment.
- **A check that accepts nothing, or everything.** A filter that lets an
  absent header through reconstructs as a check and authenticates nobody;
  one that compares against an empty set rejects everyone, which clears
  the finding and breaks the system. The probe sends no credential and
  expects `401`, then sends the key the stack was given and expects an
  answer - so the `- env:` line has to name every variable the key lives
  in, or the second request cannot be made.
- **The transport half declared done.** Mutual TLS from §3.7 clears §3.7
  and leaves this smell's `request` half open; the rule reports it under
  its own reason. Do not stop at the transport.
- **A caller left behind.** A callee that now demands a key one of its
  callers does not send passes the detection and breaks the system. The
  verify step reports every reconstructed caller that sends nothing the
  callee demands.
- **A filter the reader cannot name.** `addFilterBefore(filters.build(), …)`
  from a helper class reconstructs as `unresolved`, which is not decidable
  and not done. Register the class itself, in the chain bean.
- **Weakening §3.1 to pass §3.8.** `permitAll` on a path to make a probe
  easier, or a disabled credential check elsewhere, is a §3.1 finding the
  toolchain reports on the result.

## Never

- Never introduce a credential value into any committed file.
- Never exempt a path from the check that the service's own whitelist
  constant does not already declare open.
- Never re-implement mutual TLS; invoke §3.7's skill for the transport half.
- Never remove or weaken an existing check on another service.
- Never edit a `.services`, `.data` or `.operation` file. They are
  reconstructed output, not input.
- Never disable a test or weaken an assertion.
