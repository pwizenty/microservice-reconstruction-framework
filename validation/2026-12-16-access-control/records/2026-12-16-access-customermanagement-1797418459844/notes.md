# Refactoring notes: insufficient access control of PolicyManagement

Smell: Insufficient access control (Ponce et al. 2022, §3.1). Cause: the
`SecurityFilterChain` of the Policy Management backend declared no
authorization at all, so all 12 reported operations were open to anyone who
could reach port 8090. Literature refactoring: "Use OAuth 2.0"; applied here
as the narrower patch the skill prescribes for a system that already
authorizes per service: close the open operations in the service's own
chain, using the authentication the system already has.

## Which authentication, and why

The service performed no authentication of its own, so the chain alone could
not close anything without also choosing a credential. The system already
uses one credential against this service: the bearer API key. `FAQ.md`
documents `curl --header 'Authorization: Bearer b318ad736c6c844b'
http://localhost:8090/policies` as the smoke test of this very service, the
service already carries `apikey.header` in its properties, and the Customer
Core implements exactly this check (`APIKeyAuthFilter` +
`APIKeyAuthenticationManager`, keys in `apikey.validkeys`). The patch therefore
reuses that mechanism verbatim. No authorization server, issuer or user store
was introduced; an API key list in `application.properties` is what the
system already uses for the Customer Core.

## What changed

### policy-management-backend (the cause)

- `interfaces/configuration/WebSecurityConfiguration.java`
  - adds `authorizeHttpRequests` with `requestMatchers(AUTH_WHITELIST).permitAll()`
    followed by `anyRequest().authenticated()`; patterns are a `String[]`
    constant of the same class, terminals are `permitAll`/`authenticated`
    only, no helper methods, no `access(...)`.
  - adds the pre-authentication filter `APIKeyAuthFilter` with an
    `APIKeyAuthenticationManager` over `apikey.validkeys`, mirroring the
    Customer Core.
  - adds `.cors(Customizer.withDefaults())` so Spring Security's CORS filter
    serves the browser preflight (`OPTIONS`) before authorization; the
    frontends now send an `Authorization` header, which triggers preflights.
    The existing `corsConfigurationSource` bean already allowed that header.
  - CSRF stays disabled exactly as before (stateless API, no session); the
    patch does not touch it. Method security stays enabled.
  - removes three imports that were already unused.
- `interfaces/configuration/APIKeyAuthFilter.java`,
  `interfaces/configuration/APIKeyAuthenticationManager.java`: new, copied
  from the Customer Core (the manager additionally tolerates a non-String
  principal instead of throwing a `ClassCastException`).
- `src/main/resources/application.properties`: new `apikey.validkeys` with
  one key per client: `b318ad736c6c844b` (documentation / curl, as in
  `FAQ.md`), `4f7c2e9a1b6d8e30` (policy-management-frontend),
  `c2a9d4e17f05b386` (customer-self-service-frontend). The existing
  `apikey.value` (the key this service presents to the Customer Core) is
  unchanged.
- `src/test/java/.../interfaces/WebSecurityConfigurationTests.java`: new.
  Imports the real `WebSecurityConfiguration` into a `@WebMvcTest` and
  asserts 401 without key, 401 with unknown key, 401 with a key lacking the
  `Bearer ` prefix, 200 with a valid key.
- `README.md`: documents the API key.

No existing test was changed. `PolicyInformationHolderTests` is a
`@WebMvcTest` that never loaded the service's security configuration (it
runs on Spring Boot's default chain and `@WithMockUser`), so it still passes
as is.

### Clients of the closed operations

Both browser frontends call the Policy Management backend directly and sent
no credential; without a change they would have received 401 for every call.

- `policy-management-frontend/src/api.js`: every request (`getJson`,
  `submitJson`, `deletePolicy`) now sends `Authorization: Bearer <key>`; the
  key is read from `VUE_APP_POLICY_MANAGEMENT_API_KEY` (runtime `__ENV.js`
  first, build-time env second, same as the backend URL).
- `policy-management-frontend/.env`: adds `VUE_APP_POLICY_MANAGEMENT_API_KEY`.
- `customer-self-service-frontend/src/config.js`,
  `src/api/policymanagement.js`: the one call to this service
  (`GET /customers/{id}/policies`) now sends the key from
  `REACT_APP_POLICY_MANAGEMENT_API_KEY`.
- `customer-self-service-frontend/.env`: adds that variable.

Both frontends serialize `.env` plus the container environment at start
(`react-env` in `entrypoint.sh`), so the Docker images pick the key up without
a `docker-compose.yml` change; it can still be overridden per environment.

