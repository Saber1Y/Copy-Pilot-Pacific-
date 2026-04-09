#!/usr/bin/env bash

set -euo pipefail

API_BASE_URL="${API_BASE_URL:-http://127.0.0.1:8000}"
USER_ADDRESS="${1:-0xcopy-demo-user}"

pretty_print() {
  python3 -m json.tool
}

post_json() {
  local path="$1"
  local payload="$2"
  curl -sS -X POST "${API_BASE_URL}${path}" \
    -H "Content-Type: application/json" \
    -d "${payload}"
}

get_json() {
  local path="$1"
  curl -sS "${API_BASE_URL}${path}"
}

echo "== Health =="
get_json "/health" | pretty_print

echo
echo "== Bootstrap demo workspace =="
post_json "/api/v1/demo/bootstrap" "{\"user_address\":\"${USER_ADDRESS}\",\"create_user\":true,\"create_trade\":true}" | pretty_print

echo
echo "== Open positions =="
get_json "/api/v1/positions/${USER_ADDRESS}" | pretty_print

echo
echo "== Recent activity =="
get_json "/api/v1/events/${USER_ADDRESS}" | pretty_print

echo
echo "== Trigger take profit move =="
post_json "/api/v1/demo/price" "{\"user_address\":\"${USER_ADDRESS}\",\"symbol\":\"BTC-PERP\",\"current_price\":55000}" | pretty_print

