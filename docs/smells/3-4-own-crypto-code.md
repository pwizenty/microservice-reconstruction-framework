# Plan: §3.4 Own crypto code

**The one smell whose evidence is the absence of a name rather than its
presence**, and the one most likely to produce false positives if built the
obvious way.

## 1. The smell

Ponce et al. §3.4: a microservice implements cryptography itself instead of using
an established library. Violates confidentiality, integrity and authenticity. 9
of the 58 studies — the second-least-covered of the ten.

Suggested refactoring: **Use Established Encryption Technologies**, by way of
established security libraries.

## 2. What a detection needs

| | |
|---|---|
| Where the system performs a cryptographic operation | missing |
| Whether it does so through an established library | partly derivable — a library's names are readable |
| Whether a hand-written implementation exists | **this is the hard half** |

A detection has two possible shapes, and they fail differently.

**By library name** — list the established libraries, report a service that
performs crypto without one. Needs to know the service performs crypto at all,
which is the missing fact.

**By implementation signature** — recognise the shape of a hand-rolled cipher:
XOR over a byte array, a substitution table, a hand-written S-box, a loop over
`char` arithmetic. Catches the real thing and reports every checksum, hash-code
override and encoding helper along with it.

**Neither is reliable, and the plan says so rather than pretending otherwise.**
What a reconstruction can honestly deliver is the *first* shape with a stated
precision limit.

## 3. What MRF reads today

| | |
|---|---|
| Class and method names, parameters, annotations | the Java plugin, through `ljavalang` |
| Imports | available in the parse tree, not currently reconstructed as a fact |
| Dependencies | **not read at all.** No `pom.xml` or `build.gradle` reader exists |

Imports are the closest thing to an answer that is already in reach, and they
are not kept.

Measured: `BCrypt` appears in **4 files** of Lakeside Mutual — an established
library, so the sample demonstrates the smell's *absence*. There is no
hand-rolled cryptography in either sample system.

## 4. The facts to reconstruct

Two facts, and the second is the one that makes the first usable.

**On the microservice** — what cryptographic library it uses:

| Field | Values | From |
|---|---|---|
| `library` | `jca`, `bouncyCastle`, `springSecurityCrypto`, `tink`, `jasypt`, `nodeCrypto`, `unresolved` | imports and dependency coordinates |
| `primitive` | `hash`, `symmetric`, `asymmetric`, `signature`, `passwordHash`, `random` | the API used |
| `algorithm` | the algorithm string where it is a literal, e.g. `AES/CBC/PKCS5Padding`, `SHA-256` | the call's argument |
| `valueSource` | the file | the reader |

**On the microservice** — a candidate hand-written implementation, reported as a
*candidate* and never as a finding by itself:

| Field | Values | From |
|---|---|---|
| `indicator` | `xorLoop`, `byteSubstitution`, `charArithmetic`, `customDigest`, `handRolledRandom` | name and shape matching |
| `location` | the qualified name of the method | the parse tree |
| `usesEstablishedLibrary` | `true` where the same class also imports a known library | imports |
| `valueSource` | the file | the reader |

`usesEstablishedLibrary` exists purely to suppress the commonest false positive:
a class that calls a cipher *and* loops over bytes to pad or encode the result.

## 5. The LEMMA side

```text
// A cryptographic operation a service performs, and through what.
aspect CryptographicUse for microservices {
    string library;
    string primitive;
    string algorithm;
}

// A candidate hand-written cryptographic implementation. A candidate, not a
// finding: the detection decides, and it needs the context below.
aspect CryptographicImplementationCandidate for microservices {
    string indicator;
    string location;
    string usesEstablishedLibrary;
}
```

The second aspect's name is deliberately long. An aspect called `OwnCrypto`
would be a smell name in a technology model, which rule 1 of this folder
forbids.

## 6. The detection rule

| Input | Outcome |
|---|---|
| a candidate with `usesEstablishedLibrary = false`, in a service with no `CryptographicUse` of the matching `primitive` | **finding** |
| a candidate with `usesEstablishedLibrary = true` | judged clean, **and listed** — the reviewer should see what was suppressed and why |
| `CryptographicUse` with a known `library` and no candidate | judged clean |
| no facts of either kind | **never looked at**. A service that performs no cryptography is indistinguishable from one that was not read |
| a candidate in a service whose imports could not be resolved | **not decidable** |

Root cause: `crypto:<service>`.

**Every finding of this rule must quote `location` and `indicator` in its
reason**, because this is the one rule in the folder whose output a reviewer has
to check by reading the code. A finding that says "own crypto code in
CustomerCore" and nothing more is unusable.

## 7. What the corpus offers

| | |
|---|---|
| Established use | `BCrypt` in 4 files — `springSecurityCrypto`, `primitive = passwordHash` |
| Hand-rolled implementations | **none** |
| Expected verdict | clean for every service, with the four `BCrypt` uses listed |

So the corpus tests **only** that the rule does not fire. The positive case is
**fixture-only**, and the fixture has to contain a plausible hand-rolled cipher
— which means writing bad cryptography on purpose, in a test fixture, clearly
labelled as such and never exported.

