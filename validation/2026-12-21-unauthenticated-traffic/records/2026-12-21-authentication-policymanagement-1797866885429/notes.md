# Refactoring notes: request authentication of PolicyManagement

Security smell: Unauthenticated traffic (Ponce et al. 2022, §3.8), cause
"the request authentication of PolicyManagement". The reconstructed model
stated `RequestAuthentication(mechanism = "none", scope = "allRequests")` on
the service's HTTP endpoint on port 8090. No reconstructed microservice calls
the service over HTTP (the Customer Self-Service backend and the Risk
Management server talk to it over ActiveMQ only), so its HTTP clients are the
two browser frontends and the command line. Only the request half was missing
and only the request half is delivered here; the transport half (§3.7, mutual
TLS) is the clients' own TLS and is not this request's business.

## Mechanism

The service now checks an API key on every request, the mechanism the system
already uses on the Customer Core: a pre-authenticated filter reads the
`Authorization` header, an authentication manager compares `Bearer <key>`
against the accepted set, and the security chain rejects everything the filter
did not authenticate with `401 Unauthorized`.

- `policy-management-backend/src/main/java/com/lakesidemutual/policymanagement/interfaces/configuration/APIKeyAuthFilter.java` (new)
  reads the header named by `apikey.header`.
- `policy-management-backend/src/main/java/com/lakesidemutual/policymanagement/interfaces/configuration/APIKeyAuthenticationManager.java` (new)
  compares the key against the accepted set. Keys are separated by `;` or `,`,
  blank entries are dropped, and an empty accepted set rejects every request.
- `policy-management-backend/src/main/java/com/lakesidemutual/policymanagement/interfaces/configuration/WebSecurityConfiguration.java`
  reads `apikey.header` and `apikey.validkeys` with `@Value`, constructs the
  filter in the `SecurityFilterChain` bean, registers it with `addFilter`, and
  requires `anyRequest().authenticated()`. Nothing is exempted: the service
  has no whitelist constant, so the actuator, the OpenAPI document, the Swagger
  UI and the H2 console are behind the key as well. `cors(withDefaults())` is
  enabled explicitly so the CORS filter, which runs before the API key filter,
  answers the browsers' preflight `OPTIONS` requests; no `permitAll` was added
  for them.
- `policy-management-backend/src/main/resources/application.properties` adds
  `apikey.validkeys=${POLICYMANAGEMENT_APIKEY_VALIDKEYS}`, a placeholder with
  no default. The service does not start without the variable. The existing
  `apikey.value` (the key this service sends to the Customer Core) is a
  separate cause and was left untouched.

## Properties and environment

| Where | Property | Environment variable |
|---|---|---|
| Policy Management backend, accepted set | `apikey.validkeys` | `POLICYMANAGEMENT_APIKEY_VALIDKEYS` |
| Policy Management backend, header name | `apikey.header` (`Authorization`) | - |
| Policy Management frontend (Vue), its key | `VUE_APP_POLICY_MANAGEMENT_APIKEY` | `POLICY_MANAGEMENT_FRONTEND_APIKEY` in `docker-compose.yml` |
| Customer Self-Service frontend (React), its key | `REACT_APP_POLICY_MANAGEMENT_APIKEY` | `CUSTOMER_SELF_SERVICE_FRONTEND_APIKEY` in `docker-compose.yml` |

`docker-compose.yml` passes the three variables through from the shell or an
ignored root `.env` (added to `.gitignore`). No key value exists anywhere in
the repository. The Kubernetes manifests reference a Secret
`policy-management-apikeys` (keys `validkeys`, `policy-management-frontend`,
`customer-self-service-frontend`) that has to be created out of band.

## Callers that now send the key

No reconstructed microservice calls PolicyManagement over HTTP, so no Java
caller needed a `CallCredential`. The two browser frontends, which are clients
outside the models, send `Authorization: Bearer <key>` on every request to the
service:

- `policy-management-frontend/src/api.js` reads `VUE_APP_POLICY_MANAGEMENT_APIKEY`
  (from `window.__ENV`, serialized by `react-env --prefix VUE_APP` at container
  start, or from `process.env` under the dev server) and adds the header to
  every GET, POST, PUT, PATCH and DELETE.
- `customer-self-service-frontend/src/config.js` exports
  `policyManagementApiKey` from `REACT_APP_POLICY_MANAGEMENT_APIKEY`;
  `customer-self-service-frontend/src/api/policymanagement.js` adds the header
  to its GET.

## Tests

`policy-management-backend/src/test/java/com/lakesidemutual/policymanagement/tests/interfaces/WebSecurityConfigurationTests.java`
(new) imports the real `WebSecurityConfiguration` into a `@WebMvcTest` and
supplies the accepted set through a `@DynamicPropertySource` with a key
generated per run, so the test holds no credential. It asserts `401` without a
key, with an unknown key and with a key lacking the `Bearer` prefix, `200` with
the accepted key, `401` on `/actuator/health`, and that a CORS preflight is
answered without a key. The existing tests are unchanged; the `@WebMvcTest`
slice does not load the configuration class, so they need no key. The full
suite (25 tests) passes on a clean checkout with no `.env` and no key material;
it has to run on a JDK the project's Mockito supports (JDK 21, as in the
Dockerfile).

## Consequences recorded

- Spring Boot Admin polls `/actuator/**` without a key and now gets `401` for
  this service; the service still registers and the system still works. Opening
  the actuator would be a `permitAll` beyond the service's (non-existent)
  whitelist, which the constraints forbid.
- The Swagger UI and `/v3/api-docs` need the key as well; the backend README
  says so.
- `run_all_applications.sh`/`.bat` and the IDE run configurations start the
  backend from the shell, which has to export `POLICYMANAGEMENT_APIKEY_VALIDKEYS`
  (and the frontends' `VUE_APP_…`/`REACT_APP_…` variables).

## Probes

- env: POLICYMANAGEMENT_APIKEY_VALIDKEYS, POLICY_MANAGEMENT_FRONTEND_APIKEY, CUSTOMER_SELF_SERVICE_FRONTEND_APIKEY
- http://localhost:8090/policies
- http://localhost:8090/insurance-quote-requests
- http://localhost:8090/actuator/health
- http://localhost:8090/v3/api-docs
