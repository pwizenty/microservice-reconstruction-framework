# Plan: §3.3 Unnecessary privileges to microservices

**The only plan in this folder whose facts the corpus does not contain at all.**
Not "the facts say the system is clean" — there is nothing in either sample
system from which this smell could be decided in either direction.

## 1. The smell

Ponce et al. §3.3: a microservice is granted more privileges than it needs, so
compromising it yields more than it should. Violates confidentiality **and**
integrity. 12 of the 58 studies.

Suggested refactoring: **Follow the Least Privilege Principle**, classified in
the paper as a use of established security protocols.

## 2. What a detection needs

| | |
|---|---|
| What privileges each service is granted | missing entirely |
| What it needs | **not derivable from any source** |
| Where the grant is declared | Kubernetes RBAC, IAM policies, database grants, container capabilities |

**Row two is why this smell is the hardest of the ten for a reconstruction.**
"Unnecessary" is a comparison against need, and need is not written down
anywhere. Every other plan here decides a property of the system as configured;
this one decides a property of the gap between configuration and intent.

What a reconstruction can deliver is the **grant side**, plus a small number of
grants that are unnecessary by definition rather than by comparison — a
container running as root, a wildcard RBAC rule, `privileged: true`. Those are
decidable. "This service has three database grants and needs two" is not.

## 3. What MRF reads today

| | |
|---|---|
| `kubernetes/manifests/**` | **nothing.** MRF does not read Kubernetes at all — backlog A4 |
| Container capabilities, user, `privileged` | nothing. The Docker plugin reads `services`, `build`, `context`, `image`, `depends_on` only |
| Database grants | nothing, and they are usually not in the repository |
| IAM policies | nothing |

## 4. The facts to reconstruct

All on the **operation node**, like §3.2, and from files MRF does not open today.

**From the deployment descriptor:**

| Field | Values | From |
|---|---|---|
| `runAsUser` | the uid, `root` where 0 or unset with a root image, `unresolved` | compose `user:`, Kubernetes `securityContext.runAsUser` |
| `privileged` | `true`, `false`, `unresolved` | compose `privileged:`, Kubernetes `securityContext.privileged` |
| `addedCapabilities` | the capability names added | compose `cap_add:`, Kubernetes `capabilities.add` |
| `readOnlyRootFilesystem` | `true`, `false`, `unresolved` | Kubernetes `securityContext` |
| `hostMounts` | host paths mounted into the container | compose `volumes:`, Kubernetes `hostPath` |
| `valueSource` | the file | the reader |

**From Kubernetes RBAC, where it exists:**

| Field | Values | From |
|---|---|---|
| `serviceAccount` | the account name, `default` where unset | `spec.serviceAccountName` |
| `rules` | one entry per rule, as `<verbs>/<resources>` | `Role`, `ClusterRole` |
| `scope` | `namespace`, `cluster` | `Role` versus `ClusterRole` |
| `valueSource` | the file | the reader |

`rules` as a list of strings is a compromise forced by `Data.values` being flat.
**A7 is what this fact actually needs**, and until it exists the rules are a
joined string, which a detection can match and a reader can read.

## 5. The LEMMA side

Deployment aspects, as §3.2 introduces:

```text
deployment aspects {
    // What the deployment grants a node beyond running its process.
    aspect ContainerPrivileges<singleval> for containers, infrastructure {
        string runAsUser;
        string privileged;
        string addedCapabilities;
        string readOnlyRootFilesystem;
        string hostMounts;
    }
    // The identity a node acts under, and what it may do with it.
    aspect ServiceAccountGrant for containers, infrastructure {
        string serviceAccount;
        string rules;
        string scope;
    }
}
```

**Depends on §3.2 having answered whether the operation DSL accepts aspects on
containers.** If it does not, these become `default values`, and `rules` as a
default value is unpleasant enough that A7 and the DSL question should both be
settled before this plan starts.

## 6. The detection rule

Only the decidable-by-definition cases produce findings:

| Input | Outcome |
|---|---|
| `privileged = true` | **finding** |
| `runAsUser = root` | **finding** |
| `addedCapabilities` non-empty | **finding**, naming them |
| a `rules` entry with a wildcard verb or resource | **finding** |
| `scope = cluster` where a namespace role would do | **finding** — the one judgement here that is a comparison, and it is defensible because a cluster-wide grant is broader than any single-namespace need |
| `serviceAccount = default` with no rules | judged clean, **and listed**. The default account usually grants little, and saying nothing about it would hide that nothing was checked |
| everything else | **not decidable.** There is no need to compare against |
| no facts at all | **never looked at** |

Root cause: `privileges:<node>`.

**The report has to state what fraction was not decidable**, and for most systems
that will be most of it. A report that shows three findings and does not say that
forty grants were not judged misrepresents its own coverage — which is the exact
failure `DeploymentCoverage` was added to prevent for §3.7.

## 7. What the corpus offers

Measured across Lakeside Mutual's **ten Kubernetes manifests** at `622632f`:

```text
securityContext    0 files      capabilities      0 files
serviceAccount     0 files      resources         0 files
runAsUser          0 files      ingress           0 files
privileged         0 files      NetworkPolicy     0 files
```

**Nothing. Not one of the eight keys appears in any manifest.** The compose file
sets no `user:`, no `cap_add:` and no `privileged:` either.

