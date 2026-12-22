# Validation package: Centralized authorization on Lakeside Mutual

The sixth security smell of Ponce et al. (2022) this toolchain detects,
and the first whose end-to-end run on Lakeside Mutual ends at the
detection: no edge of the system enforces authorization, so the smell - the
paper's *"authorization only at the edge, no control at the
microservices-level"* - is not there to find, and this package records
that measurement rather than a repair. Everything a
reviewer needs to repeat it is here: the fresh worktree and database, the
report, the models the verdict was read from, the driver that would have
proposed, and what it said instead.

> Ponce, Soldani, Astudillo, Brogi: Smells and refactorings for microservices
> security. *JSS* 192 (2022) 111393, **§3.10 Centralized authorization**.
> *"the microservice-based application only handles authorization
> centrally, typically at the edge, while it does not enact any
> fine-grained authorization control at the microservices-level."*
> Suggested refactoring: **Use Decentralized Authorization**.

The first version of this package, written the same day, read the smell as
the *decision* taken in one place and reported Lakeside Mutual as
*decentralized*. The paper's definition, checked against its text and
against OWASP's microservices guidance, is the one quoted above; the rule,
the facts and this package were corrected to it before anything was pushed.
The run was repeated with the corrected rule.

**Status: open.** This package measures a detection, not a repair. §3.10 is
not finished; it is to be returned to when the runnable fixture system
(backlog A'') exists, and a measured proposal will get a package of its own.

## 1. What was run

| | |
|---|---|
| Sample system | Lakeside Mutual at `622632f`, a fresh worktree on branch `e2e/centralized-authorization`, no patch |
| Reconstruction | `uv run mrf -r -p Java Spring Communication Docker Protobuf Node -t <worktree>` into a dropped database: 5 contexts, 5 microservices, 11 operation nodes |
| Models | `reconstruct.sh`; 5 domain, 5 service, 1 operation model |
| Detection | `detect-smells.sh <models> --deployment <models>/operation` |
| Proposer | `driver/E2eAuthorizationProposer.java`, the headless stand-in for the §3.10 quickfix: detect, build the system's request where there is one, propose, record, apply |
| Date | 2026-12-21, 17:52 (first run 17:29 with the superseded rule); the whole run 5 seconds, no model invoked |

## 2. What it measured

`reports/smells-0-base.md`:

| | |
|---|---|
| **Authorization of the system** | **not applicable, no edge enforces** |
| Edge nodes enforcing authorization | 0 of 1: Proxy, the NGINX load-balancing demonstration of the Customer Core, `EdgeAuthorization(authorization = "none")` - its `nginx.conf` forwards and checks nothing |
| Services checking requests themselves | 2: CustomerCore (an API key against its own `apikey.validkeys`), CustomerSelfService (a user token against a key built in code) |
| Services checking nothing themselves | 2: CustomerManagement, PolicyManagement - listed apart, §3.8's and §3.1's findings |
| Services with no authorization fact | 1: RiskManagement, Node |
| The other smells | §3.7 11, §3.6 12, §3.1 18, §3.2 6, §3.8 3, unchanged |

The proposer step, verbatim from `driver/pipeline.log`:

```
VERDICT not applicable, no edge enforces edges=[Proxy: none] checking=[CustomerCore, CustomerSelfService] trusting=[CustomerManagement, PolicyManagement] unexamined=[RiskManagement] reason=no edge enforces authorization, so nothing is central; CustomerManagement, PolicyManagement check nothing, which §3.8 and §3.1 report
NO_REQUEST the system's authorization is not applicable, no edge enforces; nothing to resolve
```

`RefactoringRequests.ofAuthorization` returned no request, so no skill was
invoked, no patch produced, no record written, nothing applied.

## 3. What the evidence does and does not establish

**Established.** On the models of `622632f`, the one edge node of Lakeside
Mutual enforces nothing, so no service trusts a gateway's identity in place
of its own check: the smell as the paper defines it is absent. The two
services that check nothing are open rather than centrally guarded, and
the report hands them to §3.8 and §3.1, where they are findings. The
detection, the rule and the request factory behave on the real system as
the fixture tests say: no enforcing edge, no finding, no request.

**Established about the apparatus.** The negative path of the resolution
tooling - detection to proposer to *nothing to do* - runs end to end on a
clean system without a model call. A run that had produced a request here
would have been a defect.

**Not established.** The positive path on a running system: a proposal
generated for a system whose gateway authorizes in front of services that
do not, applied, built, started, and probed past the edge. The skill, the
prompt, the record and the gates are tested on
`de.fhdo.lemma.servicedsl.smells/test/fixtures/authorization.operation`
over `authorization.services`, which are models, not a system that runs;
the verify script's `authorization:` branch is syntax-checked and not
exercised. That needs the runnable fixture system the backlog lists
(section A''), shared with §3.9 and §3.8's OpenID Connect case.

**One step away.** §3.2's generated gateway (`validation/2026-12-17-public-exposure/`)
fronts every backend and enforces nothing; put the Customer Core's API-key
check into that nginx instead of into the two open backends, and this
smell appears exactly as the paper describes it, with the report naming
CustomerManagement and PolicyManagement as the services trusting the edge
alone. That the §3.8 run put the check into the service and not into the
gateway is what kept it from arising.

## 4. Environment

| | |
|---|---|
| MRF | branch `feat/centralized-authorization`, the reader commits before this package |
| LEMMA | branch `feat/centralized-authorization`; `tools/check.sh` 587 checks |
| Sample | `622632f`, unpatched |
| Java | Homebrew OpenJDK 25.0.5.1 for the tools; Microsoft OpenJDK 21.0.12.1 as `LEMMA_BUILD_JAVA_HOME`, not needed in this run |
| MongoDB | 7.0.43 in Docker 29.8.2 |
| Machine | one developer machine, macOS 27.0, arm64 |

## 5. Artefacts

| Where | What |
|---|---|
| `reports/smells-0-base.md` | the detection report of the clean system, all six smells |
| `models/` | the models the verdict was read from: `architecture.operation` with the edge node's `EdgeAuthorization`, and the service models of the two checking services and one checking nothing |
| `driver/` | `pipeline.sh`, `E2eAuthorizationProposer.java`, `pipeline.log` |
| MRF `docs/centralized-authorization.md` | the design and measurement of the keys |
| LEMMA `de.fhdo.lemma.servicedsl.smells/test/fixtures/authorization*.{services,operation}` | the fixtures the rule is tested against, every outcome once |
