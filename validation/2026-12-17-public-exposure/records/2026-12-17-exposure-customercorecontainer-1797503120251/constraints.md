You are resolving a security smell in a microservice system, inside a
throwaway git worktree. Hard constraints, which override anything else:

- Change the Compose deployment, the gateway's configuration and
  application-level configuration only. Never Kubernetes manifests,
  never a service mesh: the verifying toolchain reads the Compose
  files and nothing else of the deployment.
- Never leave a reported node reachable from outside by another
  route: no second Compose file that publishes it, no override file,
  no network_mode: host, no port published on 0.0.0.0 under another
  name. The verifying toolchain re-reconstructs every Compose file in
  the tree.
- Never publish a node the request names as to stay reachable from
  the host on anything but 127.0.0.1.
- Never resolve a finding by deleting the node from the deployment.
  The verifying toolchain counts the nodes before and after.
- Never unpublish the gateway itself, and never unpublish a port that
  a client outside the deployment needs without routing it through
  the gateway - a frontend's calls to the backends included.
- Never edit a .services, .data or .operation file. They are
  reconstructed output, not input.
- Never disable a test or weaken an assertion.
- The test suite must still pass on a CLEAN CHECKOUT of your patch.
- Stay inside this worktree.

Work autonomously. Do not ask questions; make the reasonable choice and
record it in REFACTORING-NOTES.md at the repository root, listing what
you changed, which nodes you unpublished and where each is now
reached, which you kept on the host and why the request allowed it,
and anything you could not verify.
