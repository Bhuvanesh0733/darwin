#!/usr/bin/env bash
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

RUN_ID="${1:-}"
PID=""

if [ -n "$RUN_ID" ] && [ -f "runs/$RUN_ID/orchestrator.pid" ]; then
  PID="$(cat "runs/$RUN_ID/orchestrator.pid")"
else
  # Find most recent orchestrator.pid
  PID_FILE="$(find runs -maxdepth 2 -name "orchestrator.pid" | sort | tail -n 1)"
  if [ -n "$PID_FILE" ] && [ -f "$PID_FILE" ]; then
    PID="$(cat "$PID_FILE")"
  fi
fi

if [ -z "$PID" ]; then
  echo "No active orchestrator PID found."
  exit 1
fi

if ! [[ "$PID" =~ ^[0-9]+$ ]]; then
  echo "Invalid PID: $PID"
  exit 1
fi

if [[ "$OSTYPE" == "msys" || "$OSTYPE" == "cygwin" || "$OSTYPE" == "win32" ]]; then
  taskkill //F //T //PID "$PID" || true
else
  kill -9 "$PID" || true
fi

echo "Killed orchestrator PID $PID"
