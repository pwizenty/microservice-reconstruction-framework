# Fixture: s2s-credentials

## Origin and licence
Hand-written for this test suite, not taken from any external system. No
third-party licence applies. The property names are the ones Lakeside Mutual
declares - `spring.datasource.password`, `spring.activemq.password`,
`apikey.value`, `apikey.header`, `token.header` - because the near-misses are
what the classifier has to get right. The values are not: no credential of a
real system is copied into this repository, so `fixture-api-key` stands where
Lakeside Mutual has a key.

Compared by `tests/test_communication_plugin.py` against
`expected_communication.json` for the server endpoints, and by
`tests/test_golden.py` against `expected_pipeline.json` for the credential
facts, which the Docker plugin attaches to the container that deploys each
service - hence the `docker-compose.yml` with one `build:` per service and a
one-line `Dockerfile` each.

## What it exercises

Smell §3.6 of Ponce et al. (2022), *Hardcoded secrets*: the form of the value is
the whole smell, so each of the three forms gets a service.

| Service | Exercises |
|---|---|
| `literal` | the finding. Four credentials of four kinds - `database`, `broker`, `apiKey` and one the kind table does not name, reported as `unclassified` rather than dropped |
| `literal`'s other five properties | precision. `apikey.header`, `token.header`, `token.expiration`, `rate.limit.perMinute` and `spring.datasource.username` are **not** credentials, and four of them match a substring pattern over `key` or `token` |
| `injected` | the negative case **no sample system provides**: `${DB_PASSWORD}`, reported as `placeholder` with the referenced name, so a detection can judge it clean - and `${ACTIVEMQ_PASSWORD:fallback}`, the same form with `hasDefault = true`, because a default is the credential in the repository for whoever does not set the name |
| `store` | `server.ssl.key-store-password` as `keyStore`, and a password with no value at all as `empty` - which is neither a finding nor clean |
| `store`'s `application-test.properties` | the same property under a profile, as a second fact carrying `profile = test` |

Each container also carries `NodeExposure` (`internal`: no service here
publishes a port) and `NodeRole` (`unclassified`), the facts of smell §3.2.
See the fixture `exposure`.

## What it asserts by absence

No value appears anywhere in `expected_pipeline.json`. Not `sa`, not
`secret`, not `changeit`, not `fixture-api-key`. That is the point of the fact
and `test_configured_credentials.py` asserts it over the whole serialised
model, as the Node fixture does for a broker's credential.
