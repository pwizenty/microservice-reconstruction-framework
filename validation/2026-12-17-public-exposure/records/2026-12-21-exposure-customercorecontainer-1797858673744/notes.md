# Refactoring notes: Publicly accessible microservices → Add an API Gateway

Security smell §3.2 of Ponce et al. (2022), raised for the published ports of
`CustomerCoreContainer` and carrying every reachable node of the Compose
deployment. Refactoring applied: **Add an API Gateway**. The deployment now has
exactly one backend-facing entry point, an NGINX reverse proxy, and every
backend is reachable from outside only through it.

## What changed

| File | Change |
|---|---|
| `docker-compose.yml` | New service `gateway` (image `nginx:stable-alpine`, the only new published port `8000:80`). Every reported node's `ports:` replaced by `expose:`. Frontend `REACT_APP_*` / `VUE_APP_*` variables point at the gateway's routes. Backends get `SERVER_FORWARD_HEADERS_STRATEGY=framework`; Spring Boot Admin gets `SPRING_BOOT_ADMIN_CONTEXT_PATH=/spring-boot-admin` and its clients register at `http://spring-boot-admin:9000/spring-boot-admin`. Header comment updated. |
| `gateway/nginx.conf` | New. One `location` per backend the outside reaches, upstream by Compose service name, prefix stripped; WebSocket upgrade headers for SockJS/STOMP; `X-Forwarded-*` incl. `X-Forwarded-Prefix`; one `grpc_pass` location for the Risk Management gRPC service; cleartext HTTP/2 enabled on the single listener for it. |
| `risk-management-client/config.json` | gRPC port `50051` → `8000` (the gateway). |
| `risk-management-client/README.md` | Documents the default (gateway) and how to point the client at a directly started server. |
| `README.md` | Docker section documents the gateway and its routes. |

Not touched: Java and JavaScript sources, tests, Dockerfiles, Kubernetes
manifests, `customer-core/nginx-loadbalancing/docker-compose.yml` (a
demonstration deployment of Customer Core alone; its `proxy` is a reverse proxy
and its `app` is already `expose:` only), the frontends' `.env` files (defaults
for `npm start` without Docker), the backends' `application.properties`
(defaults for `mvn spring-boot:run` without Docker). The services' own
authorization, credentials and transport are out of scope and unchanged.

## Nodes unpublished and where each is reached now

All six reported nodes go behind the gateway; the request named none as to
stay reachable from the host, so none is bound to `127.0.0.1`.

| Node | Was | Now | Reached from the host via |
|---|---|---|---|
| CustomerCoreContainer (`customer-core`) | `8110:8110` | `expose: 8110` | `http://localhost:8000/customer-core/` |
| CustomerManagementBackendContainer (`customer-management-backend`) | `8100:8100` | `expose: 8100` | `http://localhost:8000/customer-management/` (incl. SockJS/STOMP at `/customer-management/ws`) |
| PolicyManagementBackendContainer (`policy-management-backend`) | `8090:8090`, `61613:61613`, `61616:61616` | `expose: 8090, 61613, 61616` | HTTP: `http://localhost:8000/policy-management/`. The ActiveMQ connectors (STOMP 61613, OpenWire 61616) are not routed: their only consumers, `risk-management-server` and `customer-self-service-backend`, are inside the Compose network and reach the broker by service name (`ACTIVEMQ_HOST=policy-management-backend`, `tcp://policy-management-backend:61616`). No client outside the deployment used them. |
| CustomerSelfServiceBackendContainer (`customer-self-service-backend`) | `8080:8080` | `expose: 8080` | `http://localhost:8000/customer-self-service/` |
| RiskManagementServerContainer (`risk-management-server`) | `50051:50051` | `expose: 50051` | gRPC through the gateway: `localhost:8000`, path `/riskmanagement.RiskManagement/*` (`grpc_pass` on the same listener, cleartext HTTP/2). Client outside the deployment: `risk-management-client`, whose `config.json` now points at port 8000. |
| SpringBootAdmin (`spring-boot-admin`) | `9000:9000` | `expose: 9000` | `http://localhost:8000/spring-boot-admin/` (the admin server itself serves under this context path, so the gateway passes the path through unchanged) |

## Routes the gateway declares

Probe each from the host with `curl -i`; the answer must be the service's own.

| Route | Backend | Expected answer at the bare prefix |
|---|---|---|
| `http://localhost:8000/customer-core/` | `customer-core:8110` | Spring's response for `/` (the service requires an API key: `401`, or Spring's JSON error body). Example resource: `http://localhost:8000/customer-core/customers?limit=1` with header `Authorization: Bearer b318ad736c6c844b` → customer JSON. |
| `http://localhost:8000/customer-management/` | `customer-management-backend:8100` | Spring's JSON error body for `/`. Example resource: `http://localhost:8000/customer-management/customers?limit=1` → customer JSON (no auth). |
| `http://localhost:8000/policy-management/` | `policy-management-backend:8090` | Spring's response for `/`. Example resource: `http://localhost:8000/policy-management/policies` with header `Authorization: Bearer 999ab497f8ec1052` → policy JSON. |
| `http://localhost:8000/customer-self-service/` | `customer-self-service-backend:8080` | Spring's response for `/`. Example resource: `http://localhost:8000/customer-self-service/cities/8640` with header `Authorization: Bearer b318ad736c6c844b` → city JSON. |
| `http://localhost:8000/spring-boot-admin/` | `spring-boot-admin:9000` | Spring Boot Admin's UI (HTML, `200`). |
| `http://localhost:8000/` | gateway itself | plain-text route listing (`200`). |

