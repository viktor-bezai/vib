#!/usr/bin/env bash
#
# Serves the design checks to the local site, so a browser tool can load them with one fetch
# instead of pasting a long script: http://localhost:3200/__design/audit.js and axe.min.js.
# The folder is git-ignored, so CI images never hold it; only a local prod-like build could pick
# it up. Run it again after editing audit.js. Used by the /design-ux-ui skill (reference/verify.md).
#
# Usage: ./scripts/dev/design-tools.sh
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
TARGET="$PROJECT_ROOT/frontend/public/__design"
AUDIT="$PROJECT_ROOT/.claude/skills/design-ux-ui/reference/audit.js"
# axe-core comes with eslint-plugin-jsx-a11y. The dev container keeps its own node_modules, so this
# reads the one on this machine.
AXE="$PROJECT_ROOT/frontend/node_modules/axe-core/axe.min.js"

if [[ ! -f "$AXE" ]]; then
  echo "axe-core is missing: run 'cd frontend && npm ci' first." >&2
  exit 1
fi

mkdir -p "$TARGET"
cp "$AUDIT" "$AXE" "$TARGET/"
echo "Served at http://localhost:3200/__design/: $(cd "$TARGET" && ls | tr '\n' ' ')"
