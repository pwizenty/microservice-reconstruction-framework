# Refactoring notes: publicly accessible microservices → Add an API Gateway

Security smell §3.2 of Ponce et al. (2022), raised for the published ports of
`CustomerCoreContainer` and carrying every node of the Compose deployment that
was reachable from outside it. Refactoring applied: **Add an API Gateway**.
Exactly one component of the deployment is now reachable from outside apart
from the frontends a browser loads; every backend is reached through it.

## What changed

| File | Change |
| --- | --- |
| `docker-compose.yml` | New service `gateway` (image `nginx:stable-alpine`, the only new published port, `8000:80`). The six reported nodes lose their `ports:` and get `expose:` instead. Frontend base URLs now point at the gateway's routes. Four backends get `SERVER_FORWARD_HEADERS_STRATEGY=framework`; Spring Boot Admin gets `SPRING_BOOT_ADMIN_CONTEXT_PATH=/spring-boot-admin` and the backends' `SPRING_BOOT_ADMIN_CLIENT_URL` carries that path. |
| `gateway/nginx.conf` | New. The gateway's configuration: one `location` per backend, upstream by Compose service name, WebSocket upgrade headers for the chat, SSE-friendly proxying for Spring Boot Admin, a `grpc_pass` route for the Risk Management server on the same port (`http2 on`, h2c detected by preface). |
| `risk-management-client/index.js` | The `run` command takes `--host` and `--port`, defaulting to `config.json` (`localhost:50051`, the locally started server). Against the Compose deployment the client is run with `--port 8000`. |
| `README.md`, `FAQ.md`, `risk-management-client/README.md` | Documentation of the gateway routes and the client option. |
| `REFACTORING-NOTES.md` | This file. |

No Kubernetes manifest, no `.services`/`.data`/`.operation` file, no Java
source, no test and no credential or authorization configuration was touched.
The other two Compose files in the tree (`kubernetes/docker-compose.yml`, which
publishes nothing, and `customer-core/nginx-loadbalancing/docker-compose.yml`,
a stand-alone demonstration whose only published node is its own NGINX proxy)
are unchanged.

## Nodes unpublished, and where each is reached now

All six reported nodes go behind the gateway; the request named none as to
stay reachable from the host, so none is bound to `127.0.0.1`.

| Node | Was | Now | Reached from outside via |
| --- | --- | --- | --- |
| CustomerCoreContainer (`customer-core`) | `8110:8110` | `expose: 8110` | `http://localhost:8000/customer-core/` |
| CustomerManagementBackendContainer (`customer-management-backend`) | `8100:8100` | `expose: 8100` | `http://localhost:8000/customer-management/` (REST, and the SockJS/STOMP chat endpoint `/ws`) |
| PolicyManagementBackendContainer (`policy-management-backend`) | `8090:8090`, `61613:61613`, `61616:61616` | `expose: 8090, 61613, 61616` | REST: `http://localhost:8000/policy-management/`. The ActiveMQ connectors (STOMP 61613, OpenWire 61616) are not routed: their only consumers are `risk-management-server` (STOMP) and `customer-self-service-backend` (OpenWire), both inside the Compose network, reaching the broker by service name as before. No client outside the deployment used them. |
| CustomerSelfServiceBackendContainer (`customer-self-service-backend`) | `8080:8080` | `expose: 8080` | `http://localhost:8000/customer-self-service/` |
| RiskManagementServerContainer (`risk-management-server`) | `50051:50051` | `expose: 50051` | gRPC on `localhost:8000`, routed by the service path `/riskmanagement.RiskManagement/`. Its client outside the deployment is the `risk-management-client` CLI: `./riskmanager run --port 8000 /tmp/report.csv`. |
| SpringBootAdmin (`spring-boot-admin`) | `9000:9000` | `expose: 9000` | `http://localhost:8000/spring-boot-admin/`. Spring Boot Admin serves its UI and API under that context path, which is why the backends register at `http://spring-boot-admin:9000/spring-boot-admin` (the Compose-internal URL; the server-to-backend actuator calls stay inside the network). |

## Nodes that keep a published port, and why

| Node | Port | Why |
| --- | --- | --- |
| `gateway` (new, role reverse proxy / gateway) | `8000:80` | The deployment's entry point. |
| `customer-self-service-frontend` | `3000:80` | Role frontend; a browser loads it. Kept published as the request allows. Its backend calls go through the gateway (`REACT_APP_*` URLs, read at container start by `react-env`). |
| `policy-management-frontend` | `3010:80` | Same, `VUE_APP_POLICY_MANAGEMENT_BACKEND`. |
| `customer-management-frontend` | `3020:80` | Same, `REACT_APP_*`. `REACT_APP_POLICY_MANAGEMENT_FRONTEND` still points at the frontend on 3010, a link between two frontends, not a backend call. |