gRPC (not an HTTP route): from `risk-management-client`, `./riskmanager run /tmp/report.csv`
→ the gateway forwards `riskmanagement.RiskManagement/Trigger` to
`risk-management-server:50051`.

## Nodes kept published on the host, and why the request allows it

| Node | Port | Why |
|---|---|---|
| `gateway` (new) | `8000:80` | The entry point; role `gateway` from service and image name. |
| `customer-self-service-frontend` | `3000:80` | Role `frontend`: what a browser loads, reachable from outside by design. Its calls to the backends now go through the gateway (`REACT_APP_*` = `http://localhost:8000/<prefix>`). |
| `policy-management-frontend` | `3010:80` | Role `frontend`, as above (`VUE_APP_POLICY_MANAGEMENT_BACKEND` = `http://localhost:8000/policy-management`). |
| `customer-management-frontend` | `3020:80` | Role `frontend`, as above. `REACT_APP_POLICY_MANAGEMENT_FRONTEND` stays `http://localhost:3010`: it is a link to the other frontend, not a backend. |

The frontends were left published rather than moved behind the gateway, as the
skill's `frontends.md` recommends: putting single-page applications under a
prefix is a second change the request did not ask for and silently breaks their
routing. Their base URLs are injected at container start by `react-env`
(`entrypoint.sh` writes `__ENV.js`), so the Compose `environment` change is
sufficient and no frontend rebuild with different build arguments is needed;
`docker compose up --build` still rebuilds the images as usual.

## Design decisions

- **One listener, routes by path.** The gateway publishes port 8000 only. No
  backend port is forwarded one-to-one.
- **HATEOAS links keep working.** The backends build absolute links
  (pagination `_links.next/prev` used by the Policy Management frontend, the
  `address.change` link used by the Customer Self-Service frontend). The
  gateway sends `X-Forwarded-Host/Proto/Prefix`, and the backends run with
  `server.forward-headers-strategy=framework` (set via the Compose environment
  only, so local runs and tests are untouched). Spring's `ForwardedHeaderFilter`
  then produces links such as `http://localhost:8000/policy-management/customers?…`.
- **Spring Boot Admin under a context path** instead of a prefix strip, because
  its UI uses absolute asset and API paths. Context path and the clients'
  registration URL are both Compose environment variables.
- **gRPC through the gateway** rather than left internal, because the Risk
  Management client is a consumer outside the deployment. `http2 on;` on the
  cleartext listener lets nginx (≥ 1.25.1, which `nginx:stable-alpine` is)
  detect the HTTP/2 preface per connection, so HTTP/1.1 clients are unaffected.
- **Broker connectors stay internal** (see table above).
- **`nginx.conf` header handling.** All `proxy_set_header` directives sit at
  `server` level and none inside a `location`, because nginx does not merge
  them; the per-route prefix goes through a variable each location `set`s.
- **Rate limiting.** The Customer Self-Service backend's `RateLimitInterceptor`
  keys on `getRemoteAddr()`, which behind the gateway is the gateway's address
  for every client. For the local demo this is one client anyway; for a real
  deployment the limit belongs in the gateway (`limit_req`) or the interceptor
  must read `X-Forwarded-For`. Both are outside this smell's scope and left as
  is.

## Verification

Done in this worktree:

- `mvn test` for all four Spring Boot backends (customer-core,
  customer-management-backend, policy-management-backend,
  customer-self-service-backend): 57 tests, 0 failures, 0 errors. Run with the
  Surefire fork on JDK 21 (`-Djvm=…/microsoft-21.jdk/…/bin/java`); on this
  machine's default JDK 27 the suites fail before and after the patch because
  Mockito's Byte Buddy cannot instrument classes on that JDK, which is
  unrelated to the change. No Java or JavaScript source was modified, so the
  frontends and the Node services compile as before.
- `docker-compose.yml` parses; after the change exactly four services carry
  `ports:` (gateway, three frontends), the six reported services carry
  `expose:` only, no `network_mode`, no variables in port mappings, no other
  Compose file in the tree publishes any of them. Node count: 10 before the
  patch, 11 after (the gateway was added; nothing was removed).

Could not be verified here:

- `docker compose up --build`, the host-side probes of the routes above, the
  refused connections on the old ports, the SockJS chat/notifications through
  `/customer-management/ws`, Spring Boot Admin's UI and client registration
  under the context path, and the gRPC call through the gateway. The sandbox of
  this session does not permit Docker commands (`docker compose` needs an
  interactive approval that a non-interactive session cannot give), and no
  local `nginx` binary is available for `nginx -t`. The configuration was
  reviewed by hand against the skill's recipe and pitfalls.
- The frontends' `npm test` suites were not run; their sources are unchanged.