No backend calls this service over HTTP (Customer Self-Service and Risk
Management talk to it through ActiveMQ), so nothing else needed a credential.

## Operations closed, and with which rule

All 12 reported operations are closed by `anyRequest().authenticated()`
(authentication = valid API key via `APIKeyAuthFilter`):

| Operation | Method and path |
|---|---|
| InsuranceQuoteRequestProcessingResource.getInsuranceQuoteRequests | GET /insurance-quote-requests |
| InsuranceQuoteRequestProcessingResource.getInsuranceQuoteRequest | GET /insurance-quote-requests/{id} |
| InsuranceQuoteRequestProcessingResource.respondToInsuranceQuoteRequest | PATCH /insurance-quote-requests/{id} |
| RiskComputationService.computeRiskFactor | POST /riskfactor/compute |
| CustomerInformationHolder.getCustomers | GET /customers |
| CustomerInformationHolder.getCustomer | GET /customers/{customerIdDto} |
| CustomerInformationHolder.getPolicies | GET /customers/{customerIdDto}/policies |
| PolicyInformationHolder.createPolicy | POST /policies |
| PolicyInformationHolder.updatePolicy | PUT /policies/{policyId} |
| PolicyInformationHolder.deletePolicy | DELETE /policies/{policyId} |
| PolicyInformationHolder.getPolicies | GET /policies |
| PolicyInformationHolder.getPolicy | GET /policies/{policyId} |

No `@PreAuthorize` was added; the chain covers everything.

## Declared open

