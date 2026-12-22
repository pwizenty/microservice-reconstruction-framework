# Fixture: edge-authorization

## Origin and licence
Hand-written for this test suite, not taken from any external system. No
third-party licence applies. A Compose specification with the configuration
files of two nginx edges; no service deploys a microservice, so the fixture
isolates what the operation phase reads about the edge.

## What it exercises
The edge half of smell §3.10 of Ponce et al. (2022), *Centralized
authorization*: whether a gateway or reverse proxy decides about a request
before it forwards it (`EdgeAuthorization`, `mrf/plugins/operation/docker/edge.py`).
One node per shape the reader tells apart:

| Service | Exercises | Expected |
|---|---|---|
| `gateway` | an nginx configuration in the build context with `auth_request` | `authorization = enforced`, `mechanism = authRequest`, `valueSource` the configuration file |
| `proxy` | a configuration mounted through `volumes:` with no authentication directive | `authorization = none`, `valueSource` the mounted file |
| `edge-gateway` | an image alone, no configuration in the repository | `authorization = unresolved`, `valueSource` the Compose file |
| `backend` | not an edge | no `EdgeAuthorization` |

## Notes on the expected output
- `expected_pipeline.json` is written by hand from a reviewed run; the facts
  live on operation nodes, which exist only in the full pipeline.
- Every node also carries §3.2's three exposure facts, unchanged by this
  reader.

Paths in `expected_pipeline.json` are relative to this fixture directory.
