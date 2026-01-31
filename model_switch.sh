#!/usr/bin/env bash
set -euo pipefail

# ---- load .env (same pattern you already use) ----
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

# ---- model to switch to ----
MODEL="${1:-openai/gpt-5-mini}"

# ---- remote command ----
REMOTE_CMD="openclaw models set ${MODEL} && openclaw models current"

payload="$(python3 - <<PY
import json
print(json.dumps({"command": "${REMOTE_CMD}"}))
PY
)"

curl_output="$(curl -sS -X POST "https://www.orgo.ai/api/computers/${ORGO_COMPUTER_ID}/bash" \
  -H "Authorization: Bearer ${ORGO_API_KEY}" \
  -H "Content-Type: application/json" \
  -d "${payload}" \
  -w "|%{http_code}")"

http_code="${curl_output##*|}"
body="${curl_output%|${http_code}}"

if [ "${http_code}" != "200" ]; then
  echo "HTTP ${http_code}"
  echo "Error body:"
  echo "${body}"
  exit 1
fi

echo "HTTP ${http_code}"
echo "Remote result:"
python3 - <<'PY'
import json, sys
data = json.loads(sys.stdin.read())
print("  command   :", data.get("command"))
print("  exit_code :", data.get("exit_code"))
out = data.get("output", "").strip()
if out:
    print("  output:")
    print("    " + "\n    ".join(out.splitlines()))
PY <<<"${body}"

exit "$(python3 - <<'PY'
import json, sys
data = json.loads(sys.stdin.read())
print(data.get("exit_code", 0))
PY <<<"${body}")"
