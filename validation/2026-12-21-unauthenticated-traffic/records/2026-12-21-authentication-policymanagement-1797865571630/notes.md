# Refactoring notes: Unauthenticated traffic on PolicyManagement (Ponce et al. 2022, §3.8)

Finding: PolicyManagement (`policy-management-backend`, port 8090) accepted every request
without establishing who sent it. The reconstructed model showed
`RequestAuthentication(mechanism = "none", scope = "allRequests")`. Only the **request half** of
§3.8 was named as missing: no reconstructed microservice calls this service, its clients are the
system's users (browsers, a command line), and the transport half is their TLS. Mutual TLS
(§3.7) was therefore neither requested nor applied here.

## Mechanism chosen

The system already authenticates service-to-service requests with a shared API key sent as
`Authorization: Bearer <key>` and checked by a pre-authenticated filter on the Customer Core
(`APIKeyAuthFilter` + `APIKeyAuthenticationManager`). The system has no OpenID Connect issuer
and no user store, so PolicyManagement now uses the same API-key mechanism instead of a new one.

## What changed

### PolicyManagement (`policy-management-backend`)

- `src/main/java/.../interfaces/configuration/APIKeyAuthFilter.java` (new): an
  `AbstractPreAuthenticatedProcessingFilter` reading the credential from the header named by
  `apikey.header`. A request without the header yields a null principal, which the manager rejects.
- `src/main/java/.../interfaces/configuration/APIKeyAuthenticationManager.java` (new): compares the
  `Bearer <key>` value against the accepted set. The set is parsed from `apikey.validkeys`
  (`;` or `,` separated, blanks dropped). An empty or missing set rejects every request; an empty
  key after the `Bearer ` prefix is rejected too.
- `src/main/java/.../interfaces/configuration/WebSecurityConfiguration.java`: the
  `SecurityFilterChain` bean now constructs the filter inline from `@Value("${apikey.header}")` and
  `@Value("${apikey.validkeys}")`, registers it with `addFilter(filter)` and requires
  `anyRequest().authenticated()`. `httpBasic` and `formLogin` are disabled explicitly so Spring's
  generated password cannot be used instead of the key. The existing entry point still answers
  401 (`Unauthorized`), the access-denied handler 403. CORS configuration is unchanged; the
  browser's `OPTIONS` preflight is answered by Spring Security's CORS filter before the key check
  and `authorization` was already an allowed request header.
- No path is exempted: PolicyManagement has no whitelist constant of its own, so nothing is
  `permitAll`. This closes Swagger UI, `/v3/api-docs` and the actuator endpoints to unauthenticated
  requests as well. Consequence: the Spring Boot Admin server (which polls `/actuator/**` without
  a key) will show this instance as unauthorized until it is given a key; opening those paths would
  have been a §3.1 exemption the service never declared.
- `src/main/resources/application.properties`: new property `apikey.validkeys=${APIKEY_VALIDKEYS}`,
  a placeholder with **no default**. The value comes from the environment. The pre-existing
  `apikey.value` (this service's own key for calling the Customer Core) is untouched; it is a
  separate §3.6 cause.

### Deployment

- `docker-compose.yml`: `policy-management-backend` receives `APIKEY_VALIDKEYS=${APIKEY_VALIDKEYS}`
  from the shell or an ignored `.env`. If the variable is unset, Compose passes an empty string,
  the accepted set is empty, and the service rejects every request (fail closed).
- `kubernetes/manifests/policy-management-backend.yaml`: `APIKEY_VALIDKEYS` from a Secret
  `policy-management-backend-apikeys` (key `APIKEY_VALIDKEYS`) that has to be created out of band;
  no Secret manifest with a value is committed.

### Callers

The reconstructed models list **no microservice** calling PolicyManagement over HTTP
(`customer-self-service-backend` and `risk-management-server` talk to it over ActiveMQ only), so
no `CallCredential` on a backend was needed. Two browser frontends call it directly and now send
the key from their own environment, never from a literal:

| Frontend | Header sent | Source of the value |
|---|---|---|
| `policy-management-frontend` (`src/api.js`) | `Authorization: Bearer <key>` on every GET/POST/PUT/PATCH/DELETE | `VUE_APP_POLICY_MANAGEMENT_APIKEY` (build-time env or `__ENV.js` written by `react-env` at container start); Compose maps it from `POLICY_MANAGEMENT_FRONTEND_APIKEY` |
| `customer-self-service-frontend` (`src/config.js`, `src/api/policymanagement.js`) | `Authorization: Bearer <key>` on its GET to `/customers/{id}/policies` | `REACT_APP_POLICY_MANAGEMENT_APIKEY` (same `react-env` mechanism); Compose maps it from `CUSTOMER_SELF_SERVICE_FRONTEND_APIKEY` |

Each frontend's key must be one of the values in the backend's `APIKEY_VALIDKEYS`. The Kubernetes
manifests of both frontends reference a Secret for the same variable (created out of band).

## Running it

```sh
# shell or an ignored .env next to docker-compose.yml
export APIKEY_VALIDKEYS="<key-for-pm-frontend>;<key-for-css-frontend>"
export POLICY_MANAGEMENT_FRONTEND_APIKEY="<key-for-pm-frontend>"
export CUSTOMER_SELF_SERVICE_FRONTEND_APIKEY="<key-for-css-frontend>"
docker compose up --build

curl -i http://localhost:8090/policies                                    # 401
curl -i -H "Authorization: Bearer <key-for-pm-frontend>" http://localhost:8090/policies   # 200
```

For a local `mvn spring-boot:run`, set `APIKEY_VALIDKEYS` in the shell (or pass
`--apikey.validkeys=...` as an argument); without it the placeholder is unresolved and startup
fails, which is intended: the service never starts with a key baked in.

## Verification

- `mvn test` on `policy-management-backend`, clean checkout, no `.env`, no `APIKEY_VALIDKEYS`:
  19 tests, 0 failures (the `@WebMvcTest` slice does not load `WebSecurityConfiguration`, so no
  test needed a key; no test was disabled or weakened).
- Hardcoded-secrets count: no credential literal was added anywhere. The only new key-bearing
  settings are `${...}` placeholders without defaults.
- Local start (`mvn spring-boot:run`, in-memory H2, broker on ephemeral ports, Customer Core not
  running) with a throwaway key supplied through the JVM system property `APIKEY_VALIDKEYS`:

  | Request | Status |
  |---|---|
  | GET `/policies`, `/customers`, `/insurance-quote-requests`, `/riskfactor/compute`, `/actuator/health`, `/v3/api-docs` without a credential | 401 |
  | GET `/policies` with `Authorization: Bearer ` (empty key) | 401 |
  | GET `/policies` with an unknown key | 401 |
  | GET `/policies`, `/insurance-quote-requests` with the accepted key | 200 |
  | GET `/customers` with the accepted key | 502 (Customer Core not running; the proxy's own error, the check passed) |
  | `OPTIONS /policies` CORS preflight from `http://localhost:3010` asking for `authorization` | 200 |

- `docker compose up --build` could not be run in this sandbox (no Docker available); the Compose
  change is a pass-through environment entry only.

## Probes

- http://localhost:8090/policies
- http://localhost:8090/customers
- http://localhost:8090/insurance-quote-requests
- http://localhost:8090/riskfactor/compute
- http://localhost:8090/actuator/health
- http://localhost:8090/v3/api-docs
