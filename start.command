#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
unset GIT_DIR GIT_WORK_TREE
bin="$PWD/.runtime/progress/.venv/bin"
if [ ! -f .runtime/progress/web/dist/index.html ] || [ ! -x "$bin/progress" ]; then
  bash scripts/setup
fi
export WS_HOME="$PWD/.runtime/state"
export PROGRESS_CONFIG="$WS_HOME/config.toml"
mkdir -p "$WS_HOME"
if [ ! -f "$PROGRESS_CONFIG" ]; then
  "$bin/python" -c 'import os,json; print("state_home = "+json.dumps(os.environ["WS_HOME"]))' > "$PROGRESS_CONFIG"
fi
echo "Open http://127.0.0.1:8787/connect to set up your local manager login and DeepSeek."
echo "Reports are available at http://127.0.0.1:8787/reports."
exec "$bin/python" -m whatshipped.server
