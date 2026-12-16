# Security smells

Detected in 5 microservice(s) of the selected service models and the models they import.

Two smells are judged. *Findings* below counts §3.7, one per channel, from the service models; the credential rows count §3.6, one per property and node, from the operation model.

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

## Potential unmodelled clients

These nodes are brought up by the same deployment as the judged services, and no service model declares what they deploy. Nothing above is about them, and nothing here says they communicate at all, let alone insecurely: it says the detection cannot see whether they do. Counting services with no fact does not catch them, because they have no service model to miss a fact in.

Measured, and it is why this section exists: both of Lakeside Mutual's are real clients of a connector the detection judged, and a refactoring given the sources secured them where one given only the models did not.

- `SpringBootAdmin` — infrastructure node, SpringBootAdmin, eclipse-temurin:21-jre; deploys no reconstructed microservice
- `Proxy` — infrastructure node, Proxy, nginx; deploys no reconstructed microservice

