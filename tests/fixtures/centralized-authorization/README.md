# Fixture: centralized-authorization

## Origin and licence
Hand-written for this test suite, not taken from any external system. No
third-party licence applies. Lakeside Mutual has no authorization server and
no service that asks one, so the shapes of smell §3.10 exist only here: a
resource server that introspects an opaque token, one that verifies a signed
token itself, and a hand-written filter that asks a central service through
an HTTP client.

Compared by `tests/test_golden.py` against `expected_pipeline.json`. Three
Maven-shaped modules, each with its `application.properties`, because the
authority of a resource server is named in a Spring property and the reader
reports that property's name.

## What it exercises

Smell §3.10 of Ponce et al. (2022), *Centralized authorization*: where the
decision about a request is taken - by the service itself, or by another
component it asks on every request. Read as two keys on the
`RequestAuthentication` fact of §3.8 (`mrf/plugins/service/spring/authentication.py`):

| Service | Exercises | Expected |
|---|---|---|
| `introspecting` | `oauth2ResourceServer(oauth2 -> oauth2.opaqueToken(...))` with `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` in the module's properties | `mechanism = oidc`, `enforcement = delegated`, `authorityProperty = spring.security.oauth2.resourceserver.opaquetoken.introspection-uri` |
| `issued` | `oauth2ResourceServer(oauth2 -> oauth2.jwt(...))` with `...jwt.issuer-uri` in the properties | `oidc`, `enforcement = local`, `authorityProperty = spring.security.oauth2.resourceserver.jwt.issuer-uri` |
| `remote` | a filter class holding a `RestTemplate` and reading `${authorization.introspection-url}` | `bearerToken` (from `token.header`), `filter = RemoteTokenFilter`, `enforcement = delegated`, `authorityProperty = authorization.introspection-url` |

## What it asserts by absence

No URL: the introspection and issuer URIs appear as property names only. No
`client-secret` value: `spring.security.oauth2.resourceserver.opaquetoken.client-secret`
is a credential and §3.6's concern, not this reader's.

Paths in `expected_pipeline.json` are relative to this fixture directory.
