# Encrypting the secrets at rest: the step after rc6 and rc7

The two patches move every database password and API key out of the
repository into a gitignored `.env`, which `docker-compose.yml` forwards as
environment variables. That resolves what the detection measures - no
`ConfiguredCredential` with `valueForm = literal` remains - and it is short of
what §3.6 of Ponce et al. (2022) prescribes. The paper's refactoring is
**Encrypt Secrets at Rest**, and its sources add three practices: never store
credentials alongside the application, never in the repository, and never pass
them through environment variables. The patches satisfy the second only; the
`.env` sits beside the application in plain text, and the values reach the
process as environment variables.

Three ways to close the gap, in the order they should be applied.

## 1. Encrypted in the repository: SOPS with age

Keep the secrets *in* the repository, encrypted, so a clone carries ciphertext
and the key lives elsewhere. `sops` (Mozilla, now CNCF) encrypts the values of
a dotenv or YAML file and leaves the names readable; `age` supplies the key
pair.

```bash
age-keygen -o ~/.config/sops/age/keys.txt        # once per developer, never committed
sops --encrypt --age <public-key> secrets.env > secrets.enc.env   # committed
sops --decrypt secrets.enc.env > .env             # gitignored, at run time
```

`.sops.yaml` at the root names the recipients, so a new developer's public key
is one line. `scripts/generate-secrets.sh` becomes `scripts/decrypt-secrets.sh`,
and the start gate finds it under the same `generate*secret*` pattern if it is
named so; otherwise `--certs` names it.

What the toolchain sees: nothing new. The `application.properties` still
holds `${CUSTOMER_CORE_DB_PASSWORD}`, the fact is still `placeholder`, the
verdict still clean. The gain is at rest in the repository, which the paper
asks for and the detection cannot measure.

## 2. Out of the environment: Docker secrets and `configtree`

Environment variables leak into child processes, `docker inspect` and crash
logs. Spring Boot 2.4+ reads a directory of files as properties, one file per
property, which is exactly what a Docker secret mounts under `/run/secrets`:

```yaml
# docker-compose.yml
services:
  customer-core:
    secrets:
      - customer-core-db-password
      - customer-core-api-keys
secrets:
  customer-core-db-password:
    file: ./secrets/customer-core-db-password     # gitignored, or decrypted by sops
  customer-core-api-keys:
    file: ./secrets/customer-core-api-keys
```

```properties
# customer-core/src/main/resources/application.properties
spring.config.import=optional:configtree:/run/secrets/
spring.datasource.password=${customer-core-db-password}
apikey.validkeys=${customer-core-api-keys}
```

The file name becomes the property name, the placeholder references it, and
no environment variable carries a value. Under Docker Swarm the secrets are
encrypted at rest in the Raft log and mounted in a tmpfs; under plain Compose
they are files on the host, which is where step 1 or disk encryption applies.

What the toolchain sees: `valueForm = placeholder`, `placeholder =
customer-core-db-password`. Clean, and the referenced name now says *a file*
rather than *an environment variable* - which the reconstruction could record
once it reads `spring.config.import`, as a `source` field with the values
`environment`, `configtree`, `vault`. That field does not exist yet.

## 3. A secret store: HashiCorp Vault through Spring Cloud Vault

For a deployment rather than a sample, the values rest in Vault, encrypted,
with access per service identity and an audit log:

```properties
spring.config.import=vault://
spring.cloud.vault.uri=https://vault:8200
spring.cloud.vault.authentication=APPROLE
spring.cloud.vault.app-role.role-id=${VAULT_ROLE_ID}
spring.cloud.vault.app-role.secret-id-file=/run/secrets/vault-secret-id
spring.cloud.vault.kv.default-context=customer-core
spring.datasource.password=${db.password}
```

The service fetches `secret/customer-core` at start over TLS; the properties
file references the keys Vault supplies. Kubernetes has the same shape with a
`Secret` mounted as a volume, or with the Vault Agent injector. The one
credential that remains is the bootstrap identity (`secret-id-file`), which is
a Docker or Kubernetes secret as in step 2 - a smaller problem than four
passwords and three keys, and the one every secret store leaves.

What the toolchain sees: the same placeholder facts. It cannot tell Vault
from an environment variable, which is the limit to state in the thesis: the
gates prove that the value left the repository and that the system runs,
not that the store encrypts.

## Which one here

For Lakeside Mutual as a sample system: step 1 now, because it keeps the
repository self-contained and encrypted, and step 2 with it, because
`configtree` is four lines per service and removes the environment variable.
Step 3 is the production answer and adds a Vault container to the deployment
the start gate has to bring up, which is a measurable but larger change.

Neither step changes a verdict of the detection. That is correct and worth
saying: the detection decides whether the repository holds the credential,
and after rc6 and rc7 it does not. How well the value is kept *outside* the
repository is the paper's refactoring and the deployment's responsibility,
and a `source` fact on `ConfiguredCredential` is the one addition that would
let the models say which of the three was applied.
