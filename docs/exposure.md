# Exposure, the facts

What MRF reconstructs for security smell **§3.2 Publicly accessible
microservices** (Ponce et al. 2022), why it reads what it reads, and what it
measured on Lakeside Mutual. The LEMMA half - the aspects, the rule, the
warning and the repair - follows in that repository; this document is the
MRF half, as `access-control.md` is for §3.1.

> Ponce, Soldani, Astudillo, Brogi: Smells and refactorings for microservices
> security. *JSS* 192 (2022) 111393, **§3.2 Publicly accessible
> microservices**. Suggested refactoring: **Add an API Gateway**.

The plan this implements is `smells/3-2-publicly-accessible-microservices.md`.
Where the implementation differs from it, the difference is stated here.

## 1. What decides the smell

A microservice that should be reachable only from inside the application can
be invoked from outside it. In a Compose deployment that is one key:

| Key | Says | Reconstructed before this | Now |
|---|---|---|---|
| `ports:` | the port is bound on the host, on every interface unless one is written | nothing | one `PublishedPort` fact per entry, `exposure = published` |
| `expose:` | the port is reachable from the other containers only | nothing | one `PublishedPort` per entry, `exposure = internal` |
| neither | nothing is bound on the host | nothing | the node's `NodeExposure` says `internal` |
| `network_mode: host` | every port the process opens is bound on the host | nothing | `NodeExposure` says `unresolved` |

`ServerEndpoint` (§3.7) already says which port a service answers on *inside*
its container. That is a different fact from whether the port is bound on the
host, and in Lakeside Mutual the two coincide on every backend, which is what
makes it tempting to skip this step and wrong to.

**Where the smell is decided**: in LEMMA, over these facts (ADR-0009). A
reverse proxy on port 80 is the refactoring the paper prescribes; a backend
on 8080 is the smell; the two look alike in a Compose file. The `NodeRole`
fact is what lets the rule tell them apart, and the rule is where the
telling happens.

## 2. What MRF reads

`mrf/plugins/operation/docker/exposure.py`, from the Docker plugin, so a run
with `-p Docker` carries the facts. The names are in
`mrf/utilities/exposure.py`. Everything is read **by key from the Compose
mapping** of a service - the same file the operation phase already reads for
`build:` and `depends_on` (ADR-0008) - and reported as written.

**Three facts on the operation node**, in this order:

| Fact | Per | Keys |
|---|---|---|
| `NodeExposure` | node, once | `exposure` = `published` · `internal` · `unresolved`; `networks` (comma-separated, where the node names any); `networkMode` (where set); `valueSource` |
| `NodeRole` | node, once | `role` = `gateway` · `reverseProxy` · `monitoring` · `registry` · `configuration` · `broker` · `frontend` · `unclassified`; `valueSource` |
| `PublishedPort` | mapping | `containerPort`; `publishedPort` (where the entry names a host port); `bindAddress` (where it names an interface); `protocol` (where it names one); `exposure`; `valueSource` |

**`NodeExposure` is the fact the plan did not have.** The plan put `exposure`
on the mapping alone, which leaves a node with no mapping carrying nothing -
and nothing is what a node the reader never saw carries too. A Compose
service without `ports:` is reachable from its network only, and that is
written in the file as surely as a published port is; so every node the
reader looked at carries the summary, and the LEMMA side can count a node
with no mapping as *internal* rather than as *never looked at* (rule 4 of the
plans: absence is not evidence, but a read file is not absence).

**The mapping syntaxes.** The short form is split from the right, so
`"8761:8761"` is a host port and a container port rather than an interface
named 8761 - the shape the first draft got wrong, caught by the golden fixture:

| Written | `publishedPort` | `containerPort` | `bindAddress` | `protocol` |
|---|---|---|---|---|
| `"8080:80"` | 8080 | 80 | | |
| `"8080"` | absent - an ephemeral host port, still published | 8080 | | |
| `"127.0.0.1:8090:8090"` | 8090 | 8090 | 127.0.0.1 | |
| `"[::1]:8080:80"` | 8080 | 80 | ::1 | |
| `"8080:80/udp"` | 8080 | 80 | | udp |
| `"9000-9010:9000-9010"` | 9000-9010 | 9000-9010 | | |
| `{target: 80, published: 8080, host_ip: 0.0.0.0, protocol: tcp}` | 8080 | 80 | 0.0.0.0 | tcp |
| `expose: "8110"` | absent | 8110 | | |
| anything else | the text as written under `containerPort`, `exposure = unresolved` | | | |

**`bindAddress` is absent where none is written**, rather than filled in with
`0.0.0.0`: the default is Docker's and the file does not state it. The LEMMA
rule treats absence and `0.0.0.0` alike and `127.0.0.1` as the one form that
is published and still not reachable from the network.

**The role is read from the service name and the image name**, first match
wins, in the table's order - so `gateway-frontend` is a gateway. It is the
name table ADR-0008 already uses for `INFRASTRUCTURE_NODE_NAMES`, made into a
fact the models carry instead of a side effect of the node type, and widened
by `frontend` and `broker`, which are not infrastructure and still not the
microservice the smell is about. `unclassified` is the honest default; it is
not `microservice`, because a name proves nothing about what a node runs.

### What it deliberately does not do

- **No judgement.** `published` is not `exposed`, no fact is named insecure,
  and the role of a node says what its name says.
- **No `networks:` semantics.** The names a node joins are carried; whether
  two nodes share one is a question over the whole file and the rule's, if
  it ever needs it. The top-level `networks:` block is not read.
