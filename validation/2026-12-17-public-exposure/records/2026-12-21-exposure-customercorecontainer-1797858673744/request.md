Use the skill lemma-smell-refactoring:resolve-publicly-accessible-microservices.

## Finding

Security smell: Publicly accessible microservices (Ponce et al. (2022), §3.2).

6 node(s) of this deployment are reachable from
outside it and are not its entry point. The request is raised for
**the published ports of CustomerCoreContainer** and carries every reachable node, because
the refactoring is one change for the deployment: exactly one
component reachable from outside, everything else only through it.

## The facts, as the reconstructed LEMMA operation model states them

**CustomerCoreContainer** (unclassified, deploys CustomerCore): 8110->8110
Judged: publishes 8110->8110 on every interface of the host, and its role (unclassified) is not the deployment's entry point
deploymentBase::_aspects.NodeExposure(exposure = "published");
deploymentBase::_aspects.NodeRole(role = "unclassified");
deploymentBase::_aspects.PublishedPort(containerPort = "8110", publishedPort = "8110", exposure = "published");

**CustomerManagementBackendContainer** (unclassified, deploys CustomerManagement): 8100->8100
Judged: publishes 8100->8100 on every interface of the host, and its role (unclassified) is not the deployment's entry point
deploymentBase::_aspects.NodeExposure(exposure = "published");
deploymentBase::_aspects.NodeRole(role = "unclassified");
deploymentBase::_aspects.PublishedPort(containerPort = "8100", publishedPort = "8100", exposure = "published");

**PolicyManagementBackendContainer** (unclassified, deploys PolicyManagement): 8090->8090, 61613->61613, 61616->61616
Judged: publishes 8090->8090, 61613->61613, 61616->61616 on every interface of the host, and its role (unclassified) is not the deployment's entry point
deploymentBase::_aspects.NodeExposure(exposure = "published");
deploymentBase::_aspects.NodeRole(role = "unclassified");
deploymentBase::_aspects.PublishedPort(containerPort = "8090", publishedPort = "8090", exposure = "published");
deploymentBase::_aspects.PublishedPort(containerPort = "61613", publishedPort = "61613", exposure = "published");
deploymentBase::_aspects.PublishedPort(containerPort = "61616", publishedPort = "61616", exposure = "published");

**CustomerSelfServiceBackendContainer** (unclassified, deploys CustomerSelfService): 8080->8080
Judged: publishes 8080->8080 on every interface of the host, and its role (unclassified) is not the deployment's entry point
deploymentBase::_aspects.NodeExposure(exposure = "published");
deploymentBase::_aspects.NodeRole(role = "unclassified");
deploymentBase::_aspects.PublishedPort(containerPort = "8080", publishedPort = "8080", exposure = "published");

**RiskManagementServerContainer** (unclassified, deploys RiskManagement): 50051->50051
Judged: publishes 50051->50051 on every interface of the host, and its role (unclassified) is not the deployment's entry point
deploymentBase::_aspects.NodeExposure(exposure = "published");
deploymentBase::_aspects.NodeRole(role = "unclassified");
deploymentBase::_aspects.PublishedPort(containerPort = "50051", publishedPort = "50051", exposure = "published");

**SpringBootAdmin** (monitoring): 9000->9000
Judged: publishes 9000->9000 on every interface of the host, and its role (monitoring) is not the deployment's entry point
deploymentBase::_aspects.NodeExposure(exposure = "published");
deploymentBase::_aspects.NodeRole(role = "monitoring");
deploymentBase::_aspects.PublishedPort(containerPort = "9000", publishedPort = "9000", exposure = "published");

The models carry no file paths by design. Locate the Compose file that
publishes each node yourself, and the frontends and other clients that
reach the published ports from outside.

## To stay reachable from the host

None. Every node above goes behind the gateway.

## Scope

The deployment's published ports. The gateway's routes and the
clients' base URLs are in scope; the services' own authorization,
their credentials and their transport are not.

## Done when

- every node above reconstructs with NodeExposure exposure = "internal",
  or with every PublishedPort bound to 127.0.0.1 where the request
  named it as to stay reachable from the host
- exactly the nodes whose role is gateway, reverseProxy or frontend
  keep exposure = "published", and no node is unresolved
- the deployment has as many nodes as before
- every affected service still compiles
- the test suite still passes on a clean checkout of your patch
- the system starts, the gateway answers from the host, every route
  REFACTORING-NOTES.md declares as http://localhost:<port>/<prefix>/
  reaches its backend when probed from the host - the service's own
  answer, not the gateway's error and not the servlet container's -
  and a direct request from the host to a port that was published
  before is refused

The literature's refactoring for this smell is: Add an API Gateway.
