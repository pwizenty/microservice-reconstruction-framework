# Security smells

Detected in 5 microservice(s) of the selected service models and the models they import.

Six smells are judged. *Findings* below counts §3.7, one per channel, from the service models; the credential rows count §3.6, one per property and node, from the operation model; the operation rows count §3.1, one per operation, from the service models; the node rows count §3.2, one per node, from the operation model; the service rows count §3.8, one per service, from the service models; the authorization rows count §3.10 over the whole system, from the edge nodes of the operation model and the service models.

| | |
|---|---|
| Findings | 11 |
| Root causes behind them | 4 |
| Channels judged protected | 0 |
| Channels encrypted but not mutually authenticated | 0 |
| Channels that could not be judged | 0 |
| Services with no fact about a channel | 0 |
| Credentials kept in the repository | 12 |
| Credentials referenced from the environment | 0 |
| Credentials that could not be judged | 0 |
| Nodes with no credential fact | 3 |
| Operations anyone may invoke | 18 |
| Operations judged guarded | 15 |
| Operations open on purpose | 4 |
| Operations that could not be judged | 0 |
| Services with no access-control fact | 1 |
| Nodes reachable from outside | 6 |
| Nodes reachable from outside by role | 1 |
| Nodes reachable from the host alone | 0 |
| Nodes publishing nothing | 1 |
| Nodes whose exposure could not be judged | 0 |
| Nodes with no exposure fact | 0 |
| Deployment nodes judged for exposure | 8 |
| Services accepting unauthenticated requests | 3 |
| Services with mutual TLS but no request check | 0 |
| Services with a request check over an unauthenticated transport | 1 |
| Services called by no other service and checking nothing | 2 |
| Services judged authenticated | 1 |
| Services whose authentication could not be judged | 0 |
| Services with no authentication fact | 1 |
| Callers not sending what the callee demands | 0 |
| Authorization of the system | not applicable, no edge enforces |
| Services trusting the edge alone | 0 |
| Services checking requests themselves | 2 |
| Edge nodes enforcing authorization | 0 of 1 |
| Services with no authorization fact | 1 |
| Deployment nodes deploying no reconstructed microservice | 2 |

## Non-Secured Service-to-Service Communications

Ponce et al. (2022) §3.7. The smell holds whenever two microservices interact without a secure channel, *even if they are within the same network*. Suggested refactoring: **Use Mutual TLS** — mutual rather than plain TLS, because it also authenticates the peers.

### CustomerManagement → CustomerCore

- **Channel:** call to CustomerCore
- **Why:** the call uses http, which does not protect the channel
- **Refactoring:** Use Mutual TLS
- **Evidence, as the models state it:**
  - `@javaWithSpring::_aspects.ServiceCall(target = "CustomerCore", targetKind = "SERVICE", scheme = "http", ^technology = "Feign")`
  - `@javaWithSpring::_aspects.ServerEndpoint(connector = "server", port = "8110", ^protocol = "http", tlsEnabled = false)`

### CustomerSelfService → PolicyManagement

- **Channel:** queue insurance-quote-request-event-queue
- **Why:** the broker is reached over tcp, which does not protect the channel
- **Refactoring:** Use Mutual TLS
- **Evidence, as the models state it:**
  - `@javaWithSpring::_aspects.MessageChannel(role = "producer", queue = "insurance-quote-request-event-queue", target = "PolicyManagement", broker = "activemq", scheme = "tcp", transport = "plaintext")`

### CustomerSelfService → PolicyManagement

- **Channel:** queue customer-decision-event-queue
- **Why:** the broker is reached over tcp, which does not protect the channel
- **Refactoring:** Use Mutual TLS
- **Evidence, as the models state it:**
  - `@javaWithSpring::_aspects.MessageChannel(role = "producer", queue = "customer-decision-event-queue", target = "PolicyManagement", broker = "activemq", scheme = "tcp", transport = "plaintext")`

### CustomerSelfService → CustomerCore

- **Channel:** call to CustomerCore
- **Why:** the call uses http, which does not protect the channel
- **Refactoring:** Use Mutual TLS
- **Evidence, as the models state it:**
  - `@javaWithSpring::_aspects.ServiceCall(target = "CustomerCore", targetKind = "SERVICE", scheme = "http", ^technology = "RestTemplate")`
  - `@javaWithSpring::_aspects.ServerEndpoint(connector = "server", port = "8110", ^protocol = "http", tlsEnabled = false)`

