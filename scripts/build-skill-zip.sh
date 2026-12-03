#!/usr/bin/env bash
# Package skills/wrapped as a standalone skill ZIP for claude.ai
# (Settings → Capabilities → Skills → Upload). Output: dist/wrapped-skill.zip
#
# Only files tracked by git go into the ZIP. Local outputs (stats.json, copy.json,
# wrapped.html) or exports left in skills/wrapped hold private history, so the build
# refuses to run while any untracked or ignored file sits there.
set -euo pipefail
cd "$(dirname "$0")/.."

stray="$(git status --porcelain --ignored --untracked-files=all -- skills/wrapped \
  | grep -E '^(\?\?|!!) ' | grep -vE '(__pycache__/|\.pyc$|\.DS_Store$)' || true)"
if [ -n "$stray" ]; then
  echo "refusing to package: untracked or ignored files in skills/wrapped:" >&2
  echo "$stray" >&2
  echo "move or delete them (they may contain your history) and run again." >&2
  exit 1
fi

out="dist/wrapped-skill.zip"
mkdir -p dist
rm -f "$out"

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp/wrapped"
git ls-files -z -- skills/wrapped | while IFS= read -r -d '' f; do
  rel="${f#skills/wrapped/}"
  mkdir -p "$tmp/wrapped/$(dirname "$rel")"
  cp "$f" "$tmp/wrapped/$rel"
done

(cd "$tmp" && zip -qr - wrapped) > "$out"
echo "built $out"
unzip -l "$out"
