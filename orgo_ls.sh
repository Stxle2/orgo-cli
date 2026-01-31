#!/usr/bin/env bash
set -euo pipefail

env_file="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/.env"
if [ -f "${env_file}" ]; then
  set -a
  # shellcheck disable=SC1090
  . "${env_file}"
  set +a
else
  echo "Missing .env at ${env_file}" >&2
  exit 1
fi

: "${ORGO_API_KEY:?missing ORGO_API_KEY in .env}"
: "${ORGO_COMPUTER_ID:?missing ORGO_COMPUTER_ID in .env}"

dir="${1-.}"

payload=$(python3 - "${dir}" <<'PY'
import json, shlex, sys
target = sys.argv[1]
command = f"ls -la {shlex.quote(target)}"
print(json.dumps({"command": command}))
PY
)

curl_output=$(curl -sS -X POST "https://www.orgo.ai/api/computers/${ORGO_COMPUTER_ID}/bash" \
  -H "Authorization: Bearer ${ORGO_API_KEY}" \
  -H "Content-Type: application/json" \
  -d "${payload}" \
  -w "|%{http_code}")
http_code="${curl_output##*|}"
body="${curl_output%|${http_code}}"
if [ "${http_code}" != "200" ]; then
  printf 'HTTP %s\n' "${http_code}"
  printf 'Error body:\n%s\n' "${body}"
  exit 1
fi

printf 'HTTP %s\n' "${http_code}"
printf 'Result summary:\n'
ORGO_BASH_RESPONSE="${body}" python3 <<'PY'
import json, os, sys
payload = os.environ.get("ORGO_BASH_RESPONSE", "")
try:
    data = json.loads(payload)
except json.JSONDecodeError as exc:
    sys.stderr.write(f"Invalid JSON response: {exc}\n")
    sys.exit(0)
command = data.get("command", "")
exit_code = data.get("exit_code", "")
output = data.get("output", "").rstrip()
print(f"  command: {command}")
print(f"  exit_code: {exit_code}")
if output:
    print("  command output:")
    print("    " + "\n    ".join(output.splitlines()))
PY

remote_exit_code="$(ORGO_BASH_RESPONSE="${body}" python3 <<'PY'
import json, os
payload = os.environ.get("ORGO_BASH_RESPONSE", "")
try:
    data = json.loads(payload)
except json.JSONDecodeError:
    print(0)
else:
    print(data.get("exit_code", 0))
PY
)"
exit "${remote_exit_code:-0}"