### PolicyManagement → RiskManagement

- **Channel:** queue newpolicies
- **Why:** the broker is reached over tcp, which does not protect the channel
- **Refactoring:** Use Mutual TLS
- **Evidence, as the models state it:**
  - `@javaWithSpring::_aspects.MessageChannel(role = "producer", queue = "newpolicies", target = "RiskManagement", broker = "activemq", scheme = "tcp", transport = "plaintext")`

### PolicyManagement → CustomerSelfService

- **Channel:** queue insurance-quote-response-event-queue
- **Why:** the broker is reached over tcp, which does not protect the channel
- **Refactoring:** Use Mutual TLS
- **Evidence, as the models state it:**
  - `@javaWithSpring::_aspects.MessageChannel(role = "producer", queue = "insurance-quote-response-event-queue", target = "CustomerSelfService", broker = "activemq", scheme = "tcp", transport = "plaintext")`

### PolicyManagement → CustomerSelfService

- **Channel:** queue insurance-quote-expired-event-queue
- **Why:** the broker is reached over tcp, which does not protect the channel
- **Refactoring:** Use Mutual TLS
- **Evidence, as the models state it:**
  - `@javaWithSpring::_aspects.MessageChannel(role = "producer", queue = "insurance-quote-expired-event-queue", target = "CustomerSelfService", broker = "activemq", scheme = "tcp", transport = "plaintext")`

### PolicyManagement → CustomerSelfService

- **Channel:** queue policy-created-event-queue
- **Why:** the broker is reached over tcp, which does not protect the channel
- **Refactoring:** Use Mutual TLS
- **Evidence, as the models state it:**
  - `@javaWithSpring::_aspects.MessageChannel(role = "producer", queue = "policy-created-event-queue", target = "CustomerSelfService", broker = "activemq", scheme = "tcp", transport = "plaintext")`

### PolicyManagement → CustomerCore

- **Channel:** call to CustomerCore
- **Why:** the call uses http, which does not protect the channel
- **Refactoring:** Use Mutual TLS
- **Evidence, as the models state it:**
  - `@javaWithSpring::_aspects.ServiceCall(target = "CustomerCore", targetKind = "SERVICE", scheme = "http", ^technology = "RestTemplate")`
  - `@javaWithSpring::_aspects.ServerEndpoint(connector = "server", port = "8110", ^protocol = "http", tlsEnabled = false)`

### an unidentified peer → RiskManagement

- **Channel:** gRPC endpoint on 0.0.0.0:50051
- **Why:** the endpoint is bound without TLS, so it is reached over plaintext by whatever is on the network with it, and no reconstructed microservice calls it
- **Refactoring:** Use Mutual TLS
- **Evidence, as the models state it:**
  - `@javaWithSpring::_aspects.GrpcServer(host = "0.0.0.0", port = "50051", transportSecurity = "plaintext")`

### RiskManagement → the activemq broker

- **Channel:** queue newpolicies over stomp
- **Why:** the service reaches the broker over stomp, which does not protect the channel
- **Refactoring:** Use Mutual TLS
- **Evidence, as the models state it:**
  - `@javaWithSpring::_aspects.MessageQueue(broker = "activemq", host = "localhost", port = "61613", queue = "newpolicies", scheme = "stomp", credentialsConfigured = "true", transportSecurity = "plaintext")`

### What has to change

11 finding(s) come from 4 cause(s). A cause is the unit a refactoring acts on, because mutual TLS has to be applied to both ends of every channel it covers at once.

The cause's id is quoted so that a verification can ask whether
*this* cause still has findings, rather than only whether the
total fell.

- **the connectors of CustomerCore** (`endpoint:CustomerCore`) — 3 finding(s)
- **the activemq broker, reached over tcp** (`broker:activemq:tcp`) — 6 finding(s)
- **the connectors of RiskManagement** (`endpoint:RiskManagement`) — 1 finding(s)
- **the activemq broker, reached over stomp** (`broker:activemq:stomp`) — 1 finding(s)

## Hardcoded secrets

