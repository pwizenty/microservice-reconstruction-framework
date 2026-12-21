#!/usr/bin/env bash
# Live probe of the round-2 patch: real endpoints through the gateway, direct ports refused.
set -u
W=/Users/phil/Entwicklung/MSA-Examples/lakeside-review/e2e-exposure
cd "$W" || exit 1
git log --oneline -1
docker compose up -d > /dev/null 2>&1 || { echo "compose up failed"; exit 1; }
code() { curl -s -o /dev/null -w '%{http_code}' --max-time 10 "$@"; }
for i in $(seq 1 36); do
    c=$(code http://localhost:8000/policy-management/policies?limit=1)
    [[ "$c" == 200 ]] && break
    sleep 5
done
echo "settled after $((i*5))s, policy-management=$c"
sleep 20
echo "--- through the gateway"
printf 'GET /policy-management/policies?limit=1        %s\n' "$(code 'http://localhost:8000/policy-management/policies?limit=1')"
printf 'GET /customer-management/customers?limit=1     %s\n' "$(code 'http://localhost:8000/customer-management/customers?limit=1')"
printf 'GET /customer-core/customers?limit=1 no key    %s\n' "$(code 'http://localhost:8000/customer-core/customers?limit=1')"
printf 'GET /customer-core/customers?limit=1 with key  %s\n' "$(code -H 'Authorization: Bearer b318ad736c6c844b' 'http://localhost:8000/customer-core/customers?limit=1')"
printf 'GET /customer-self-service/cities/8640         %s\n' "$(code 'http://localhost:8000/customer-self-service/cities/8640')"
printf 'GET /customer-self-service/customers no token  %s\n' "$(code 'http://localhost:8000/customer-self-service/customers')"
printf 'GET /spring-boot-admin/                        %s\n' "$(code 'http://localhost:8000/spring-boot-admin/')"
printf 'GET /spring-boot-admin/instances               %s\n' "$(code 'http://localhost:8000/spring-boot-admin/instances')"
echo "--- a body, and the links it builds"
curl -s 'http://localhost:8000/policy-management/policies?limit=1' | python3 -c 'import json,sys; d=json.load(sys.stdin); print("size", d.get("size"), "links", {k:v.get("href") for k,v in d.get("_links",{}).items()})'
echo "--- frontends"
for p in 3000 3010 3020; do printf 'GET localhost:%s/  %s\n' "$p" "$(code http://localhost:$p/)"; done
curl -s http://localhost:3000/ | grep -oE 'http://localhost:8000/[a-z-]+' | sort -u | head -5
echo "--- direct ports from the host"
for p in 8110 8100 8090 8080 50051 9000 61613 61616; do
    if curl -s -o /dev/null --max-time 3 "http://localhost:$p/" 2>/dev/null; then echo "$p ANSWERS"; else echo "$p refused"; fi
done
echo "--- compose ps"
docker compose ps --format '{{.Service}} {{.Status}} {{.Ports}}' | sed 's/0.0.0.0://g'
docker compose down > /dev/null 2>&1
echo "down"
