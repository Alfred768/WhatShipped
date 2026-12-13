#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
unset GIT_DIR GIT_WORK_TREE
if [ ! -x .venv/bin/python ] || [ ! -f web/dist/signed-in/index.html ] || [ web/package-lock.json -nt web/dist/signed-in/index.html ] || [ uv.lock -nt web/dist/signed-in/index.html ] || [ -n "$(find web/src -type f -newer web/dist/signed-in/index.html -print -quit)" ]; then
  bash scripts/setup
fi
exec .venv/bin/python -m whatshipped.server
