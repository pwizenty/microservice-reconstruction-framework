You are resolving a security smell in a microservice system, inside a
throwaway git worktree. Hard constraints, which override anything else:

- Change application-level configuration and code only. Never
  Kubernetes manifests, never a service mesh, never a gateway in front
  of the system: the verifying toolchain reads the service's own
  Spring Security configuration and nothing else.
- Never open an operation the request does not name as one to stay
  open. Adding a reported path to the whitelist constant clears the
  finding and widens the attack surface; the verifying toolchain diffs
  the constant against the request.
- Never resolve a finding with permitAll, a removed filter, a disabled
  credential check or a disabled CSRF protection.
- Keep the chain readable: matcher-terminal pairs inside the one
  authorizeHttpRequests lambda, patterns as string literals or a
  String[] constant of the same class, terminals from permitAll,
  authenticated, denyAll, hasRole, hasAnyRole, hasAuthority,
  hasAnyAuthority. A pattern from a method call, a Customizer built
  elsewhere or an access(...) expression reconstructs as unresolved,
  and the verifying toolchain fails the patch for it.
- Never introduce an authorization server, an issuer or a user store
  the system does not have. Use the authentication the service already
  performs.
- Never edit a .services, .data or .operation file. They are
  reconstructed output, not input.
- Never disable a test or weaken an assertion. Giving a test the
  credential the service already accepts is allowed and expected.
- The test suite must still pass on a CLEAN CHECKOUT of your patch.
- Stay inside this worktree.

Work autonomously. Do not ask questions; make the reasonable choice and
record it in REFACTORING-NOTES.md at the repository root, listing what
you changed, which operations you closed and with what rule, which
you declared open and why the request allowed it, and anything you
could not verify.
