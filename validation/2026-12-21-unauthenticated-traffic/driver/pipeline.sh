#!/usr/bin/env bash
# End-to-end for §3.8: base LSM -> MRF -> LEMMA -> detect -> one proposal for one cause -> record, apply, re-detect -> verify the patch.
set -uo pipefail
E=/Users/phil/Entwicklung/Promotion/worktrees/e2e-exposure-work
A=$E/authentication
LSM=/Users/phil/Entwicklung/MSA-Examples/LakesideMutual
W=/Users/phil/Entwicklung/MSA-Examples/lakeside-review/e2e-authentication
REC=/Users/phil/Entwicklung/MSA-Examples/lakeside-review/lemma-refactorings-e2e-authentication
M=/Users/phil/Entwicklung/Promotion/worktrees/mrf-unauthenticated-traffic
L=/Users/phil/Entwicklung/Promotion/Code/lemma
PLUGIN=$L/de.fhdo.lemma.servicedsl.smells/refactoring-plugin
CLI=/opt/homebrew/bin/claude
MODEL=claude-fable-5-1
CAUSE=${CAUSE:-authentication:PolicyManagement}
ROUND=${ROUND:-1}
BASE=${BASE:-622632f}
CP="$(cat $E/driver/classpath.txt)"
unset CLAUDECODE CLAUDE_CODE_ENTRYPOINT
# Lakeside Mutual declares Java 21 and its tests fail under the JDK 25 the LEMMA tools need (Byte Buddy).
export LEMMA_BUILD_JAVA_HOME="$(/usr/libexec/java_home -v 21)"

phase() { printf '\n=== %s  (%s)\n' "$1" "$(date +%H:%M:%S)"; }
rows() { grep -E '^\| (Findings|Credentials kept in the repository|Operations anyone may invoke|Nodes reachable from outside|Services accepting unauthenticated requests|Services with mutual TLS but no request check|Services with a request check over an unauthenticated transport|Services called by no other service and checking nothing|Services judged authenticated|Services whose authentication could not be judged|Services with no authentication fact|Callers not sending what the callee demands) ' "$1"; grep -E '^- \*\*the request authentication' "$1" || true; }

reconstruct() {  # $1 stage name
    local stage=$1
    phase "reconstruct $stage"
    docker exec mrf-mongo mongosh --quiet mrf --eval 'db.dropDatabase()' > /dev/null
    (cd "$M" && uv run mrf -r -p Java Spring Communication Docker Protobuf Node -t "$W") > "$A/mrf-$stage.log" 2>&1 || { echo "MRF failed, see mrf-$stage.log"; return 1; }
    rm -rf "$A/models-$stage"; mkdir -p "$A/models-$stage"
    "$L/de.fhdo.lemma.reconstruction/tools/reconstruct.sh" --no-build --target "$A/models-$stage" > "$A/reconstruct-$stage.log" 2>&1 || { echo "reconstruct failed, see reconstruct-$stage.log"; return 1; }
    "$L/de.fhdo.lemma.servicedsl.smells/tools/detect-smells.sh" --no-build "$A/models-$stage" --deployment "$A/models-$stage/operation" --report "$A/smells-$stage.md" > "$A/detect-$stage.log" 2>&1
    rows "$A/smells-$stage.md"
}

phase "worktree (round $ROUND, base $BASE)"
if [[ -d "$W/.git" || -f "$W/.git" ]]; then
    git -C "$W" reset -q --hard "$BASE" && git -C "$W" clean -qfd
else
    git -C "$LSM" worktree add -b e2e/unauthenticated-traffic "$W" "$BASE" 2>&1 | tail -1 || exit 1
fi
git -C "$W" log --oneline -1
mkdir -p "$REC"

reconstruct "$ROUND-0-base" || exit 1

phase "propose ($CAUSE)"
java -cp "$E/driver/classes:$CP" E2eAuthenticationProposer "$A/models-$ROUND-0-base" "$W" "$REC" "$CAUSE" "$PLUGIN" "$CLI" "$MODEL" 2>&1 | grep -vE '^(WARNING|log4j|SLF4J)' | grep -E '^(REQUEST|RECORD|PATCH_LINES|PROPOSAL_FAILED|APPLY|COMMIT|NO_REQUEST)'
status=${PIPESTATUS[0]}
if [[ $status -ne 0 ]]; then echo "proposer exited $status"; exit 1; fi

reconstruct "$ROUND-1-after" || exit 1

phase "final tree"
git -C "$W" log --oneline "$BASE"..HEAD
git -C "$W" status --short | head
git -C "$W" diff --stat "$BASE"..HEAD | tail -1

phase "verify the patch"
for folder in $(ls -td "$REC"/*/ | head -1); do
    base=$(awk '$1=="base"{print $2}' "$folder/model.txt")
    cause=$(awk '$1=="cause"{print $2}' "$folder/model.txt")
    phase "verify $cause base=$base"
    (cd "$L" && de.fhdo.lemma.servicedsl.smells/tools/verify-refactoring.sh --proposal "$folder" --source "$LSM" --models "$A/models-$ROUND-0-base" --mrf "$M" --base "$base") 2>&1 | grep -E '^\s+(PASS|FAIL|SKIP)|^\s{8}\S|baseline:|addressed cause|REPAIR|GATE FAILED|NOT MEASURED|^  note|declared losses|coverage lost'
done
phase "done"