Node count before and after: 10 services in `docker-compose.yml` before, 11
after (the gateway added, nothing removed).

## Decisions

- **NGINX rather than a Spring Cloud Gateway.** No gateway existed in the
  deployment's own Compose file (the NGINX under `customer-core/nginx-loadbalancing`
  fronts one service of a demonstration file). An NGINX image is the smaller
  change: no new build, no new test suite, no new filter chain.
- **Frontends stay published.** The request allows it and the frontends are
  single-page applications whose routers would need a prefix to live behind
  the gateway; moving them is a second change the request did not ask for.
- **HATEOAS links.** The backends build absolute links from the request
  (`WebMvcLinkBuilder`), and the frontends follow them (`_links.next.href`,
  `_links["address.change"].href`). The gateway sends `X-Forwarded-Host`,
  `X-Forwarded-Proto` and `X-Forwarded-Prefix`, and the backends honour them
  (`SERVER_FORWARD_HEADERS_STRATEGY=framework`, Spring Boot's
  `ForwardedHeaderFilter`), so a link comes back as
  `http://localhost:8000/policy-management/policies?...` and resolves through
  the gateway. Set through Compose environment, so the services' own
  configuration and their tests are unchanged.
- **Spring Boot Admin under a prefix.** Spring Boot Admin's UI uses absolute
  paths, so it is served under `spring.boot.admin.context-path` rather than
  having the gateway strip a prefix. Set through Compose environment
  (`SPRING_BOOT_ADMIN_CONTEXT_PATH`) so the local `mvn spring-boot:run`
  workflow and the backends' `spring.boot.admin.client.url` defaults are
  untouched.
- **gRPC through the same port.** The gateway listens with `http2 on` on its
  one plain-text port; nginx (≥ 1.25.1, `nginx:stable-alpine` is 1.28) tells
  an h2c connection from an HTTP/1.1 one by the HTTP/2 preface, and the gRPC
  request is routed by its `/package.Service/` path like any other. One
  published port, no second door for gRPC.
- **The gRPC client keeps its local default.** `config.json` still says
  `localhost:50051`, which is where the server listens when started with
  `run_all_applications` (no Docker). `--port 8000` selects the gateway. The
  client's `commander` rejects unknown options, so the override is a declared
  option rather than an `nconf` argv key.
- **Local, non-Docker development is unaffected.** The frontends' `.env`
  files, the backends' `application.properties` and the `run_all_applications`
  scripts still use the direct ports; those apply when nothing is
  containerised, and are outside the Compose deployment the finding is about.

## Verification

Done in this worktree:

- Compose files re-read: `docker-compose.yml` publishes `8000:80` (gateway),
  `3000:80`, `3010:80`, `3020:80` (frontends) and nothing else; no
  `network_mode`, no variable in a port mapping, no override or second file
  that republishes a reported node.
- `risk-management-client`: `node index.js run --port 8000 /tmp/report.csv`
  parses, and attempts the connection on port 8000 (fails with `UNAVAILABLE`
  here because nothing listens, which is the expected result without the
  deployment running).
- Maven test suites of `customer-core`, `customer-management-backend`,
  `policy-management-backend`, `customer-self-service-backend` and
  `spring-boot-admin`: all pass (`mvn -B test` per module, run in sequence,
  exit code 0 for each: customer-core 26 tests, customer-management-backend
  10, policy-management-backend 19, customer-self-service-backend 12,
  spring-boot-admin has no tests; 0 failures, 0 errors, 0 skipped). The only JDK on this machine is Java 27,
  which the Byte Buddy version Mockito 5.11 ships with does not support
  (`Java 27 (71) is not supported by the current version of Byte Buddy`), so
  the suites were run with `-DargLine=-Dnet.bytebuddy.experimental=true`;
  the Dockerfiles build and test on Temurin 21, where the flag is not
  needed. No Java source, test or test resource was changed by this patch.

Could not be verified here:

- `docker compose up --build`: the Docker CLI is on this machine but the
  sandbox of this session does not allow running it. Consequently, not
  verified by running: that the gateway answers on `http://localhost:8000/`,
  that `curl http://localhost:8000/customer-management/customers?limit=1`
  returns customers, that the chat's SockJS upgrade passes through, that
  Spring Boot Admin's UI loads under `/spring-boot-admin/` and that the
  backends register there, that `./riskmanager run --port 8000` receives a
  report, and that a direct `curl http://localhost:8110/` from the host is
  refused. `gateway/nginx.conf` could likewise not be checked with `nginx -t`
  (no local nginx; the Docker image could not be run).
