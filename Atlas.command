#!/bin/bash
set -e
cd "$(dirname "$0")"
url="http://127.0.0.1:${ATLAS_PORT:-8770}"
if [[ ! -f web/out/workspace/index.html ]]; then
  (cd web && npm ci && NEXT_TELEMETRY_DISABLED=1 npm run build)
fi
atlas_ready() {
  curl -fs --max-time 2 "$url/api/state" | grep -q '"threads"'
}
if atlas_ready; then
  open "$url/"
  exit
fi
(
  for i in {1..60}; do
    if atlas_ready; then open "$url/"; exit; fi
    sleep 0.5
  done
  echo "Atlas did not start. Check the server output."
) &
exec .venv/bin/python workspace.py
