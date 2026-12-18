#!/bin/bash
cd "$(dirname "$0")" || exit 1
url=http://127.0.0.1:8765
atlas_ready() {
  curl -fs --max-time 2 "$url/data" | grep -q constrained_correct
}
if atlas_ready; then
  open "$url/"
  exit
fi
(
  for i in {1..40}; do
    if atlas_ready; then open "$url/"; exit; fi
    sleep 0.5
  done
  echo "Atlas did not start. Check the server output."
) &
exec .venv/bin/python studio.py