Ponce et al. (2022), §3.6. A credential kept in plain form in the configuration or the repository rather than in a secret store. Suggested refactoring: **Encrypt Secrets at Rest**.

Every entry below names a property and never its value. The reconstruction carries no value: a report that quoted the password would publish it into one more place than the repository already does.

12 credential(s) shipped by 5 node(s) are stated in the repository. A credential is counted once per node that ships it: two containers built from one service carry it twice.

| Node | Property | Kind | Profile |
|---|---|---|---|
| CustomerCoreContainer | `apikey.validkeys` | apiKey | - |
| CustomerCoreContainer | `spring.datasource.password` | database | - |
| CustomerManagementBackendContainer | `apikey.value` | apiKey | - |
| CustomerManagementBackendContainer | `spring.datasource.password` | database | - |
| PolicyManagementBackendContainer | `apikey.value` | apiKey | - |
| PolicyManagementBackendContainer | `spring.activemq.password` | broker | - |
| PolicyManagementBackendContainer | `spring.datasource.password` | database | - |
| CustomerSelfServiceBackendContainer | `apikey.value` | apiKey | - |
| CustomerSelfServiceBackendContainer | `spring.activemq.password` | broker | - |
| CustomerSelfServiceBackendContainer | `spring.datasource.password` | database | - |
| AppContainer | `apikey.validkeys` | apiKey | - |
| AppContainer | `spring.datasource.password` | database | - |

### What has to change

12 finding(s) come from 3 cause(s). A cause is one store: moving every database password of a system into a secret store is one piece of work however many services declare one.

- **the apiKey credentials, kept in the repository** (`credential:apiKey`) - 5 finding(s) on 5 node(s)
- **the database credentials, kept in the repository** (`credential:database`) - 5 finding(s) on 5 node(s)
- **the broker credentials, kept in the repository** (`credential:broker`) - 2 finding(s) on 2 node(s)

### Evidence, as the models state it

- **CustomerCoreContainer** — `deploymentBase::_aspects.ConfiguredCredential(property = "apikey.validkeys", kind = "apiKey", valueForm = "literal");`
- **CustomerCoreContainer** — `deploymentBase::_aspects.ConfiguredCredential(property = "spring.datasource.password", kind = "database", valueForm = "literal");`
- **CustomerManagementBackendContainer** — `deploymentBase::_aspects.ConfiguredCredential(property = "apikey.value", kind = "apiKey", valueForm = "literal");`
- **CustomerManagementBackendContainer** — `deploymentBase::_aspects.ConfiguredCredential(property = "spring.datasource.password", kind = "database", valueForm = "literal");`
- **PolicyManagementBackendContainer** — `deploymentBase::_aspects.ConfiguredCredential(property = "apikey.value", kind = "apiKey", valueForm = "literal");`
- **PolicyManagementBackendContainer** — `deploymentBase::_aspects.ConfiguredCredential(property = "spring.activemq.password", kind = "broker", valueForm = "literal");`
- **PolicyManagementBackendContainer** — `deploymentBase::_aspects.ConfiguredCredential(property = "spring.datasource.password", kind = "database", valueForm = "literal");`
- **CustomerSelfServiceBackendContainer** — `deploymentBase::_aspects.ConfiguredCredential(property = "apikey.value", kind = "apiKey", valueForm = "literal");`
- **CustomerSelfServiceBackendContainer** — `deploymentBase::_aspects.ConfiguredCredential(property = "spring.activemq.password", kind = "broker", valueForm = "literal");`
- **CustomerSelfServiceBackendContainer** — `deploymentBase::_aspects.ConfiguredCredential(property = "spring.datasource.password", kind = "database", valueForm = "literal");`
- **AppContainer** — `deploymentBase::_aspects.ConfiguredCredential(property = "apikey.validkeys", kind = "apiKey", valueForm = "literal");`
- **AppContainer** — `deploymentBase::_aspects.ConfiguredCredential(property = "spring.datasource.password", kind = "database", valueForm = "literal");`

### No credential fact at all

These nodes of the deployment carry no `ConfiguredCredential`. That is not a statement that they ship no credential: a node whose configuration was never read looks exactly the same in the models, and an infrastructure node's configuration is never read.

