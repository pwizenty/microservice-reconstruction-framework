# Plan: §3.2 Publicly accessible microservices

The one smell where **the operation model is the primary input** rather than the
service models. Everything else in this folder is read from a service's own
sources; this is read from how the system is deployed.

**Status 2026-12-21: done, measured end to end.** Two generated proposals
on Lakeside Mutual, 6 nodes reachable from outside → 0 each; the first
REPAIR COMPLETE on the gates as built and broken on every route, the probe
strengthened to every declared route, the second REPAIR COMPLETE on the
stronger probe and a live probe (`../../validation/2026-12-17-public-exposure/`).
Before that, 2026-12-16: **the MRF half (§4) is built**, measured and documented
in `../exposure.md`. Three things differ from the plan as written: a
`NodeExposure` summary per node joins `PublishedPort`, so a node with no
mapping says *internal* rather than nothing; `bindAddress` is absent where
the file writes none rather than `0.0.0.0`; and `role` gains `configuration`,
`broker` and `frontend`. §5's open question is answered: `deployment_base.technology`
already declares `operation aspects` for containers and infrastructure
(`ConfiguredCredential`, §3.6), so the facts need a declaration and no new
mechanism. **The LEMMA half (§5, §6) and the resolution path (§9) are
built** on LEMMA's `feat/public-exposure`: the three aspects in
`deployment_base.technology`, `PubliclyAccessibleDetector` and the editor's
`PubliclyAccessibleValidator` deciding through one `ExposureVerdict`, the
quickfix with its *which nodes stay reachable from the host* dialog, the
skill `resolve-publicly-accessible-microservices`, and in
`verify-refactoring.sh` two checks (`onhost`, `nodes`) and two probes from
the host. One request carries the whole deployment, because the
refactoring is one change. Measured on Lakeside Mutual: **6 nodes reachable
from outside** - the five backends and the admin server - 1 reachable by
design, 1 internal, 0 not decidable (`../exposure.md` §4).

## 1. The smell

Ponce et al. §3.2: a microservice that should only be reachable from inside the
application can be invoked from outside it. Violates confidentiality. **25 of
the 58 studies.**

Suggested refactoring: **Add an API Gateway**, so that exactly one component is
reachable from outside and everything else is reachable only through it. The
same refactoring serves §3.9, which is why the paper groups them.

## 2. What a detection needs

| | |
|---|---|
| Which nodes the deployment brings up | **reconstructed** — operation nodes, ADR-0008 |
| Which ports each service answers on | **reconstructed** — `ServerEndpoint`, per connector |
| Which of those ports are published outside the deployment | missing. `docker-compose.yml` `ports:` versus `expose:` is exactly this distinction |
| Whether an API gateway exists, and which node it is | partly — `INFRASTRUCTURE_NODE_NAMES` recognises `gateway`, `zuul`, `nginx`, `proxy` by name |
| Whether a published service is the gateway or something behind it | derivable once the row above exists |

## 3. What MRF reads today

`mrf/utilities/docker.py` reads `docker-compose.yml` for `services`, `build`,
`context`, `image` and `depends_on`. **`ports`, `expose` and `networks` are not
read**, and they are the three keys this smell is about.

`ServerEndpoint` gives the port a service answers on *inside* its container,
which is a different fact from whether that port is bound on the host. In
Lakeside Mutual they usually coincide, and that coincidence is what makes it
tempting to skip this step and wrong to.

Infrastructure recognition by name already exists (ADR-0008 records it as a
decision to revisit), and `nginx` and `proxy` are in the list — so the gateway
of this sample is identified, as an *infrastructure node* rather than as a
gateway specifically.

## 4. The facts to reconstruct

On the **operation node**, which means the Docker plugin rather than the service
plugins:

| Field | Values | From |
|---|---|---|
| `publishedPort` | the host port | compose `ports:` left side |
| `containerPort` | the container port | compose `ports:` right side |
| `bindAddress` | the interface where one is given, e.g. `127.0.0.1`, else absent | compose `ports:` |
| `exposure` | `published`, `internal`, `unresolved` | `ports:` versus `expose:` versus neither |
| `networks` | the network names the node joins | compose `networks:` |
| `valueSource` | the compose file | the reader |

