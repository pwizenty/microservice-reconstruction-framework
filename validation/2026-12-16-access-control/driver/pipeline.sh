#!/usr/bin/env bash
# End-to-end for §3.1: base LSM -> MRF -> LEMMA -> detect -> per cause: propose, record, apply, re-detect -> verify each patch.
set -uo pipefail
E=/private/tmp/claude-501/-Users-phil-Entwicklung-Promotion-Code/1060dacf-042b-4a46-a134-d5402a411782/scratchpad/e2e
A=$E/access
LSM=/Users/phil/Entwicklung/MSA-Examples/LakesideMutual
W=/Users/phil/Entwicklung/MSA-Examples/lakeside-review/e2e-access
REC=/Users/phil/Entwicklung/MSA-Examples/lakeside-review/lemma-refactorings-e2e-access
M=/private/tmp/claude-501/-Users-phil-Entwicklung-Promotion-Code/1060dacf-042b-4a46-a134-d5402a411782/scratchpad/mrf-access
L=/Users/phil/Entwicklung/Promotion/Code/lemma
PLUGIN=$L/de.fhdo.lemma.servicedsl.smells/refactoring-plugin
CLI=/opt/homebrew/bin/claude
MODEL=claude-fable-5-1
KEEP_OPEN=none
CP="$(cat $E/driver/classpath.txt)"
unset CLAUDECODE CLAUDE_CODE_ENTRYPOINT

phase() { printf '\n=== %s  (%s)\n' "$1" "$(date +%H:%M:%S)"; }
rows() { grep -E '^\| (Findings|Credentials kept in the repository|Operations anyone may invoke|Operations judged guarded|Operations open on purpose|Operations that could not be judged|Services with no access-control fact) ' "$1"; grep -E '^- \*\*the access control' "$1" || true; }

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

phase "worktree"
git -C "$LSM" worktree add -b e2e/access-control "$W" 622632f 2>&1 | tail -1 || exit 1
git -C "$W" log --oneline -1
mkdir -p "$REC"

reconstruct 0-base || exit 1
prev=0-base
i=0
for cause in access:PolicyManagement access:CustomerManagement; do
    i=$((i+1))
    phase "propose $cause (models of $prev)"
    java -cp "$E/driver/classes:$CP" E2eAccessProposer "$A/models-$prev" "$W" "$REC" "$KEEP_OPEN" "$cause" "$PLUGIN" "$CLI" "$MODEL" 2>&1 | grep -vE '^(WARNING|log4j|SLF4J)' | grep -E '^(REQUEST|RECORD|PATCH_LINES|PROPOSAL_FAILED|APPLY|COMMIT|NO_REQUEST)'
    status=${PIPESTATUS[0]}
    if [[ $status -ne 0 ]]; then echo "proposer exited $status for $cause"; exit 1; fi
    stage="$i-after-${cause#access:}"
    reconstruct "$stage" || exit 1
    prev=$stage
done

phase "final tree"
git -C "$W" log --oneline 622632f..HEAD
git -C "$W" status --short | head

phase "verify each patch"
for folder in "$REC"/*/; do
    base=$(awk '$1=="base"{print $2}' "$folder/model.txt")
    cause=$(awk '$1=="cause"{print $2}' "$folder/model.txt")
    case "$cause" in
        access:PolicyManagement)   models="$A/models-0-base" ;;
        access:CustomerManagement) models="$A/models-1-after-PolicyManagement" ;;
    esac
    phase "verify $cause base=$base"
    (cd "$L" && de.fhdo.lemma.servicedsl.smells/tools/verify-refactoring.sh --proposal "$folder" --source "$LSM" --models "$models" --mrf "$M" --base "$base") 2>&1 | grep -E '^\s+(PASS|FAIL|SKIP)|baseline:|addressed cause|REPAIR|GATE FAILED|NOT MEASURED|^  note'
done
phase "done"
