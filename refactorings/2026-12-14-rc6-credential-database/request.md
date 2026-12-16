Use the skill lemma-smell-refactoring:resolve-hardcoded-secrets.

## Finding

Security smell: Hardcoded secrets (Ponce et al. (2022), §3.6).

5 finding(s) of this system share one cause:
**the database credentials, kept in the repository** (`credential:database`).
Resolve the cause, which means every container below: the value of
`spring.datasource.password` leaves the repository and the configuration
keeps a placeholder with no default.

## The facts, as the reconstructed LEMMA operation model states them

**CustomerCoreContainer**
    deploymentBase::_aspects.ConfiguredCredential(property = "spring.datasource.password", kind = "database", valueForm = "literal");
**CustomerManagementBackendContainer**
    deploymentBase::_aspects.ConfiguredCredential(property = "spring.datasource.password", kind = "database", valueForm = "literal");
**PolicyManagementBackendContainer**
    deploymentBase::_aspects.ConfiguredCredential(property = "spring.datasource.password", kind = "database", valueForm = "literal");
**CustomerSelfServiceBackendContainer**
    deploymentBase::_aspects.ConfiguredCredential(property = "spring.datasource.password", kind = "database", valueForm = "literal");
**AppContainer**
    deploymentBase::_aspects.ConfiguredCredential(property = "spring.datasource.password", kind = "database", valueForm = "literal");

The models carry no file paths and no values by design. Locate the
configuration yourself from what each container deploys, and read the value
there. AppContainer and CustomerCoreContainer are two compose services built
from the same module, `customer-core`; one change to its configuration
resolves both.

## Scope

This cause only: the database credentials.

Do NOT touch the following, which are separate causes handled by their own
proposals:
- the apiKey credentials, kept in the repository (`credential:apiKey`)
- the broker credentials, kept in the repository (`credential:broker`)

The user name `spring.datasource.username` is not a credential and stays.

## Done when

- every `spring.datasource.password` of the system reconstructs as a
  `ConfiguredCredential` with `valueForm = "placeholder"` and no `hasDefault`
- the values are supplied through a gitignored `.env` (committed
  `.env.example` with names only) or compose `secrets:`, never through a
  committed file
- every affected service still compiles, and its test suite passes on a
  clean checkout of your patch with no `.env` present
- the system starts under `docker compose` with the values supplied the way
  your patch introduces

The literature's refactoring for this smell is: Encrypt Secrets at Rest.
