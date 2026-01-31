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

REMOTE_LAST_OUTPUT=""
REMOTE_LAST_EXIT_CODE=0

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

  local exit_code output
  if [ -z "${body}" ]; then
    exit_code=0
    output=""
  else
    exit_code=$(python3 - <<'PY'
import json, sys
try:
    data = json.load(sys.stdin)
except json.JSONDecodeError:
    print(0)
else:
    print(data.get("exit_code", 0))
PY
<<<"${body}")

    output=$(python3 - <<'PY'
import json, sys
try:
    data = json.load(sys.stdin)
except json.JSONDecodeError:
    print("")
else:
    print(data.get("output", "").rstrip())
PY
<<<"${body}")
  fi

  echo "→ ${label}"
  printf '  command: %s\n' "${command}"
  printf '  exit_code: %s\n' "${exit_code:-0}"
  if [ -n "${output}" ]; then
    echo "  output:"
    while IFS= read -r line; do
      printf '    %s\n' "${line}"
    done <<< "${output}"
  fi

  REMOTE_LAST_EXIT_CODE="${exit_code:-0}"
  REMOTE_LAST_OUTPUT="${output}"
  return "${REMOTE_LAST_EXIT_CODE}"
}

echo "== Clawd debug helper (remote VM search) =="

search_command='find /home/user -maxdepth 4 -type d \( -iname "*clawdbot*" -o -iname "*moltbot*" \) 2>/dev/null'
declare -a found_dirs
if remote_run "Search /home/user for Clawdbot/Moltbot dirs" "${search_command}"; then
  while IFS= read -r line; do
    if [ -n "${line}" ]; then
      found_dirs+=("${line}")
    fi
  done <<< "${REMOTE_LAST_OUTPUT}"
fi

if [ "${#found_dirs[@]}" -eq 0 ]; then
  echo "→ no Clawdbot/moltbot directories discovered on the VM."
else
  echo "→ Potential Clawdbot installs found:"
  declare -a unique_dirs=()
  for path in "${found_dirs[@]}"; do
    skip=false
    for other in "${unique_dirs[@]}"; do
      if [ "${other}" = "${path}" ]; then
        skip=true
        break
      fi
    done
    if [ "${skip}" = false ]; then
      unique_dirs+=("${path}")
    fi
  done
  for path in "${unique_dirs[@]}"; do
    printf '  • %s\n' "${path}"
  done
fi

moltbot_path=""
clawdbot_path=""
for candidate in moltbot clawdbot; do
  if remote_run "Check ${candidate} on PATH" "which ${candidate}"; then
    if [ "${candidate}" = "moltbot" ]; then
      moltbot_path="${REMOTE_LAST_OUTPUT}"
    else
      clawdbot_path="${REMOTE_LAST_OUTPUT}"
    fi
  else
    echo "  → ${candidate} not available on PATH (exit ${REMOTE_LAST_EXIT_CODE})"
  fi
done

selected=""
if [ -n "${moltbot_path}" ]; then
  selected="moltbot"
elif [ -n "${clawdbot_path}" ]; then
  selected="clawdbot"
fi

if [ -z "${selected}" ]; then
  echo "✗ no Clawdbot/Moltbot executable detected on the VM."
  exit 2
fi

if remote_run "Run ${selected} status" "${selected} status"; then
  echo "✔ ${selected} status completed (remote exit ${REMOTE_LAST_EXIT_CODE})."
else
  echo "⚠️  ${selected} status failed (remote exit ${REMOTE_LAST_EXIT_CODE})."
  exit 3
fi
