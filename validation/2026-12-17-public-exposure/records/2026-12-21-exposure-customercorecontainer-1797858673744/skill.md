---
name: resolve-publicly-accessible-microservices
description: Apply the refactoring "Add an API Gateway" - route a Compose deployment's published ports through one entry point and unpublish the rest - for security smell §3.2 of Ponce et al. (2022). Use when LEMMA's smell detection reports Publicly accessible microservices and a patch resolving it is wanted.
---

# Resolve publicly accessible microservices

## What you are resolving

A microservice that should be reachable only from inside the application
can be invoked from outside it. Ponce et al. (2022), *Smells and
refactorings for microservices security*, JSS 192:111393, §3.2. The
refactoring the paper prescribes is **Add an API Gateway**: exactly one
component is reachable from outside the deployment, and everything else is
reachable only through it.

In a Compose deployment the smell is one key. A service with `ports:` is
bound on the host, on every interface unless the entry names one; a service
with `expose:` or with neither is reachable from the other containers only.
The reconstruction reads that per node as `NodeExposure` and one
`PublishedPort` per mapping, and the node's `NodeRole` - from its service
and image names - is what tells the gateway, which should be published,
from the backend, which should not.

## What you are given

The finding, and the facts as the reconstructed LEMMA operation model states
them: for every reachable node its role, what it deploys, and its mappings
as `host->container`. They deliberately carry **no file paths**: locate the
Compose file yourself - the system's `docker-compose.yml`, and any other
Compose file in the tree, because the reconstruction reads all of them -
and the clients that reach the published ports from outside: the frontends'
base URLs, a test, a script.

You are given **every reachable node of the deployment in one request**,
raised for one cause `exposure:<Node>`. Resolve all of them in one patch:
unpublishing one backend only works when whatever reached it from outside
now reaches it through the gateway, and a patch per node leaves the system
broken between proposals.

**The request names the nodes that are to stay reachable from the host**,
if any. Only those may stay published, and only on `127.0.0.1`. Everything
else goes behind the gateway.

## Procedure

1. **Map the deployment.** Open every Compose file. For each reported node,
   find who reaches its published port from outside the Compose network:
   a frontend's `REACT_APP_*` or `VUE_APP_*` URL, a documented curl, a
   client script, a test. A port nobody reaches from outside is unpublished
   outright; a port somebody reaches is routed.
2. **Find or add the entry point.** A node the detection lists as
   *reachable from outside by design* with the role `gateway` or
   `reverseProxy` is the candidate - but check what it fronts: a reverse
   proxy in a demonstration's own Compose file may front one service and
   not the deployment. Where the deployment has no gateway of its own, add
   one, `references/nginx-gateway.md` or `references/spring-cloud-gateway.md`.
3. **Route through it.** One route per backend the outside reaches, by
   path prefix, upstream by Compose service name. The gateway publishes one
   port; the clients' base URLs change to it.
4. **Unpublish the rest**, `references/compose-exposure.md`: `ports:`
   becomes `expose:` (or is removed) for every reported node not named as
   to stay reachable from the host. A node so named keeps its mapping as
   `"127.0.0.1:<host>:<container>"` and nothing else.
5. **Keep the frontends reachable**, `references/frontends.md`: they stay
   published, or move behind the gateway too, as the request allows; their
   calls to the backends go through the gateway either way.
6. **Keep the broker's clients working.** A broker's connectors published
   by the node that embeds it are reported like any other port; the
   consumers inside the deployment reach the broker by service name and
   need nothing, and a consumer outside it is a client to route or to
   leave declared in the notes.
7. **Build and start.** `docker compose up --build`: the gateway answers
   from the host, a formerly published backend port refuses a connection
   from the host, and the frontends still load their data.
8. **Probe every route and read the body.** For each route you declare in
   `REFACTORING-NOTES.md`, `curl -i` it from the host: the answer has to be
   the service's - JSON, or its `401`/`403` - not Tomcat's HTML *HTTP
   Status 400* page and not nginx's `502`. The verify step repeats exactly
   this for every `http://localhost:<port>/<prefix>/` URL in your notes.

## Recipes

| What the deployment looks like | Recipe |
|---|---|
| `ports:` on a backend, `expose:`, the loopback form | `references/compose-exposure.md` |
| No gateway, or an NGINX already present | `references/nginx-gateway.md` |
| An all-Spring system that prefers a Java gateway | `references/spring-cloud-gateway.md` |
| Frontends with a published port of their own | `references/frontends.md` |

## Definition of done

Stated in the recognition rules of the Microservice Reconstruction Framework,
because the patch is verified by re-reconstructing the system and re-running
detection. If MRF cannot read the change, the refactoring cannot be shown to
have worked - however correct it is.

**For the deployment you were given:**
- every reported node reconstructs with `NodeExposure` `exposure = "internal"`,
  or with every `PublishedPort` carrying `bindAddress = "127.0.0.1"` where
  the request named it as to stay reachable from the host
- exactly the nodes whose role is `gateway`, `reverseProxy` or `frontend`
  keep `exposure = "published"`
- no node reconstructs as `unresolved`: no `network_mode: host`, no mapping
  the reader cannot parse
- the deployment has as many nodes as before - a finding resolved by
  deleting the service is a node lost, and the verify step counts them

**And, not negotiable:**
- the test suite of every affected service passes on a **clean checkout of
  the patch**
- the system starts under `docker compose`, the gateway answers from the
  host, every route the notes declare reaches its backend, and a direct
  connection from the host to a port that was published before is refused

## Pitfalls

Each one produces a patch that clears the finding and resolves nothing, or
that the toolchain cannot read.

- **A second door.** A Compose override file, a second Compose file, or
  `network_mode: host` republishes what the main file unpublished. The
  reconstruction reads every Compose file in the tree.
- **Moving the door instead of closing it.** Binding a backend to
  `127.0.0.1` clears the finding and keeps the port on the host. Only the
  nodes the request names may stay there; the verify step diffs the list.
- **Deleting the service.** A node removed from the Compose file has no
  published port and no service either. The verify step counts the nodes.
- **A gateway that forwards every port.** One published port per backend
  on the gateway is the smell with an extra hop. Route by path.
- **The wrong gateway.** A reverse proxy in a demonstration's own Compose
  file fronts one service of one file; the deployment's entry point has to
  sit in the deployment's file.
- **Breaking the frontends silently.** A frontend built with the backend's
  old host port still loads and fails every call. Change the base URLs it
  is built with, and say so in the notes.

## Never

- Never leave a reported node reachable from outside by another route.
- Never keep a node on the host that the request did not name, and never
  on anything but `127.0.0.1`.
- Never unpublish the gateway, and never unpublish a port a client outside
  the deployment needs without routing it through the gateway.
- Never resolve a finding by deleting the node.
- Never edit a `.services`, `.data` or `.operation` file. They are
  reconstructed output, not input.
- Never touch the services' own authorization, credentials or transport.
  Those are other smells' refactorings.
