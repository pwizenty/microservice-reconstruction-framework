# Fixture: exposure

## Origin and licence
Hand-written for this test suite, not taken from any external system. No
third-party licence applies. A Compose specification only: every service is
taken from an image, so no node deploys a microservice and the fixture
isolates what the operation phase reads from the file itself.

## What it exercises
The exposure facts for smell §3.2 of Ponce et al. (2022), *Publicly
accessible microservices*: `NodeExposure`, `NodeRole` and `PublishedPort`
(`mrf/plugins/operation/docker/exposure.py`). One service per shape the
reader has to tell apart:

| Service | Exercises | Expected |
|---|---|---|
| `api-gateway` | a published port on a node whose name gives its role | `published`, role `gateway`, an infrastructure node |
| `backend` | the plain case, bound to every interface, on a named network | `published`, no `bindAddress`, `networks = internal` |
| `local-only` | a mapping with an interface | `published` with `bindAddress = 127.0.0.1` |
| `worker` | `expose:` only | `internal`, one mapping with no host port |
| `plain` | neither key | `internal`, no mapping - a fact, not an absence |
| `host-net` | `network_mode: host` | `unresolved`: every port the process opens is published, and the file does not say which |
| `broker` | the long syntax, and a role read from the image | `published` with `bindAddress = 0.0.0.0` and `protocol = tcp`, role `broker` |
| `shop-frontend` | a frontend | `published`, role `frontend` |
| `odd` | a mapping the reader cannot parse | the mapping and the node `unresolved` |

The top-level `networks:` block is not read; a node's own `networks:` is.

## Notes on the expected output
- `expected_pipeline.json` is written by hand from a reviewed run, and is the
  only expectation: the facts live on operation nodes, which exist only in
  the full pipeline.
- `ApiGateway` is an infrastructure node because `gateway` is in
  `INFRASTRUCTURE_NODE_NAMES`; `BrokerContainer` is a container because
  `broker` is not, and it deploys nothing. Both are MRF's shape; what LEMMA
  does with a container that deploys nothing is its decision.
- Every fact names the Compose file as `valueSource`.

Paths in `expected_pipeline.json` are relative to this fixture directory.