And one fact that names the role rather than guessing it from a list:

| Field | Values | From |
|---|---|---|
| `role` | `gateway`, `reverseProxy`, `monitoring`, `registry`, `broker`, `unclassified` | the existing name table, made explicit |
| `valueSource` | the compose file | the reader |

**`bindAddress` matters more than it looks.** `"127.0.0.1:8110:8110"` publishes
to the host only; `"8110:8110"` publishes to every interface. A detection that
treats them alike reports a development convenience as an exposed service.

## 5. The LEMMA side

These are deployment facts, so they belong on the operation side. The operation
models currently carry `default values` and no aspects from
`spring.technology` — so this needs **`deployment aspects` in the technology
model**, which the reconstruction's models do not declare at all today:

```text
deployment aspects {
    // One port mapping of a node, and whether it leaves the deployment.
    aspect PublishedPort for containers, infrastructure {
        string publishedPort;
        string containerPort;
        string bindAddress;
        string exposure;
    }
    // What a node is for, where the deployment says so.
    aspect NodeRole<singleval> for containers, infrastructure {
        string role;
    }
}
```

**This is the structural novelty of the plan and its main risk.** Every aspect
MRF produces today is a service aspect; whether the operation DSL accepts aspects
on a container the way the service DSL does on a microservice has to be checked
against `de.fhdo.lemma.operationdsl` before any of this is built. If it does
not, the facts go into `default values` instead, which is uglier and works.

## 6. The detection rule

| Input | Outcome |
|---|---|
| a node with `exposure = published`, `bindAddress` absent, and `role` not `gateway`/`reverseProxy` | **finding** — a non-gateway service is reachable from outside |
| the same, with `role = gateway` or `reverseProxy` | judged clean. That is the refactoring, not the smell |
| `exposure = published` with `bindAddress = 127.0.0.1` | judged clean, **and listed** — reachable from the host, not from the network |
| `exposure = internal` | judged clean |
| `exposure = unresolved` | **not decidable** |
| a deployment with no `PublishedPort` facts at all | **never looked at** |
| a node that deploys no reconstructed microservice | already reported as a *potential unmodelled client* by `DeploymentCoverage`; reuse that, do not invent a second word for it |

Root cause: `exposure:<node>`.

## 7. What the corpus offers

Measured in Lakeside Mutual's `docker-compose.yml` at `622632f` — **eleven
published mappings, every one bound to all interfaces**:

```text
9000:9000    spring-boot-admin        8090:8090   policy-management-backend
8110:8110    customer-core           61613:61613  activemq (STOMP)
8100:8100    customer-management-be  61616:61616  activemq (OpenWire)
3020:80      customer-management-fe   3010:80     policy-management-frontend
8080:8080    customer-self-service-be 3000:80     customer-self-service-frontend
50051:50051  risk-management-server
```

So **every backend, the broker on both connectors, and the gRPC endpoint are
reachable from the host**, and the NGINX demonstration — the nearest thing to a
gateway — is not the only published node. This is a rich positive case, and the
negative case needs a fixture: one node with `expose:` only.

Worth noting for the record: the ten Kubernetes manifests declare **no
`ingress`**, so the Kubernetes path of this system says nothing about exposure
at all.

## 8. Cost and dependencies

| | |
|---|---|
| New MRF code | three compose keys in the Docker plugin, the name table made into a `role` fact, two meta-data facts on operation nodes |
| New LEMMA code | **a `deployment aspects` block in four technology models** — new ground; a detector reading the operation graph, which `OperationModelReader` already provides; report section |
| Depends on | nothing in MRF. In LEMMA, on whether the operation DSL accepts aspects on containers — **check this first** |
| Blocks | nothing, but it is the first consumer of deployment-level aspects, which A4 and A5 both need later |
| Size | medium, and front-loaded with one unknown |

## 9. The resolution

As §3.7's (ADR-0010). The subject here is the deployment, so the patch touches
`docker-compose.yml` and the gateway's configuration rather than a service's
sources — the first resolution in this folder whose definition of done is read
from the operation model.

**Refactoring**: *Add an API Gateway*. Where the system already has one — the
NGINX demonstration is one — the patch routes through it and unpublishes the
rest; where it has none, the patch adds one. The second is a larger change,
and the skill does the first when it can.

