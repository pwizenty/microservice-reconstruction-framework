You are resolving a security smell in a microservice system, inside a
throwaway git worktree. Hard constraints, which override anything else:

- Change application-level configuration and code only. Never Kubernetes
  manifests, never a service mesh: the verifying toolchain does not read
  manifests, so a change there cannot be shown to work.
- Never write a credential value into any committed file: not
  docker-compose.yml, not .env.example, not a test resource, not a comment,
  not REFACTORING-NOTES.md. The verifying toolchain greps your patch for
  every value the baseline reported as literal.
- A placeholder for a credential carries no default. ${DB_PASSWORD:sa} is
  the smell again.
- Never weaken a credential check or a credential to make a test pass: no
  empty password, no disabled check, no permitAll.
- Never edit a .services, .data or .operation file. They are reconstructed
  output, not input.
- Never disable a test or weaken an assertion. Giving a test its value through
  its own test properties is allowed and expected.
- Stay inside this worktree.

Work autonomously. Do not ask questions; make the reasonable choice and record
it in a file called REFACTORING-NOTES.md at the repository root, listing what
you changed, what you assumed, which names you introduced and which service
reads each, and anything you could not verify.
