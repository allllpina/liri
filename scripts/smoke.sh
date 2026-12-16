#!/usr/bin/env bash
# Gateway smoke test. Expects the stack to be running (default: localhost:1313).
set -u
base=${1:-http://localhost:1313}
failed=0

# check <name> <expected codes, e.g. "401|403"> <url> [extra curl args]
check() {
  local name=$1 expected=$2 url=$3
  shift 3
  local code
  code=$(curl -s -o /dev/null -w "%{http_code}" "$@" "$url")
  if [[ $code =~ ^($expected)$ ]]; then
    echo "ok   $name ($code)"
  else
    echo "FAIL $name: expected $expected, got $code"
    failed=1
  fi
}

check "frontend"              200       "$base/"
check "auth docs"             200       "$base/auth/docs"
check "projects docs"         200       "$base/api/v1/docs"
check "projects needs a token" "401|403" "$base/api/v1/projects"
check "refresh needs a cookie" 401       "$base/auth/refresh" -X POST
check "auth health"     200 "$base/auth/health"
check "auth ready"      200 "$base/auth/ready"
check "projects health" 200 "$base/api/v1/health"
check "projects ready"  200 "$base/api/v1/ready"

exit $failed
