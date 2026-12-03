#!/usr/bin/env bash
# Package skills/wrapped as a standalone skill ZIP for claude.ai
# (Settings → Capabilities → Skills → Upload). Output: dist/wrapped-skill.zip
set -euo pipefail
cd "$(dirname "$0")/.."

out="dist/wrapped-skill.zip"
mkdir -p dist
rm -f "$out"

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
cp -R skills/wrapped "$tmp/wrapped"
find "$tmp" -name '__pycache__' -prune -exec rm -rf {} + -o -name '.DS_Store' -exec rm -f {} +

(cd "$tmp" && zip -qr - wrapped) > "$out"
echo "built $out"
unzip -l "$out"