**One invocation covers one cause, `exposure:<node>`**, but the request hands
it every published node of the deployment, because unpublishing one backend
only works if whatever called it from outside now reaches it through the
gateway. Several causes, one patch, as rc1 of §3.7 covered a server and its
three callers.

**Skill**: `resolve-publicly-accessible-microservices`, citing §3.2.
References:

| Recipe | Covers |
|---|---|
| `references/compose-exposure.md` | `ports:` → `expose:`, `networks:`, and the one bind-address form that stays acceptable (`127.0.0.1:` for a development convenience, listed, never a finding) |
| `references/nginx-gateway.md` | one `location` per backend, upstream by compose service name |
| `references/spring-cloud-gateway.md` | the alternative where the system is all Spring; recorded for other systems, not used on this corpus |
| `references/frontends.md` | the three frontends keep a published port or move behind the gateway too, by request — B1 says they have no service model, so the choice is the user's, not the AI's |

**Invariants**:

- Never leave a backend reachable from outside by another route. `expose:` in
  compose plus `network_mode: host` anywhere is a bypass, and so is a second
  compose file the patch adds. The verify step reads **every** compose file in
  the worktree, not the one the baseline read.
- Never unpublish the gateway itself, and never unpublish the broker without
  moving its clients — the broker's two published connectors are findings here
  and the Node consumer reaches it by the compose service name already, so
  the patch is safe, but the gate has to show it.
- Never edit the models.

**Definition of done, in MRF's recognition rules**:

| Cause | Done when MRF reconstructs |
|---|---|
| `exposure:<node>` | the node's `PublishedPort` facts all have `exposure = internal`, or `bindAddress = 127.0.0.1` where the request allowed it |
| the system | exactly the nodes with `role` in `{gateway, reverseProxy}` and, by request, `frontend` keep `exposure = published`; no `exposure = unresolved` anywhere |

**Gates**:

1. The causes are gone, and `DeploymentCoverage` still reports the same
   nodes — a patch that resolves exposure by deleting a service from compose
   clears a cause and loses a node, and the coverage line is what shows it.
2. Build in the worktree (unchanged, for a compose-only patch — but the gate
   runs regardless).
3. Build on a clean checkout.
4. The system starts, and **two probes from the host**: the gateway answers,
   and a direct request to a formerly published backend port is refused. The
   second is the negative direction, and it is the one that proves the patch
   did what the model says.

**What the corpus can verify**: all of it. Eleven published mappings, every
one bound to all interfaces, and an NGINX node already present to route
through. The expected report after the patch: one or two published nodes, the
rest internal, three frontends listed by request.

**What it cannot verify**: Kubernetes. The ten manifests declare no `ingress`
and no `Service` type, so the Kubernetes deployment of this system is not
judged before and not judged after — A4, and the report has to say that the
verdict is about the compose deployment only.

**Dependency**: the whole step rests on §5's open question — whether the
operation DSL accepts aspects on containers. Until it is answered, there is no
`PublishedPort` in a model, no finding, and nothing for a resolution to act on.

## 10. Not in this plan

- **Kubernetes.** `ingress`, `Service` of type `LoadBalancer`, and
  `NetworkPolicy` are the same question in another file; A4, and this sample
  declares none of them.
- **Whether the gateway itself is adequately protected.** §3.1 and §3.8.
- **Firewalls, security groups, cloud load balancers.** Nothing in the
  repository states them.
- **Judging the broker's published ports as a different kind of problem.** They
  are a finding here like any other published non-gateway port; that both of
  them are *also* plaintext is §3.7's business and already reported there.

## 11. Open questions

- **Is a frontend a finding?** All three frontends publish a port and are meant
  to be reached from outside. `role` would need a `frontend` value, and MRF has
  a standing decision (backlog B1) to reconstruct nothing for frontends — so
  they have no service model and the deployment node is already reported as a
  potential unmodelled client. **Recommendation:** add `role = frontend` from
  the compose service name, judge it clean, and list it.
- Should `expose:` without `ports:` really be clean? It makes the port reachable
  from other containers on the same network, which §3.7 covers and this smell
  does not. **Recommendation:** clean here, and say so in the report so the two
  smells do not look like they disagree.
