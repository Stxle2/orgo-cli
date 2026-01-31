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

upload() {
  local file="$1"
  curl -sS -X POST "https://www.orgo.ai/api/computers/${ORGO_COMPUTER_ID}/files/upload" \
    -H "Authorization: Bearer ${ORGO_API_KEY}" \
    -F "file=@${file}"
}

# Export file from VM (path relative to /home/user).
# Example: export_file "Desktop/results.txt" "results.txt"
export_file() {
  local vm_path="$1"
  local out="$2"
  local tmp_json
  tmp_json="$(mktemp)"
  curl -sS -X POST "https://www.orgo.ai/api/files/export" \
    -H "Authorization: Bearer ${ORGO_API_KEY}" \
    -H "Content-Type: application/json" \
    -d "{\"desktopId\":\"${ORGO_COMPUTER_ID}\",\"path\":\"${vm_path}\"}" \
    > "${tmp_json}"
  local url
  url="$(python3 - <<'PY'
import json,sys
print(json.load(open(sys.argv[1]))["url"])
PY
"${tmp_json}")"
  curl -L -o "${out}" "${url}"
  rm -f "${tmp_json}"
}

case "${1-}" in
  upload)
    upload "${2-}"
    ;;
  export)
    export_file "${2-}" "${3-}"
    ;;
  *)
    echo "Usage:"
    echo "  $0 upload <local_file>"
    echo "  $0 export <vm_path> <local_out>"
    exit 1
    ;;
esac