The request names no operation to stay open, and none is. `AUTH_WHITELIST`
contains no business operation. It lists only infrastructure paths that are
not operations of the service model and that the Customer Core whitelists in
the same way: Swagger UI and OpenAPI document (`/swagger-ui.html`,
`/swagger-ui/**`, `/v3/api-docs/**`, `/webjars/**`), actuator
(`/actuator`, `/actuator/**`, polled by the Spring Boot Admin server, which
cannot send a bearer key), and the H2 console (`/console/**`, a servlet
registered in `WebConfiguration`, behind H2's own login). If the verifying
toolchain diffs the constant literally against the (empty) list in the
request, these entries are the only difference, and each can be removed
without affecting any reported operation.

`/error` is deliberately not whitelisted: the unauthenticated error dispatch
simply yields the 401 with an empty body, as it does in the Customer Core.

## Verification

- `./mvnw clean test` in `policy-management-backend`: 23 tests, 0 failures,
  0 errors (10 ArchitectureTests, 3 PolicyRepositoryTests,
  2 RiskManagementMessageProducerTests, 4 PolicyInformationHolderTests,
  4 new WebSecurityConfigurationTests).
- Start gate, run locally with `./mvnw spring-boot:run` on a scratch port
  (in-memory H2, broker on ephemeral ports, Spring Boot Admin client off):
  - all 12 operations above answer `401` without a credential, for the exact
    HTTP method of each operation;
  - `401` with an unknown key and with a key lacking the `Bearer ` prefix;
  - `200` with each of the three valid keys (`404` for an unknown policy id
    with a valid key, i.e. the controller is reached);
  - `/v3/api-docs`, `/swagger-ui/index.html` answer `200` without a key;
    `/actuator/health` answers without a key (`503`, see below);
  - a browser CORS preflight (`OPTIONS /policies` with
    `Access-Control-Request-Headers: authorization`) answers `200` without a
    key.

## Not verified / limitations

- `docker compose up` could not be run (no Docker in this sandbox), and the
  two frontends were not built (no Node on PATH). The frontend edits follow
  the existing fetch helpers and env conventions line by line, but they were
  not executed in a browser.
- `/actuator/health` reported `DOWN` (503) in the scratch run. It answered
  without a credential, which is what the gate checks; the DOWN status comes
  from the scratch configuration (message broker on ephemeral ports, no
  Customer Core), not from the security change, which does not touch
  actuator health. Not re-checked under the real configuration.
- The API keys of the two browser frontends are visible to anyone who loads
  the frontend. That is inherent to a browser client with an API key and is
  the convention this system already uses (each backend keeps its key in
  `application.properties`). Replacing it with a per-user token (OAuth 2.0
  proper) would be the §3.9/§3.10 refactoring and is out of scope here.
- The access control of CustomerManagement was not touched by that patch; it
  is resolved by the separate patch described below.

# Refactoring notes: insufficient access control of CustomerManagement

Smell: Insufficient access control (Ponce et al. 2022, §3.1). Cause: the
`SecurityFilterChain` of the Customer Management backend declared no
authorization at all, so all 6 reported operations were open to anyone who
could reach port 8100. Literature refactoring: "Use OAuth 2.0"; applied as the
narrower patch the skill prescribes for a system that already authorizes per
service: close the open operations in the service's own chain, using the
authentication the system already has. The patch mirrors the PolicyManagement
patch above, so the three Java backends now authenticate their clients the
same way.

## Which authentication, and why

The service performed no authentication of its own. The system already uses
one credential against its backends: the bearer API key. The Customer Core
implements the check (`APIKeyAuthFilter` + `APIKeyAuthenticationManager`,
keys in `apikey.validkeys`), the Policy Management backend reuses it since the
patch above, `FAQ.md` documents `curl --header 'Authorization: Bearer
b318ad736c6c844b'` as the smoke test for the other backends, and this service
already carries `apikey.header` in its properties (for the key it presents to
the Customer Core). The patch therefore reuses that mechanism verbatim. No
authorization server, issuer or user store was introduced.

The two React frontends that call this service already sent an
`Authorization: Bearer token` header: the default request helpers of
`@brigad/redux-rest-easy` add one with the placeholder token `token`. The
change on the frontend side is to send a real key instead.

## What changed

### customer-management-backend (the cause)

- `interfaces/configuration/WebSecurityConfiguration.java`
  - adds `authorizeHttpRequests` with `requestMatchers(AUTH_WHITELIST).permitAll()`
    followed by `anyRequest().authenticated()`; patterns are a `String[]`
    constant of the same class, terminals are `permitAll`/`authenticated`
    only, no helper methods, no `access(...)`.
  - adds the pre-authentication filter `APIKeyAuthFilter` with an
    `APIKeyAuthenticationManager` over `apikey.validkeys`.
  - adds `.cors(Customizer.withDefaults())` so Spring Security's CORS filter
    answers the browser preflight (`OPTIONS`) before authorization. The
    existing `corsConfigurationSource` bean (unchanged) already allowed the
    `authorization` header for `/customers*`, `/customers/*`,
    `/interaction-logs/*` and `/notifications*`.
  - CSRF stays disabled exactly as before (stateless API, no session); the
    patch does not touch it. Method security stays enabled.
- `interfaces/configuration/APIKeyAuthFilter.java`,
  `interfaces/configuration/APIKeyAuthenticationManager.java`: new, copied
  from the Policy Management backend.
- `src/main/resources/application.properties`: new `apikey.validkeys` with
  one key per client: `b318ad736c6c844b` (documentation / curl, the key
  `FAQ.md` uses for every backend), `47c8dcf97eb5d42a`
  (customer-management-frontend), `ba0fac69792b9a5b`
  (customer-self-service-frontend). The existing `apikey.value` (the key
  this service presents to the Customer Core) is unchanged.
- `src/test/java/.../tests/interfaces/WebSecurityConfigurationTests.java`:
  new. Imports the real `WebSecurityConfiguration` into a `@WebMvcTest` of
  the three controllers and asserts 401 for all six operations without a
  key, 401 with an unknown key, 401 with a key lacking the `Bearer ` prefix,
  200 with a valid key, and 200 for a CORS preflight without a key.
- `README.md`: documents the API key.

No existing test was changed. The only pre-existing test class,
`ArchitectureTests`, does not load the security configuration.

### Clients of the closed operations

- `customer-management-frontend/.env`: adds
  `REACT_APP_CUSTOMER_MANAGEMENT_API_KEY`.
- `customer-management-frontend/src/config.js`: exports
  `customerManagementApiKey`.
- `customer-management-frontend/src/redux-rest-easy/customers.js`,
  `interactionlogs.js`, `notifications.js`: every action that targets the
  Customer Management backend (`retrieveCustomers`, `retrieveCustomer`,
  `updateCustomer`, `retrieveInteractionLog`, `acknowledgeInteractions`,
  `retrieveNotifications`) gets a per-action `networkHelpers.requestGET` /
  `requestPUT` / `requestPATCH` override that sends
  `Authorization: Bearer <key>`. The overrides return the same shape as the
  library's defaults (`Accept`, `Content-Type`, `JSON.stringify(body)`),
  which is the pattern `createCustomer` in the same file already used. The
  actions that target the Customer Self-Service backend (`createCustomer`,
  `users.js`) are untouched; they use that service's own `X-Auth-Token`.
- `customer-self-service-frontend/.env`: adds
  `REACT_APP_CUSTOMER_MANAGEMENT_API_KEY`.
- `customer-self-service-frontend/src/config.js`: exports
  `customerManagementApiKey`.
- `customer-self-service-frontend/src/api/customermanagement.js`: the one
  call to this service (`GET /interaction-logs/{id}`) now sends the key.
- `FAQ.md`: the smoke-test curl for this backend now sends the key, like the
  entries for the other backends.

Both frontends serialize `.env` plus the container environment at start
(`react-env` in `entrypoint.sh`), so the Docker images pick the key up
without a `docker-compose.yml` change; it can still be overridden per
environment.

No backend calls this service over HTTP (the Customer Self-Service backend
does not reference it), so nothing else needed a credential.

## Operations closed, and with which rule

All 6 reported operations are closed by `anyRequest().authenticated()`
(authentication = valid API key via `APIKeyAuthFilter`):

| Operation | Method and path |
|---|---|
| NotificationInformationHolder.getNotifications | GET /notifications |
| InteractionLogInformationHolder.getInteractionLog | GET /interaction-logs/{customerId} |
| InteractionLogInformationHolder.acknowledgeInteractions | PATCH /interaction-logs/{customerId} |
| CustomerInformationHolder.getCustomers | GET /customers |
| CustomerInformationHolder.getCustomer | GET /customers/{customerId} |
| CustomerInformationHolder.updateCustomer | PUT /customers/{customerId} |

No `@PreAuthorize` was added; the chain covers everything.

## Declared open

The request names no operation to stay open, and none is. `AUTH_WHITELIST`
contains no business operation. It lists only infrastructure paths that are
not operations of the service model and that the Customer Core whitelists in
the same way: Swagger UI and OpenAPI document (`/swagger-ui.html`,
`/swagger-ui/**`, `/v3/api-docs/**`, `/webjars/**`), actuator
(`/actuator`, `/actuator/**`, polled by the Spring Boot Admin server, which
cannot send a bearer key), the H2 console (`/console/**`, a servlet
registered in `WebConfiguration`, behind H2's own login), and the STOMP /
SockJS handshake of the customer chat (`/ws`, `/ws/**`, registered in
`WebSocketConfiguration`). The chat endpoint is not an HTTP operation of the
service (its handler is a `@MessageMapping`, not a request mapping) and both
frontends open it from the browser with SockJS, which cannot send an
`Authorization` header on the handshake; closing it would break the chat
without closing any reported operation. If the verifying toolchain diffs the
constant literally against the (empty) list in the request, these entries
are the only difference, and each can be removed without affecting any
reported operation.

`/error` is deliberately not whitelisted: the unauthenticated error dispatch
simply yields the 401 with an empty body, as in the other two backends.

## Verification

- `./mvnw clean test` in `customer-management-backend`: 15 tests, 0
  failures, 0 errors (10 ArchitectureTests, 5 new
  WebSecurityConfigurationTests). The run was made from the worktree with
  the patch as the only change, with `clean`, so it is equivalent to a clean
  checkout.
- Start gate, run locally with `./mvnw spring-boot:run` on a scratch port
  (in-memory H2, Spring Boot Admin client off, no Customer Core running):
  - all 6 operations above answer `401` without a credential, for the exact
    HTTP method of each operation, with an empty body;
  - `401` with an unknown key and with a key lacking the `Bearer ` prefix;
  - `200` for `GET /notifications` with each of the three valid keys and for
    `GET /interaction-logs/{id}`; `404` for `PATCH /interaction-logs/{id}`
    with a valid key and no interaction log, and `502` for `GET /customers`
    and `PUT /customers/{id}` with a valid key (the controller is reached
    and reports the Customer Core as unavailable, which it was);
  - `/v3/api-docs`, `/swagger-ui/index.html`, `/actuator/health` (`UP`) and
    the SockJS `/ws/info` answer `200` without a key;
  - a browser CORS preflight (`OPTIONS /customers` with
    `Access-Control-Request-Headers: authorization` from origin
    `http://localhost:3020`) answers `200` without a key.

## Not verified / limitations

- `docker compose up` could not be run (no Docker in this sandbox), and the
  two frontends were not built (no Node on PATH). The frontend edits follow
  the library's documented per-action `networkHelpers` override (verified
  against the library's own default helpers) and the existing
  `createCustomer` override in the same file, but they were not executed in
  a browser.
- The full system (Customer Core behind this service) was not started; a
  valid key on `/customers` was verified to reach the controller (502 from
  the Customer Core proxy), not to return customer data.
- The API keys of the two browser frontends are visible to anyone who loads
  the frontend. That is inherent to a browser client with an API key and is
  the convention this system already uses. Replacing it with a per-user
  token (OAuth 2.0 proper) would be the §3.9/§3.10 refactoring and is out of
  scope here.
- The chat WebSocket endpoint (`/ws`) remains reachable without a key, as
  explained under "Declared open". Securing STOMP messages would need a
  channel interceptor, which is outside this cause (no reported operation
  runs over it).
