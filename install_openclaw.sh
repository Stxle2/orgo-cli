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

remote_run() {
  local label="$1"
  local command="$2"
  local payload
  payload=$(python3 - "${command}" <<'PY'
import json, sys
cmd = sys.argv[1]
print(json.dumps({"command": cmd}))
PY
)

  local response
  response=$(curl -sS -X POST "https://www.orgo.ai/api/computers/${ORGO_COMPUTER_ID}/bash" \
    -H "Authorization: Bearer ${ORGO_API_KEY}" \
    -H "Content-Type: application/json" \
    -d "${payload}" \
    -w "|%{http_code}")
  local http_code="${response##*|}"
  local body="${response%|${http_code}}"

  if [ "${http_code}" != "200" ]; then
    echo "→ ${label}"
    printf '  HTTP %s (Orgo API error)\n' "${http_code}"
    printf '  %s\n' "${body}"
    return 20
  fi

  local exit_code
  exit_code=$(python3 - <<'PY'
import json, sys
data = json.loads(sys.stdin.read())
print(data.get("exit_code", 0))
PY
<<<"${body}")

  local output
  output=$(python3 - <<'PY'
import json, sys
data = json.loads(sys.stdin.read())
print(data.get("output", "").rstrip())
PY
<<<"${body}")

  echo "→ ${label}"
  printf '  command: %s\n' "${command}"
  printf '  exit_code: %s\n' "${exit_code}"
  if [ -n "${output}" ]; then
    echo "  output:"
    while IFS= read -r line; do
      printf '    %s\n' "${line}"
    done <<< "${output}"
  fi

  return "${exit_code:-0}"
}

echo "== install_openclaw helper =="
echo "Running installation on the Orgo VM. This may take a few minutes."

if ! remote_run "OpenClaw install" "curl -fsSL https://openclaw.ai/install.sh | bash"; then
  echo "✗ remote install failed."
  exit 5
fi

echo "✔ OpenClaw install triggered remotely; check VM terminal if you need interactive prompts."
