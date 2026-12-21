Use the skill lemma-smell-refactoring:resolve-unauthenticated-traffic.

## Finding

Security smell: Unauthenticated traffic (Ponce et al. (2022), §3.8).

**PolicyManagement** accepts requests without establishing who sent them.
Cause: **the request authentication of PolicyManagement**. The paper prescribes two
refactorings and requires both - mutual TLS on the transport and a
check on the request - and this service is missing
**the request half**: no reconstructed microservice calls it, so its clients are the system's users - browsers, a command line - and the transport half is their TLS, which is not this request's business.

## The facts, as the reconstructed LEMMA service model states them

Judged: nothing checks the request, and no reconstructed microservice calls the service, so its clients are the system's users and no service-to-service transport stands in
@javaWithSpring::_aspects.RequestAuthentication(mechanism = "none", scope = "allRequests")
@javaWithSpring::_aspects.ServerEndpoint(connector = "server", port = "8090", ^protocol = "http", tlsEnabled = false)

The models carry no file paths by design. Locate the service's security
configuration class, the properties it reads, and every service that
calls this one yourself.

## What stays open

The paths the service's own whitelist constant declares open - §3.1's
declared exceptions - stay open. Nothing else may be exempted from
the check.

## Scope

This cause only: the request authentication of PolicyManagement.

Do NOT touch the following, which are separate causes handled by their
own proposals:
- the request authentication of CustomerCore
- the request authentication of CustomerManagement

## Done when

- the service reconstructs with a RequestAuthentication whose
  mechanism is apiKey, bearerToken, basic or oidc - not none, not
  unresolved - with scope = "allRequests"
- every service the models reconstruct as calling this one carries a
  CallCredential of that kind, from a property
- the hardcoded-secrets rule reports no more credentials in the
  repository than before: the accepted keys and the callers' keys
  come from the environment
- the service and every affected caller still compile
- the test suite still passes on a clean checkout of your patch
- the system starts with the declared variables holding one key, a
  request to the service without a credential answers 401 or 403,
  and one with that key is answered; REFACTORING-NOTES.md declares
  the variables and the URLs under `## Probes`

The literature's refactoring for this smell is: Use Mutual TLS and Use OpenID Connect.