That is a real constraint on this plan: it cannot be validated against anything
real that is available here, and a rule that has never fired on a true positive
is a rule nobody should trust. **It is last in the suggested order for that
reason, not because the code is hard.**

## 8. Cost and dependencies

| | |
|---|---|
| New MRF code | an import reader (new fact family), a dependency reader for `pom.xml`/`package.json`, a shape matcher over the parse tree, `mrf/utilities/crypto.py` for the name tables, two meta-data facts |
| New LEMMA code | two aspects in four technology models, a detector, report section, at least three fixtures |
| Depends on | nothing, but the dependency reader is new ground and would also serve §3.6 and §3.9 |
| Blocks | nothing |
| Size | large, and the shape matcher is the only part of this folder that is not name-based reading |

**This is the one plan where the shape matcher comes close to parsing for
semantics** rather than scanning for an API name. ADR-0003 is about using
`ljavalang` rather than writing a parser, so walking its tree does not
contradict it — but the step from "a name appears" to "this loop looks like a
cipher" is a change in kind, and it should be called out in the review rather
than slipped in.

## 9. The resolution

As §3.7's (ADR-0010). The one resolution whose finding a reviewer has to read
the code to believe (§6), so the request carries `location` and `indicator`
verbatim and the patch is expected to be small: one method replaced by one
library call.

**Refactoring**: *Use Established Encryption Technologies*.

**One invocation covers one cause, `crypto:<service>`**: every candidate the
detection reported in the service.

**Skill**: `resolve-own-crypto-code`, citing §3.4. References:

| Recipe | Covers |
|---|---|
| `references/jca-replacements.md` | which JCA or Spring Security Crypto call replaces which indicator: `customDigest` → `MessageDigest`, `xorLoop`/`byteSubstitution` → `Cipher` with AES-GCM, `handRolledRandom` → `SecureRandom`, password hashing → `BCryptPasswordEncoder` |
| `references/format-compatibility.md` | data already written by the old code: a converter that reads the old format and writes the new, or a migration — the request decides, the skill never silently breaks stored data |
| `references/node-crypto.md` | the same for a Node service through `crypto` |

**Invariants**:

- Never "fix" a candidate by renaming or moving it; `indicator` matches shape,
  and the detection runs on the result.
- Never pick a weak algorithm. `algorithm` is reconstructed; the verify step
  rejects a patch whose `CryptographicUse` reports `DES`, `MD5`, `SHA-1` for
  anything but a checksum, or an ECB mode.
- Never put a key in the repository — §3.6.
- Never edit the models.

**Definition of done, in MRF's recognition rules**:

| Cause | Done when MRF reconstructs |
|---|---|
| `crypto:<service>` | no `CryptographicImplementationCandidate` with `usesEstablishedLibrary = false` remains in the service, and a `CryptographicUse` with a known `library` and the matching `primitive` exists for each one that was reported |

**Gates**:

1. The cause is gone, and the candidate count fell by exactly the number
   reported — a candidate that vanished because the matcher no longer
   recognises the rewritten shape is the reason gate 1 checks the
   `CryptographicUse` side too.
2. Build in the worktree.
3. Build on a clean checkout.
4. The system starts, and a round trip through the replaced code succeeds —
   for a hash, the same input yields a verifiable result; for a cipher,
   encrypt-then-decrypt returns the input. Where stored data exists, the
   compatibility recipe's reader is exercised on a row written before the
   patch.

**What the corpus can verify**: nothing. Neither sample has a hand-rolled
implementation, so the finding, the patch and all four gates are
**fixture-only**, and the fixture contains bad cryptography on purpose, labelled
as such and never exported. This is also the one skill that cannot be tried
against a real worktree before it ships, which argues — as §11 already does —
for building `CryptographicUse` and its report first and this step last.

**What it cannot verify**: that the replacement is used correctly. An
`AES/GCM/NoPadding` call with a fixed IV is an established library used
wrongly, which is a different smell from the paper's and outside what a
name-based reader sees.

## 10. Not in this plan

- **Judging the strength of an algorithm.** `DES` or `MD5` through the JCA is a
  real problem and a different smell; `algorithm` is reconstructed so a later
  rule can use it, and this one does not.
- **Key management.** §3.6 for the storage of a key, and `keyStore` is already
  one of its `kind` values.
- **Protocol-level cryptography.** §3.7.
- **Custom random-number generation beyond the indicator.** `handRolledRandom`
  is listed as an indicator, and `Math.random()` for a token is a finding of a
  different smell the paper does not list.

## 11. Open questions

- **Is the shape matcher worth building at all?** Without it the rule reduces to
  "this service performs crypto through a known library", which judges nothing.
  With it, precision is unknown and untestable on available systems.
  **Recommendation:** build `CryptographicUse` first and ship the report section
  that lists it; treat the candidate matcher as a separate, later decision with
  its own fixtures. Half of this smell honestly delivered beats all of it
  guessed.
- Should the dependency reader be its own step? It serves three smells and does
  not exist. **Recommendation:** yes, and it probably wants an ADR, since
  reading build files is a new input category for the reconstruction.
