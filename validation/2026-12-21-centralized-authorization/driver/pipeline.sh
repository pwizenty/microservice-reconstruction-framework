#!/usr/bin/env bash
# End-to-end for §3.10 on a clean Lakeside Mutual: fresh worktree, fresh database, MRF, LEMMA, detection, and the proposer step - which proposes only where the system is centralized.
set -uo pipefail
E=/Users/phil/Entwicklung/Promotion/worktrees/e2e-exposure-work
A=$E/authorization
LSM=/Users/phil/Entwicklung/MSA-Examples/LakesideMutual
W=/Users/phil/Entwicklung/MSA-Examples/lakeside-review/e2e-authorization
REC=/Users/phil/Entwicklung/MSA-Examples/lakeside-review/lemma-refactorings-e2e-authorization
M=/Users/phil/Entwicklung/Promotion/worktrees/mrf-centralized-authorization
L=/Users/phil/Entwicklung/Promotion/Code/lemma
PLUGIN=$L/de.fhdo.lemma.servicedsl.smells/refactoring-plugin
CLI=/opt/homebrew/bin/claude
MODEL=claude-fable-5-1
BASE=${BASE:-622632f}
CP="$(cat $E/driver/classpath.txt)"
unset CLAUDECODE CLAUDE_CODE_ENTRYPOINT
export LEMMA_BUILD_JAVA_HOME="$(/usr/libexec/java_home -v 21)"
phase() { printf '\n=== %s  (%s)\n' "$1" "$(date +%H:%M:%S)"; }

phase "worktree (base $BASE)"
if [[ -d "$W/.git" || -f "$W/.git" ]]; then git -C "$W" reset -q --hard "$BASE" && git -C "$W" clean -qfd
else git -C "$LSM" worktree add -b e2e/centralized-authorization "$W" "$BASE" 2>&1 | tail -1 || exit 1; fi
git -C "$W" log --oneline -1
mkdir -p "$REC"

phase "reconstruct"
docker exec mrf-mongo mongosh --quiet mrf --eval 'db.dropDatabase()' > /dev/null
(cd "$M" && uv run mrf -r -p Java Spring Communication Docker Protobuf Node -t "$W") > "$A/mrf.log" 2>&1 || { echo "MRF failed"; exit 1; }
docker exec mrf-mongo mongosh --quiet mrf --eval 'print(db.context.countDocuments() + " contexts, " + db.microservice.countDocuments() + " microservices, " + db.operation.countDocuments() + " operation nodes")'
rm -rf "$A/models"; mkdir -p "$A/models"
"$L/de.fhdo.lemma.reconstruction/tools/reconstruct.sh" --no-build --target "$A/models" > "$A/reconstruct.log" 2>&1 || { echo "reconstruct failed"; exit 1; }
"$L/de.fhdo.lemma.servicedsl.smells/tools/detect-smells.sh" --no-build "$A/models" --deployment "$A/models/operation" --report "$A/smells.md" > "$A/detect.log" 2>&1
echo "detect exit $?"
grep -E '^\| (Findings|Credentials kept in the repository|Operations anyone may invoke|Nodes reachable from outside|Services accepting unauthenticated requests|Authorization of the system|Services delegating authorization|Services deciding authorization locally|Services deciding nothing|Services with no authorization fact) ' "$A/smells.md"

phase "propose (authorization:system, if the system is centralized)"
java -cp "$E/driver/classes:$CP" E2eAuthorizationProposer "$A/models" "$W" "$REC" "$PLUGIN" "$CLI" "$MODEL" 2>&1 | grep -vE '^(WARNING|log4j|SLF4J)' | grep -E '^(VERDICT|REQUEST|RECORD|PATCH_LINES|PROPOSAL_FAILED|APPLY|COMMIT|NO_REQUEST)'
echo "proposer exited ${PIPESTATUS[0]}"
phase "done"