- RiskManagementServerContainer (deploys RiskManagement)
- SpringBootAdmin (infrastructure)
- Proxy (infrastructure)

## Insufficient access control

Ponce et al. (2022), §3.1. A microservice that does not restrict who may invoke which of its operations, so any caller that reaches it may do anything it offers. Suggested refactoring: **Use OAuth 2.0** - access control enacted and verifiable per request.

Judged per operation from the service's filter chain and the operation's own annotation, the first matching rule deciding as Spring decides. An operation a named constant opens is listed as a declared exception, not as a finding: that is a decision someone wrote down, and the sum of the exceptions is the attack surface the system admits to.

18 operation(s) of 2 service(s) may be invoked by anyone who reaches the service.

| Service | Operation | Method | Path | Why |
|---|---|---|---|---|
| CustomerManagement | NotificationInformationHolder.getNotifications | GET | `/notifications` | the service's filter chain declares no authorization, so every request is permitted |
| CustomerManagement | InteractionLogInformationHolder.getInteractionLog | GET | `/interaction-logs/{customerId}` | the service's filter chain declares no authorization, so every request is permitted |
| CustomerManagement | InteractionLogInformationHolder.acknowledgeInteractions | PATCH | `/interaction-logs/{customerId}` | the service's filter chain declares no authorization, so every request is permitted |
| CustomerManagement | CustomerInformationHolder.getCustomers | GET | `/customers` | the service's filter chain declares no authorization, so every request is permitted |
| CustomerManagement | CustomerInformationHolder.getCustomer | GET | `/customers/{customerId}` | the service's filter chain declares no authorization, so every request is permitted |
| CustomerManagement | CustomerInformationHolder.updateCustomer | PUT | `/customers/{customerId}` | the service's filter chain declares no authorization, so every request is permitted |
| PolicyManagement | InsuranceQuoteRequestProcessingResource.getInsuranceQuoteRequests | GET | `/insurance-quote-requests` | the service's filter chain declares no authorization, so every request is permitted |
| PolicyManagement | InsuranceQuoteRequestProcessingResource.getInsuranceQuoteRequest | GET | `/insurance-quote-requests/{id}` | the service's filter chain declares no authorization, so every request is permitted |
| PolicyManagement | InsuranceQuoteRequestProcessingResource.respondToInsuranceQuoteRequest | PATCH | `/insurance-quote-requests/{id}` | the service's filter chain declares no authorization, so every request is permitted |
| PolicyManagement | RiskComputationService.computeRiskFactor | POST | `/riskfactor/compute` | the service's filter chain declares no authorization, so every request is permitted |
| PolicyManagement | CustomerInformationHolder.getCustomers | GET | `/customers` | the service's filter chain declares no authorization, so every request is permitted |
| PolicyManagement | CustomerInformationHolder.getCustomer | GET | `/customers/{customerIdDto}` | the service's filter chain declares no authorization, so every request is permitted |
| PolicyManagement | CustomerInformationHolder.getPolicies | GET | `/customers/{customerIdDto}/policies` | the service's filter chain declares no authorization, so every request is permitted |
| PolicyManagement | PolicyInformationHolder.createPolicy | POST | `/policies` | the service's filter chain declares no authorization, so every request is permitted |
| PolicyManagement | PolicyInformationHolder.updatePolicy | PUT | `/policies/{policyId}` | the service's filter chain declares no authorization, so every request is permitted |
| PolicyManagement | PolicyInformationHolder.deletePolicy | DELETE | `/policies/{policyId}` | the service's filter chain declares no authorization, so every request is permitted |
| PolicyManagement | PolicyInformationHolder.getPolicies | GET | `/policies` | the service's filter chain declares no authorization, so every request is permitted |
| PolicyManagement | PolicyInformationHolder.getPolicy | GET | `/policies/{policyId}` | the service's filter chain declares no authorization, so every request is permitted |

### What has to change

18 finding(s) come from 2 cause(s). A cause is one service's filter chain: closing the operations that fell through it and stating the deliberate exceptions as such is one piece of work however many operations are open.

- **the access control of CustomerManagement** (`access:CustomerManagement`) - 6 operation(s)
- **the access control of PolicyManagement** (`access:PolicyManagement`) - 12 operation(s)

### Evidence, as the models state it

