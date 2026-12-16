
> The first run below was called NOT MEASURED because the in-place gate skipped where a patch generates no key material; the skip was the gate repeating the clean one, which passed. The gate was corrected to pass on the clean verdict in that case (LEMMA e7633c7e) and the record was re-verified: the second run is the verdict.

## Verification, 2026-12-16T10:58:04Z

**NOT MEASURED** — 5 passed, 0 failed, 1 skipped.

Extent of the patch: 16 file(s), +468/-5 line(s). Not a gate - no number of files is the
right one - but the claim that model-level input bounds a refactoring
is a claim about extent, so it is counted rather than recalled.

Declared losses: none. A peer this patch can no longer
reach, as the start gate measured it against the unpatched system.
Reported rather than folded into the verdict, because a patch that
loses a monitoring scrape and declares it is not the same result as
one that loses nothing, and both pass the four gates.

Test coverage lost: none declared. Read from REFACTORING-NOTES.md,
not detected - a proposal that declares nothing reads "none
declared", which is a statement about the notes.

- PASS clean: the patch applies to a clean checkout and the build is green
- PASS smell: findings fell from 6 to 0, and the addressed cause access:CustomerManagement has none left
- PASS whitelist: nothing is declared open that the request did not name
- PASS readable: the chain of CustomerManagement still reconstructs as rules
- PASS starts: the system comes up with the patch applied, and reports no unreachable peer the unpatched system does not report too
- SKIP inplace: no key-material command and none found in the patch, so this would only repeat the clean gate

A skipped gate is not a passed one: NOT MEASURED means the
refactoring has not been shown to resolve the smell, only that
nothing checked contradicts it. REPAIR PARTIAL means every gate
passed and a peer is nevertheless gone, declared in the notes.
REPAIR COMPLETE means every gate passed and nothing was lost, which
is still not the same as the application being secure: the gates
cover this smell, this deployment and the declared scope only.

## Verification, 2026-12-16T11:04:21Z

**REPAIR COMPLETE** — 6 passed, 0 failed, 0 skipped.

Extent of the patch: 16 file(s), +468/-5 line(s). Not a gate - no number of files is the
right one - but the claim that model-level input bounds a refactoring
is a claim about extent, so it is counted rather than recalled.

Declared losses: none. A peer this patch can no longer
reach, as the start gate measured it against the unpatched system.
Reported rather than folded into the verdict, because a patch that
loses a monitoring scrape and declares it is not the same result as
one that loses nothing, and both pass the four gates.

Test coverage lost: none declared. Read from REFACTORING-NOTES.md,
not detected - a proposal that declares nothing reads "none
declared", which is a statement about the notes.

- PASS clean: the patch applies to a clean checkout and the build is green
- PASS inplace: no key material to generate, so the clean build is the build in place
- PASS smell: findings fell from 6 to 0, and the addressed cause access:CustomerManagement has none left
- PASS whitelist: nothing is declared open that the request did not name
- PASS readable: the chain of CustomerManagement still reconstructs as rules
- PASS starts: the system comes up with the patch applied, and reports no unreachable peer the unpatched system does not report too

A skipped gate is not a passed one: NOT MEASURED means the
refactoring has not been shown to resolve the smell, only that
nothing checked contradicts it. REPAIR PARTIAL means every gate
passed and a peer is nevertheless gone, declared in the notes.
REPAIR COMPLETE means every gate passed and nothing was lost, which
is still not the same as the application being secure: the gates
cover this smell, this deployment and the declared scope only.
