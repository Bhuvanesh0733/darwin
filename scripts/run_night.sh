#!/usr/bin/env bash
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

if [ -d "src" ]; then
  export PYTHONPATH="src${PYTHONPATH:+:$PYTHONPATH}"
fi

if [ -z "${OMEGA_STORE_KEY:-}" ]; then
  export OMEGA_STORE_KEY="$(node -e "import('crypto').then(c => console.log(c.randomBytes(32).toString('base64')))")"
fi

exec node orchestrator/night_runner.mjs "$@"
