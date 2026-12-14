---
name: resolve-hardcoded-secrets
description: Apply the refactoring "Encrypt Secrets at Rest" to a credential kept in a microservice's repository - security smell §3.6 of Ponce et al. (2022). Use when LEMMA's smell detection reports Hardcoded secrets and a patch resolving it is wanted.
---

# Resolve hardcoded secrets

## What you are resolving

A credential - a password, an API key, a token, a key-store password - is
stated in the repository in a form anyone who can read the repository can use.
Ponce et al. (2022), *Smells and refactorings for microservices security*, JSS
192:111393, §3.6. The refactoring the paper prescribes is **Encrypt Secrets at
Rest**: in practice, the credential leaves the repository and reaches the
process from the environment or a secret store, and the configuration keeps
only a reference.

`spring.datasource.password=sa` is the smell.
`spring.datasource.password=${DB_PASSWORD}` is the same property, resolved.
`spring.datasource.password=${DB_PASSWORD:sa}` is the smell again: whoever
runs the system without setting the name gets `sa`.

## What you are given

The finding, and the facts as the reconstructed LEMMA operation model states
them - the `ConfiguredCredential` aspect lines on the container that deploys
the service. Those name the node, what it deploys, the property, the kind of
store and the form of the value. They deliberately carry **no file
paths and no values**: locate the configuration yourself from the service
name, and read the value there.

You are given one **root cause**, not one property: every credential of one
kind of store across the whole system - `credential:database`,
`credential:apiKey`, `credential:broker`, `credential:keyStore`. Fix all of
it. An API key moved out of the service that checks it and left literal in the
two services that send it is half a patch, and the detection will say so.

## Procedure

1. **Map the cause to files.** For every service the finding names, open its
   `application*.properties` or `application*.yml` and find the property.
   Then find every *other* place the same credential is stated: the callers
   that send an API key, a `config.json` of a Node service, a test
   configuration, a `docker-compose.yml` `environment:` block.
2. **Read the matching recipe** in `references/`, by where the credential has
   to go.
3. **Replace every literal by a reference** - `${NAME}` in Spring,
   `process.env.NAME` in Node - with **no default** for a credential.
4. **Supply the value outside the repository**: a compose `secrets:` entry or
   an `env_file` that is gitignored, with a committed `.env.example` that
   carries the names and never the values (`references/local-development.md`).
5. **Compile and test** each affected service with its own `./mvnw`. A test
   that needs the credential reads it from the environment or uses a
   test-scoped value in a test-only properties file - which is a literal too,
   so prefer the environment.

## Recipes

| Where the credential lives | Recipe |
|---|---|
| Spring `application*.properties` / `.yml` | `references/spring-placeholder.md` |
| `docker-compose.yml` | `references/compose-secrets.md` |
| A Node service's `config.json` | `references/node-config.md` |
| Running the system after the patch | `references/local-development.md` |

## Definition of done

Stated in the recognition rules of the Microservice Reconstruction Framework,
because the patch is verified by re-reconstructing the system and re-running
detection. If MRF cannot read the change, the refactoring cannot be shown to
have worked - however correct it is.

**For the cause you were given:**
- every `ConfiguredCredential` of that `kind` reconstructs with
  `valueForm = "placeholder"` and **without** `hasDefault`
- none of that `kind` reconstructs with `valueForm = "literal"`, in any
  service, under any profile
- the referenced name is the same across the services that share the
  credential, so one secret serves both ends

**And, not negotiable:**
- the test suite of every affected service passes on a **clean checkout of
  the patch**, with no `.env` and no secret file present
- the system starts under `docker compose` with the values supplied through
  the mechanism the patch introduced, and a request without the credential is
  still refused where it was refused before

## Pitfalls

Each one produces a patch that clears the finding and resolves nothing.

- **Moving the literal one file out.** `DB_PASSWORD=sa` under `environment:`
  in a committed `docker-compose.yml` is the same smell one level out. The
  reconstruction does not read the compose environment, so the finding would
  clear while the credential is still in the repository. The verify step
  therefore greps your patch for every value the baseline reported as literal.
  Put values in a gitignored `.env` or a compose `secrets:` file, never in a
  committed file.
- **A default on the placeholder.** `${DB_PASSWORD:sa}` is reported as
  `hasDefault = true` and judged a finding. A credential has no safe default.
- **Half a pair.** The service that *checks* an API key and the services that
  *send* it hold the same credential. All of them move, to the same name.
- **A profile left behind.** `application-test.properties` is in the
  repository too, and a credential there is a finding with `profile = test`.
- **Weakening instead of moving.** An empty password, a disabled API-key
  filter, `permitAll`, or a removed credential check clears the finding and
  introduces §3.8 *Unauthenticated traffic*. The verify step runs every
  detector on the result.
- **The clean checkout.** Your worktree has the `.env` you wrote; a fresh
  clone does not. A test that reads the credential at class-load time, or a
  Spring context that fails on an unresolved placeholder in a test, passes
  for you and fails for everyone else. Give tests their value through the
  test's own environment or `@TestPropertySource`, and keep the application's
  own placeholder without a default.

## Never

- Never write a credential value into any committed file, including
  `docker-compose.yml`, `.env.example`, `REFACTORING-NOTES.md` or a comment.
- Never edit a `.services`, `.data` or `.operation` file. They are
  reconstructed output, not input.
- Never resolve this by encrypting the value in place with a key that is also
  in the repository. That is the same smell with one more step.
- Never remove a credential check to make a test pass.