- **CustomerManagement.NotificationInformationHolder.getNotifications**
  - `@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)`
- **CustomerManagement.InteractionLogInformationHolder.getInteractionLog**
  - `@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)`
- **CustomerManagement.InteractionLogInformationHolder.acknowledgeInteractions**
  - `@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)`
- **CustomerManagement.CustomerInformationHolder.getCustomers**
  - `@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)`
- **CustomerManagement.CustomerInformationHolder.getCustomer**
  - `@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)`
- **CustomerManagement.CustomerInformationHolder.updateCustomer**
  - `@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)`
- **PolicyManagement.InsuranceQuoteRequestProcessingResource.getInsuranceQuoteRequests**
  - `@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)`
- **PolicyManagement.InsuranceQuoteRequestProcessingResource.getInsuranceQuoteRequest**
  - `@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)`
- **PolicyManagement.InsuranceQuoteRequestProcessingResource.respondToInsuranceQuoteRequest**
  - `@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)`
- **PolicyManagement.RiskComputationService.computeRiskFactor**
  - `@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)`
- **PolicyManagement.CustomerInformationHolder.getCustomers**
  - `@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)`
- **PolicyManagement.CustomerInformationHolder.getCustomer**
  - `@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)`
- **PolicyManagement.CustomerInformationHolder.getPolicies**
  - `@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)`
- **PolicyManagement.PolicyInformationHolder.createPolicy**
  - `@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)`
- **PolicyManagement.PolicyInformationHolder.updatePolicy**
  - `@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)`
- **PolicyManagement.PolicyInformationHolder.deletePolicy**
  - `@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)`
- **PolicyManagement.PolicyInformationHolder.getPolicies**
  - `@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)`
- **PolicyManagement.PolicyInformationHolder.getPolicy**
  - `@javaWithSpring::_aspects.SecurityFilterChain(authorization = "none", csrfDisabled = true, methodSecurity = true)`

### Open on purpose

Not findings: each of these is opened by a rule whose pattern comes from a named constant of the service's configuration - a decision somebody wrote down. Listed because the list is the attack surface the system admits to, and whether it is the right list is a review question the detection cannot answer.

