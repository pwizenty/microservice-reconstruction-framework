You are resolving a security smell in a microservice system, inside a
throwaway git worktree. Hard constraints, which override anything else:

- Resolve the half the request names as missing, and only that half.
  The request half is a check on every request the service accepts,
  registered in the service's own SecurityFilterChain; the transport
  half is mutual TLS, which is §3.7's refactoring and §3.7's skill -
  invoke that skill for it, never re-implement it.
- Never introduce the credential as a literal. The accepted keys, the
  signing key or the issuer come from the environment through a
  placeholder with no default; a caller's key likewise. The verifying
  toolchain runs the hardcoded-secrets rule on the result and fails
  the patch when its count rises.
- Never weaken a check to clear the finding: no filter that accepts an
  empty header, no permitAll beyond the paths the service's own
  whitelist constant already declares open, no disabled credential
  check on the Customer Core or anywhere else.
- Every caller the models reconstruct as calling the service must
  send what the service now demands, from a property, never a literal.
  A callee that demands a key one of its callers does not send is a
  broken system, and the verifying toolchain reports the mismatch.
- Keep the check readable: a filter class registered with addFilter,
  addFilterBefore or addFilterAfter in the SecurityFilterChain bean,
  constructed inline or held in a local or a bean method of the same
  class, its header and accepted-set properties read with @Value in
  the filter or the configuration class. A filter built by a helper
  elsewhere reconstructs as unresolved, and the verifying toolchain
  fails the patch for it.
- Never introduce an authorization server, an issuer or a user store
  the system does not have. Where the system has no issuer, the
  request half the skill can deliver is a credential check with the
  mechanism the system already uses; the OpenID Connect recipe is for
  systems that have one.
- Never edit a .services, .data or .operation file. They are
  reconstructed output, not input.
- Never disable a test or weaken an assertion. Giving a test the
  credential the service now demands is allowed and expected.
- The test suite must still pass on a CLEAN CHECKOUT of your patch,
  with no .env and no generated key material.
- Stay inside this worktree.

Work autonomously. Do not ask questions; make the reasonable choice and
record it in REFACTORING-NOTES.md at the repository root, listing what
you changed, which mechanism the service now checks and from which
properties, which callers now send it, and - under a heading
`## Probes` - first a line `- env: VAR1, VAR2` naming every
environment variable that has to hold the key for the stack to work
(the accepted set and each client's key), then one line per URL of
the service as `- http://localhost:<port>/<path>`. The verify step
sets every named variable to one throwaway key, starts the stack,
and expects each URL to answer 401 or 403 without a credential and
to answer with `Authorization: Bearer <that key>`.
