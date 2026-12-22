# Fixture: request-authentication

## Origin and licence
Hand-written for this test suite, not taken from any external system. No
third-party licence applies. The shapes are the ones Lakeside Mutual's
backends use - an API-key filter constructed inline from two properties, a
token filter taken from a bean method that reads its header property in its
own class, a chain that registers nothing, and interceptors on `RestTemplate`
and Feign that send `"Bearer " + key` - without copying any of its code.

Compared by `tests/test_golden.py` against `expected_pipeline.json`: the
facts live on the microservice, and no Compose file is needed, so the
operation list is empty.

## What it exercises

Smell §3.8 of Ponce et al. (2022), *Unauthenticated traffic*: whether a
service establishes who sent a request, above the transport, and whether a
caller sends anything to establish it. One service per shape of the reader
(`mrf/plugins/service/spring/authentication.py`):

| Service | Exercises | Expected |
|---|---|---|
| `keyed` | `addFilter(filter)` where `filter` is a local constructed from the configuration's `@Value` fields; `httpBasic` switched off beside it | one `RequestAuthentication`: `apiKey`, `filter = ApiKeyAuthFilter`, `headerProperty = apikey.header`, `keySetProperty = apikey.validkeys`, `allRequests` |
| `tokened` | `addFilterBefore(tokenFilter(http), …)` - a bean method - in a chain limited by `securityMatcher`; the header's property is read in the filter's own class | `bearerToken`, `filter = TokenAuthenticationFilter`, `headerProperty = token.header`, no key set (`token.expiration` is not a credential), `scope = pathPattern`, `pattern = /api/**,/internal/**` |
| `open` | a chain with no filter and `httpBasic(basic -> basic.disable())` | one entry, `mechanism = none`: a fact, not an absence |
| `basic` | two mechanisms of the chain itself, `httpBasic(basic -> {})` and `oauth2ResourceServer(…)` | two entries, `basic` and `oidc`, no `filter` |
| `odd` | what the reader cannot name: `addFilterBefore(filters.build(), …)` and `securityMatcher(apiPaths())` | `mechanism = unresolved` under the text as written, `scope = unresolved` |
| `caller` | three interceptors: `RestTemplate` with header and key from properties, Feign with a literal header, and `setBasicAuth(user, password)` | three `CallCredential` entries: `apiKey` with `headerProperty`, `apiKey` with `header = Authorization`, `basic` with `credentialProperty = reporting.user`; the `Accept` header is none |

Every check that decides also carries `enforcement = local` (§3.10): an API
key against the own set, a token against a key the service holds, `basic`,
and a resource server with no authority named; `odd`'s unnamed filter is
`unresolved`. The delegating shapes are in `centralized-authorization`.

## What it asserts by absence

No value of any property: `apikey.validkeys`, `apikey.value` and
`reporting.password` appear by name only. No entry for a header that is not a
credential. `caller` carries no `RequestAuthentication`, because it has no
security configuration class, and that is the one case the reader leaves as
*not looked at*.

Paths in `expected_pipeline.json` are relative to this fixture directory.
