#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
unset GIT_DIR GIT_WORK_TREE
if [ ! -x .venv/bin/python ] || [ ! -f web/dist/index.html ] || [ web/package-lock.json -nt web/dist/index.html ] || [ uv.lock -nt web/dist/index.html ] || [ -n "$(find web/src -type f -newer web/dist/index.html -print -quit)" ]; then
  bash scripts/setup
fi
if [ -z "${WHATSHIPPED_GITHUB_TOKEN:-}" ]; then gh auth status >/dev/null || { echo "Sign in with gh auth login first."; exit 1; }; fi
echo "WhatShipped · http://127.0.0.1:8787/reports"
exec .venv/bin/python -m whatshipped.server