- **No Kubernetes.** The ten manifests of the sample declare no `ingress`
  and no `Service` type, so there would be nothing to read; A4 in the backlog.
- **No running deployment.** A port the process opens without the file
  saying so is not seen, which is why `network_mode: host` is `unresolved`
  and not `published`.

## 3. What it measured on Lakeside Mutual

At `622632f`, with all six plugins, from the sources alone. Two Compose files
are read: the system's and the NGINX load-balancing demonstration below
`customer-core/`:

```text
11 nodes, 11 NodeExposure, 11 NodeRole, 12 PublishedPort

published, every interface, no bindAddress anywhere        10 nodes
  CustomerCoreContainer 8110        CustomerSelfServiceBackendContainer 8080
  CustomerManagementBackendContainer 8100   RiskManagementServerContainer 50051
  PolicyManagementBackendContainer 8090, 61613, 61616   (the embedded broker's two connectors)
  SpringBootAdmin 9000 (monitoring)   Proxy 80 (reverseProxy)
  three frontends 3000, 3010, 3020 -> 80 (frontend)
internal                                                    1 node
  AppContainer, expose: 8110 - the demonstration's Customer Core behind the proxy
unresolved                                                  0
roles  6 unclassified, 3 frontend, 1 monitoring, 1 reverseProxy
```

**Every backend is reachable from the host**, which is the finding the plan
predicted, and the broker's two connectors are published by the node that
embeds it, `policy-management-backend`, not by a broker node: the plan's
table listed them under `activemq`, and the file has no such service.

**The negative case needs no fixture.** The plan asked for one node with
`expose:` only; the NGINX demonstration already is one, and its `proxy` is
the one published node whose role says it may be. Both have been in the
operation model since ADR-0008 - `AppContainer` deploys `CustomerCore` a
second time - and now carry the facts that tell them apart from the rest.

**The three frontends are published and will not be judged.** A container
in the Operation DSL has to deploy a microservice, and the frontends have
none (backlog B1), so the generator leaves them out of the model. Their
three ports are the remainder the LEMMA report cannot see, and this document
is where that remainder is stated.

### Reproducing it

```sh
cd <mrf> && uv run mrf -r -p Java Spring Communication Docker Protobuf Node -t <LakesideMutual at 622632f>
# then in mongosh, database mrf:
db.operation.find({"data.name": "PublishedPort"}, {name: 1, "data.values": 1})
```

Or without a database, as `tests/test_exposure.py` does for the fixture:
`reconstruct_pipeline(fixture)["operation"]` and read each node's `data`.

## 4. The LEMMA half, measured

On the models generated from the run above (LEMMA `feat/public-exposure`,
all six plugins, the operation model beside the service models):

```text
Nodes reachable from outside               6   CustomerCore 8110, CustomerManagement 8100,
                                               PolicyManagement 8090 + 61613 + 61616, CustomerSelfService 8080,
                                               RiskManagement 50051, SpringBootAdmin 9000 (monitoring)
Nodes reachable from outside by role       1   Proxy, reverseProxy, 80 - the demonstration's NGINX
Nodes reachable from the host alone        0
Nodes publishing nothing                   1   AppContainer, expose: 8110
Nodes whose exposure could not be judged   0
Nodes with no exposure fact                0
Deployment nodes judged                    8   of 11: the three frontends are not in the model
§3.7 findings 11, §3.6 credentials 12, §3.1 operations 18, unchanged
```

Six causes, `exposure:<Node>`, one per node, and one proposal for all of
them: the refactoring is one change for the deployment. The report says
the deployment *has an entry point*, and that is the limit §2 named: the
one reverse proxy belongs to the demonstration's Compose file, not to the
system's, and the models cannot tell the two files apart. The skill checks
what the proxy fronts before routing through it.

**Two generated proposals**, both from `622632f`, both an NGINX gateway on
`8000:80` with every backend behind it: 6 reachable nodes → 0, nine nodes
judged, nothing moved to `127.0.0.1`, nothing deleted. The first passed
every gate and answered `400` on every route - an nginx `proxy_set_header`
inside a `location` discards the `server`'s, so Tomcat saw `Host:
customer_core` - which the probe of the time did not ask about. The probe
now holds a proposal to every route its notes declare; the first proposal
fails it, the second passes it and a live probe of real resources, HATEOAS
links and refused ports. Records, reports, models, driver and what is not
established: `../validation/2026-12-17-public-exposure/`.

## 5. Where its view ends

- **Compose only.** Kubernetes (`ingress`, `Service`, `NetworkPolicy`) says
  the same thing in another file; A4.
- **The host is the boundary.** A port published on the host of a developer's
  laptop and one published on a cloud VM are the same fact here; what sits in
  front of the host - a firewall, a security group - is not in the repository.
- **A role is a name.** A service called `proxy` that runs a backend reads as
  a reverse proxy. The image name is the second witness, and there is no third.
- **One evidence per fact.** A7.

## 6. What it cost

| | |
|---|---|
| New code | `mrf/plugins/operation/docker/exposure.py` (reader), `mrf/utilities/exposure.py` (names) |
| Changed | `docker_plugin.py`: one import and one call |
| Fixture | `tests/fixtures/exposure`: nine services, one per shape; `docker-minimal`, `docker-multistage` and `s2s-credentials` gain the three facts on every node |
| Tests | `tests/test_exposure.py`, 43 tests |
| Not needed | an ADR: no dependency, persistence, plugin API or model changes |