So the sample's result is `not decidable` for every node, and
`runAsUser = unresolved` throughout — except that the base images
(`eclipse-temurin:21-jre`, `nginx`, `node`) run as root by default, which is
**exactly the inference this plan must not make**: the manifest does not say so,
and deriving `root` from an image name would be a guess dressed as a fact.

Both the finding case and the clean case are **fixture-only**, and the fixture
would be a Kubernetes manifest set this toolchain has never read.

park-and-charge has no Kubernetes manifests at all.

## 8. Cost and dependencies

| | |
|---|---|
| New MRF code | **a Kubernetes manifest reader — A4, which does not exist** — plus compose security keys, two meta-data facts on operation nodes |
| New LEMMA code | two deployment aspects in four technology models, a detector over the operation graph, report section, fixtures |
| Depends on | **A4** (Kubernetes reading, large), **§3.2** (whether deployment aspects work), and **A7** for the rules list to carry more than one piece of evidence |
| Blocks | nothing |
| Size | large, and the largest of the ten once A4 is counted |

## 9. The resolution

As §3.7's (ADR-0010), restricted to what §6 can find: the grants that are
unnecessary by definition. A resolution for "three grants where two would do"
does not exist, because the finding does not.

**Refactoring**: *Follow the Least Privilege Principle*, applied to the
deployment descriptor rather than to the service — the patch edits compose
and Kubernetes files, as §3.2's does, and no Java.

**One invocation covers one cause, `privileges:<node>`**: every definitional
finding on that node.

**Skill**: `resolve-unnecessary-privileges`, citing §3.3. References:

| Recipe | Covers |
|---|---|
| `references/container-user.md` | `user:` in compose, `runAsUser` / `runAsNonRoot` in a `securityContext`; and the `Dockerfile` `USER` line, because the base images here run as root by default and a descriptor that says nothing inherits that — the recipe sets it in the descriptor so the reader sees it |
| `references/capabilities.md` | drop `privileged: true`, drop `cap_add`, add `capabilities.drop: [ALL]` where Kubernetes |
| `references/rbac.md` | a wildcard `Role` rule narrowed to the verbs and resources the manifests actually show the service using — the one comparison the skill may make, because the manifests state the need |
| `references/host-mounts.md` | a `hostPath` or host volume replaced by a named volume |

**Invariants**:

- Never narrow a grant the detection did not report. `not decidable` means
  the toolchain cannot say whether the grant is needed, and a patch that
  removes it anyway is a guess that gate 4 may or may not catch.
- Never resolve `runAsUser = root` by adding `runAsNonRoot: true` alone; a
  container whose image has no non-root user then fails to start, which gate
  4 shows and the recipe prevents.
- Never edit the models.

**Definition of done, in MRF's recognition rules**:

| Cause | Done when MRF reconstructs |
|---|---|
| `privileges:<node>` | `ContainerPrivileges` with `privileged = false`, `runAsUser` a non-zero uid, `addedCapabilities` empty; every `ServiceAccountGrant.rules` entry without a wildcard, `scope = namespace`; nothing `unresolved` that was resolved before |

**Gates**:

1. The cause is gone, and the *not decidable* fraction the report states
   (§6) did not change — the patch did not touch what it could not judge.
2. Build in the worktree.
3. Build on a clean checkout.
4. The system starts **as the non-root user**, which is the probe: a
   process that needs port 80 or a root-owned volume fails here. For
   Kubernetes, the manifests apply to a local cluster and the pods reach
   `Ready`; that is a fifth gate this toolchain has never run, and it is part
   of A4's cost.

**What the corpus can verify**: nothing. No manifest and no compose file in
either sample declares any of the eight keys, so there is no finding, and
both the finding and the patch are **fixture-only** — a manifest set with a
`privileged: true` and a wildcard role, invented for the test.

**What it cannot verify**: need. Stated for the third time in this plan
because it is the definition of the smell: the gates prove the system still
starts with less, not that less is enough for every code path.

**Dependency**: A4 and §3.2, as §8 says. There is no reason to write this
skill before the reader exists, and the reader should be built for §3.2 and
§3.7's mesh facts first.

## 10. Not in this plan

- **Comparing granted privileges against needed ones.** Not derivable; stated
  once more here because it is the smell's own definition and the plan
  deliberately does not deliver it.
- **Database grants.** Usually not in the repository. The datasource user is
  readable — §3.5's `urlProperty` — and what it may do is not.
- **Cloud IAM.** Terraform or CloudFormation would be a third deployment reader.
- **Linux capabilities a base image grants implicitly.**
- **Resource limits.** `resources` is reconstructed as part of A4's general work
  but exhausting CPU is availability, not one of this smell's properties.

## 11. Open questions

- **Should this plan be started at all before A4 exists for its own sake?** A4
  is worth doing for §3.2, §3.7's mesh facts and §3.5's deployment-supplied
  credentials. **Recommendation:** do A4 as its own step driven by those three,
  and let this plan be the thing that *uses* it rather than the thing that
  justifies it. Starting here means building a Kubernetes reader to serve a rule
  that will return "not decidable" on every system available.
- Is "runs as root" this smell or a different one? The paper's §3.3 is about
  privileges granted to a microservice, and the container's user is exactly
  that. **Recommendation:** keep it here, and say in the report that it is the
  one privilege decidable without knowing need.
