#!/usr/bin/env bash
# Live probe of a §3.8 patch with a throwaway key: refused without it, answered with it, frontends up.
set -u
W=/Users/phil/Entwicklung/MSA-Examples/lakeside-review/e2e-authentication
cd "$W" || exit 1
git log --oneline -1
export APIKEY_VALIDKEYS="probe-key-pm;probe-key-css"
export POLICY_MANAGEMENT_FRONTEND_APIKEY="probe-key-pm"
export CUSTOMER_SELF_SERVICE_FRONTEND_APIKEY="probe-key-css"
docker compose up -d --build > /tmp/live-up.log 2>&1 || { echo "compose up failed"; tail -5 /tmp/live-up.log; exit 1; }
code() { curl -s -o /dev/null -w '%{http_code}' --max-time 10 "$@"; }
for i in $(seq 1 36); do c=$(code -H 'Authorization: Bearer probe-key-pm' 'http://localhost:8090/policies?limit=1'); [[ "$c" == 200 ]] && break; sleep 5; done
echo "settled after $((i*5))s, policies with key=$c"
sleep 15
echo "--- policy-management-backend"
printf 'GET  /policies?limit=1 no credential            %s\n' "$(code 'http://localhost:8090/policies?limit=1')"
printf 'GET  /policies?limit=1 unknown key              %s\n' "$(code -H 'Authorization: Bearer wrong' 'http://localhost:8090/policies?limit=1')"
printf 'GET  /policies?limit=1 empty bearer             %s\n' "$(code -H 'Authorization: Bearer ' 'http://localhost:8090/policies?limit=1')"
printf 'GET  /policies?limit=1 frontend key             %s\n' "$(code -H 'Authorization: Bearer probe-key-pm' 'http://localhost:8090/policies?limit=1')"
printf 'GET  /policies?limit=1 second key               %s\n' "$(code -H 'Authorization: Bearer probe-key-css' 'http://localhost:8090/policies?limit=1')"
printf 'POST /policies no credential                    %s\n' "$(code -X POST -H 'Content-Type: application/json' -d '{}' 'http://localhost:8090/policies')"
printf 'GET  /customers?limit=1 with key (via Core)     %s\n' "$(code -H 'Authorization: Bearer probe-key-pm' 'http://localhost:8090/customers?limit=1')"
printf 'GET  /actuator/health no credential             %s\n' "$(code 'http://localhost:8090/actuator/health')"
printf 'GET  /actuator/health with key                  %s\n' "$(code -H 'Authorization: Bearer probe-key-pm' 'http://localhost:8090/actuator/health')"
printf 'OPTIONS /policies preflight from :3010          %s\n' "$(code -X OPTIONS -H 'Origin: http://localhost:3010' -H 'Access-Control-Request-Method: GET' -H 'Access-Control-Request-Headers: authorization' 'http://localhost:8090/policies')"
echo "--- untouched services"
printf 'GET  :8100/customers?limit=1 (CustomerManagement) %s\n' "$(code 'http://localhost:8100/customers?limit=1')"
printf 'GET  :8110/customers?limit=1 no key (Core)        %s\n' "$(code 'http://localhost:8110/customers?limit=1')"
echo "--- frontends and their injected key"
for p in 3000 3010 3020; do printf 'GET localhost:%s/  %s\n' "$p" "$(code http://localhost:$p/)"; done
curl -s http://localhost:3010/__ENV.js 2>/dev/null | grep -oE 'VUE_APP_POLICY_MANAGEMENT_APIKEY[^,}]*' | sed 's/probe-key-pm/<key>/' | head -1
curl -s http://localhost:3000/__ENV.js 2>/dev/null | grep -oE 'REACT_APP_POLICY_MANAGEMENT_APIKEY[^,}]*' | sed 's/probe-key-css/<key>/' | head -1
echo "--- spring boot admin sees the instance"
curl -s http://localhost:9000/instances 2>/dev/null | python3 -c 'import json,sys; d=json.load(sys.stdin); [print(" ", i["registration"]["name"], i["statusInfo"]["status"]) for i in d]' 2>/dev/null | head -8
docker compose down > /dev/null 2>&1
echo "down"
