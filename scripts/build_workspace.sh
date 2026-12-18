#!/bin/sh
# Build the public replay separately so it cannot replace the live local app.
set -eu
cd "$(dirname "$0")/.."
export NEXT_TELEMETRY_DISABLED=1
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp -R web/app web/public web/*.json web/*.mjs "$tmp/"
(cd "$tmp"; npm ci --no-audit --no-fund; NEXT_PUBLIC_REPLAY=1 npm run build)
mkdir -p site
cp -R "$tmp/out/workspace" "$tmp/out/_next" "$tmp/out/"*.woff2 "$tmp/out/ridge.png" site/
python3 scripts/build_demo.py