- CustomerSelfService.Authentication.authenticationRequest (POST /auth): the rule for /auth/** opens it on purpose: the pattern comes from a named constant of the configuration
- CustomerSelfService.Authentication.signupUser (POST /auth/signup): the rule for /auth/** opens it on purpose: the pattern comes from a named constant of the configuration
- CustomerSelfService.InsuranceQuoteRequestCoordinator.getInsuranceQuoteRequests (GET /insurance-quote-requests): the rule for /insurance-quote-requests opens it on purpose: the pattern comes from a named constant of the configuration
- CustomerSelfService.CityReferenceDataHolder.getCitiesForPostalCode (GET /cities/{postalCode}): the rule for /cities/** opens it on purpose: the pattern comes from a named constant of the configuration

### Judged guarded

- CustomerCore.CustomerInformationHolder.getCustomers (GET /customers): the rule for any other request grants authenticated
- CustomerCore.CustomerInformationHolder.getCustomer (GET /customers/{ids}): the rule for any other request grants authenticated
- CustomerCore.CustomerInformationHolder.updateCustomer (PUT /customers/{customerId}): the rule for any other request grants authenticated
- CustomerCore.CustomerInformationHolder.changeAddress (PUT /customers/{customerId}/address): the rule for any other request grants authenticated
- CustomerCore.CustomerInformationHolder.createCustomer (POST /customers): the rule for any other request grants authenticated
- CustomerCore.CityReferenceDataHolder.getCitiesForPostalCode (GET /cities/{postalCode}): the rule for any other request grants authenticated
- CustomerCore.OldCustomerInformationHolder.getCustomer (GET /getCustomers/{ids}): the rule for any other request grants authenticated
- CustomerSelfService.UserInformationHolder.getCurrentUser (GET /user): guarded on the operation by @preAuthorize(isAuthenticated())
- CustomerSelfService.InsuranceQuoteRequestCoordinator.getInsuranceQuoteRequest (GET /insurance-quote-requests/{insuranceQuoteRequestId}): guarded on the operation by @preAuthorize(isAuthenticated())
- CustomerSelfService.InsuranceQuoteRequestCoordinator.createInsuranceQuoteRequest (POST /insurance-quote-requests): guarded on the operation by @preAuthorize(isAuthenticated())
- CustomerSelfService.InsuranceQuoteRequestCoordinator.respondToInsuranceQuote (PATCH /insurance-quote-requests/{id}): guarded on the operation by @preAuthorize(isAuthenticated())
- CustomerSelfService.CustomerInformationHolder.changeAddress (PUT /customers/{customerId}/address): guarded on the operation by @preAuthorize(isAuthenticated())
- CustomerSelfService.CustomerInformationHolder.getCustomer (GET /customers/{customerId}): guarded on the operation by @preAuthorize(isAuthenticated())
- CustomerSelfService.CustomerInformationHolder.registerCustomer (POST /customers): guarded on the operation by @preAuthorize(isAuthenticated())
- CustomerSelfService.CustomerInformationHolder.getInsuranceQuoteRequests (GET /customers/{customerId}/insurance-quote-requests): guarded on the operation by @preAuthorize(isAuthenticated())

### No access-control fact at all

These services carry no `SecurityFilterChain`. That is not a statement that they authorize nothing: a service that authorizes through something the reconstruction does not read - a Node router, a gateway in front of it - looks exactly the same in the models.

- RiskManagement

## Publicly accessible microservices

Ponce et al. (2022), §3.2. A microservice that should be reachable only from inside the application can be invoked from outside it. Suggested refactoring: **Add an API Gateway** - exactly one component reachable from outside, everything else only through it.

Judged per node of the deployment from what its Compose service publishes and what the node is for: a port bound on every interface of the host is the smell unless the node is the entry point by role - a gateway, a reverse proxy, a frontend. The verdict is about the Compose deployment only; a Kubernetes deployment of the same system is not read.

6 node(s) are reachable from outside the deployment and are not its entry point. The deployment already has an entry point; the refactoring routes through it.

| Node | Role | Published | Deploys | Why |
|---|---|---|---|---|
| CustomerCoreContainer | unclassified | 8110->8110 | CustomerCore | publishes 8110->8110 on every interface of the host, and its role (unclassified) is not the deployment's entry point |
| CustomerManagementBackendContainer | unclassified | 8100->8100 | CustomerManagement | publishes 8100->8100 on every interface of the host, and its role (unclassified) is not the deployment's entry point |
| PolicyManagementBackendContainer | unclassified | 8090->8090, 61613->61613, 61616->61616 | PolicyManagement | publishes 8090->8090, 61613->61613, 61616->61616 on every interface of the host, and its role (unclassified) is not the deployment's entry point |
| CustomerSelfServiceBackendContainer | unclassified | 8080->8080 | CustomerSelfService | publishes 8080->8080 on every interface of the host, and its role (unclassified) is not the deployment's entry point |
| RiskManagementServerContainer | unclassified | 50051->50051 | RiskManagement | publishes 50051->50051 on every interface of the host, and its role (unclassified) is not the deployment's entry point |
| SpringBootAdmin | monitoring | 9000->9000 | - | publishes 9000->9000 on every interface of the host, and its role (monitoring) is not the deployment's entry point |

### What has to change

6 finding(s) come from 6 cause(s). A cause is one node's published ports, because that is where the Compose file states them; the refactoring is nevertheless one change for the deployment, and a proposal carries every cause.

- **the published ports of CustomerCoreContainer** (`exposure:CustomerCoreContainer`) - 1 mapping(s)
- **the published ports of CustomerManagementBackendContainer** (`exposure:CustomerManagementBackendContainer`) - 1 mapping(s)
- **the published ports of PolicyManagementBackendContainer** (`exposure:PolicyManagementBackendContainer`) - 3 mapping(s)
- **the published ports of CustomerSelfServiceBackendContainer** (`exposure:CustomerSelfServiceBackendContainer`) - 1 mapping(s)
- **the published ports of RiskManagementServerContainer** (`exposure:RiskManagementServerContainer`) - 1 mapping(s)
- **the published ports of SpringBootAdmin** (`exposure:SpringBootAdmin`) - 1 mapping(s)

### Evidence, as the models state it

- **CustomerCoreContainer**
  - `deploymentBase::_aspects.NodeExposure(exposure = "published");`
  - `deploymentBase::_aspects.NodeRole(role = "unclassified");`
  - `deploymentBase::_aspects.PublishedPort(containerPort = "8110", publishedPort = "8110", exposure = "published");`
- **CustomerManagementBackendContainer**
  - `deploymentBase::_aspects.NodeExposure(exposure = "published");`
  - `deploymentBase::_aspects.NodeRole(role = "unclassified");`
  - `deploymentBase::_aspects.PublishedPort(containerPort = "8100", publishedPort = "8100", exposure = "published");`
- **PolicyManagementBackendContainer**
  - `deploymentBase::_aspects.NodeExposure(exposure = "published");`
  - `deploymentBase::_aspects.NodeRole(role = "unclassified");`
  - `deploymentBase::_aspects.PublishedPort(containerPort = "8090", publishedPort = "8090", exposure = "published");`
  - `deploymentBase::_aspects.PublishedPort(containerPort = "61613", publishedPort = "61613", exposure = "published");`
  - `deploymentBase::_aspects.PublishedPort(containerPort = "61616", publishedPort = "61616", exposure = "published");`
- **CustomerSelfServiceBackendContainer**
  - `deploymentBase::_aspects.NodeExposure(exposure = "published");`
  - `deploymentBase::_aspects.NodeRole(role = "unclassified");`
  - `deploymentBase::_aspects.PublishedPort(containerPort = "8080", publishedPort = "8080", exposure = "published");`
- **RiskManagementServerContainer**
  - `deploymentBase::_aspects.NodeExposure(exposure = "published");`
  - `deploymentBase::_aspects.NodeRole(role = "unclassified");`
  - `deploymentBase::_aspects.PublishedPort(containerPort = "50051", publishedPort = "50051", exposure = "published");`
- **SpringBootAdmin**
  - `deploymentBase::_aspects.NodeExposure(exposure = "published");`
  - `deploymentBase::_aspects.NodeRole(role = "monitoring");`
  - `deploymentBase::_aspects.PublishedPort(containerPort = "9000", publishedPort = "9000", exposure = "published");`

### Reachable from outside by design

Not findings: each of these is published because of what it is - the gateway, a reverse proxy, a frontend a browser loads. Listed because the paper's refactoring says this list should hold exactly one component, and whether it does is a review question.

- Proxy (reverseProxy): 80->80

### Publishing nothing

- AppContainer (unclassified)

## Unauthenticated traffic

Ponce et al. (2022), §3.8. A microservice accepts a request without establishing who sent it, from outside the application or from another of its microservices. Suggested refactorings: **Use Mutual TLS and Use OpenID Connect** - and the paper says both apply, so a service is clean only with both halves: a transport that authenticates the peer, and a check on the request itself.

Judged per service from what its connectors demand of a client (`clientAuth`, the fact §3.7 reads), what its security chain checks on the request (`RequestAuthentication`), and whether another reconstructed microservice calls it (`ServiceCall`). The paper assigns mutual TLS to the traffic between microservices and OpenID Connect to the user context, so a service no other service calls is judged on the request half alone: its clients hold no client certificate, and their TLS is a fact the models do not carry. A service whose chain registers no check carries `mechanism = none`, which is a fact; a service with no `RequestAuthentication` at all was not looked at and is listed apart. The paths §3.1 lists as open on purpose stay open under a check and are not repeated here.

3 service(s) accept requests without establishing who sent them.

| Service | Called by a service | Transport | Request | Missing | Why |
|---|---|---|---|---|---|
| CustomerCore | yes | clientAuth none | apiKey | transport | the request is checked by apiKey, but a connector does not authenticate the calling service (clientAuth = none) - the paper requires both between microservices |
| CustomerManagement | no | clientAuth none | none | request | nothing checks the request, and no reconstructed microservice calls the service, so its clients are the system's users and no service-to-service transport stands in |
| PolicyManagement | no | clientAuth none | none | request | nothing checks the request, and no reconstructed microservice calls the service, so its clients are the system's users and no service-to-service transport stands in |

### What has to change

3 finding(s) come from 3 cause(s). A cause is one service's request authentication; the transport half of a cause is §3.7's cause for the same service, named beside it, because a patch that secures the channel and a patch that checks the request are two pieces of work on one door.

- **the request authentication of CustomerCore** (`authentication:CustomerCore`) - missing transport; transport half `endpoint:CustomerCore`
- **the request authentication of CustomerManagement** (`authentication:CustomerManagement`) - missing request; called by no reconstructed service
- **the request authentication of PolicyManagement** (`authentication:PolicyManagement`) - missing request; called by no reconstructed service

### Evidence, as the models state it

- **CustomerCore**
  - `@javaWithSpring::_aspects.RequestAuthentication(mechanism = "apiKey", filter = "APIKeyAuthFilter", headerProperty = "apikey.header", keySetProperty = "apikey.validkeys", scope = "allRequests", enforcement = "local")`
  - `@javaWithSpring::_aspects.ServerEndpoint(connector = "server", port = "8110", ^protocol = "http", tlsEnabled = false)`
- **CustomerManagement**
  - `@javaWithSpring::_aspects.RequestAuthentication(mechanism = "none", scope = "allRequests")`
  - `@javaWithSpring::_aspects.ServerEndpoint(connector = "server", port = "8100", ^protocol = "http", tlsEnabled = false)`
- **PolicyManagement**
  - `@javaWithSpring::_aspects.RequestAuthentication(mechanism = "none", scope = "allRequests")`
  - `@javaWithSpring::_aspects.ServerEndpoint(connector = "server", port = "8090", ^protocol = "http", tlsEnabled = false)`

### Judged authenticated

- CustomerSelfService (request: bearerToken (`AuthenticationTokenFilter`); transport: clientAuth none; called by no reconstructed service): the request is checked by bearerToken; no reconstructed microservice calls the service, so the transport half is its clients' TLS, which the models do not carry

### No authentication fact at all

These services carry no `RequestAuthentication`. That is not a statement that they check nothing: a service that authenticates through something the reconstruction does not read - a Node middleware, a gateway in front of it - looks exactly the same in the models.

- RiskManagement

## Centralized authorization

Ponce et al. (2022), §3.10. The application handles authorization only centrally, typically at the edge, while the microservices behind it enact no authorization control of their own: they trust the gateway on its identity alone - the confused deputy - and the edge is the one point whose compromise compromises all of them. Suggested refactoring: **Use Decentralized Authorization** - token-based authorization enforced by each microservice, with a dedicated authorization server as the issuer. Central issuing is part of the cure; central-only enforcement is the smell.

Judged once, over both models: what each gateway or reverse proxy enforces (`EdgeAuthorization`, read from the edge's own configuration) against whether each service checks requests itself (`RequestAuthentication`, the fact §3.8 reads; a service that introspects a token at an authority still checks). Where no edge enforces, nothing is central, and a service that checks nothing is §3.8's and §3.1's finding rather than this one. An edge whose configuration the repository does not hold withholds the verdict.

No finding: the system's authorization is **not applicable, no edge enforces** - no edge enforces authorization, so nothing is central; CustomerManagement, PolicyManagement check nothing, which §3.8 and §3.1 report. 1 service(s) carry no authentication fact at all, so nothing was judged for them.

### The edge

- Proxy: none

### Checking requests themselves

- CustomerCore
- CustomerSelfService

### Checking nothing themselves

Not counted here: no edge enforces authorization in front of these services, so nothing is central. What they do not check, §3.8 reports as unauthenticated traffic and §3.1 as operations anyone may invoke.

- CustomerManagement
- PolicyManagement

### No authorization fact at all

- RiskManagement

## Potential unmodelled clients

These nodes are brought up by the same deployment as the judged services, and no service model declares what they deploy. Nothing above is about them, and nothing here says they communicate at all, let alone insecurely: it says the detection cannot see whether they do. Counting services with no fact does not catch them, because they have no service model to miss a fact in.

Measured, and it is why this section exists: both of Lakeside Mutual's are real clients of a connector the detection judged, and a refactoring given the sources secured them where one given only the models did not.

- `SpringBootAdmin` — infrastructure node, SpringBootAdmin, eclipse-temurin:21-jre; deploys no reconstructed microservice
- `Proxy` — infrastructure node, Proxy, nginx; deploys no reconstructed microservice

