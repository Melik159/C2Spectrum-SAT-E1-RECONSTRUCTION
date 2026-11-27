#!/usr/bin/env bash
set -euo pipefail
TASK_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$TASK_ROOT"
export PYTHONPATH="$TASK_ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
export NUMBA_CACHE_DIR="$TASK_ROOT/.private/r6/numba"
export PLAYWRIGHT_BROWSERS_PATH="$TASK_ROOT/.private/r6/browsers"
export PATH="$TASK_ROOT/.private/r6/espeak/bin:$PATH"
export ESPEAK_DATA_PATH="$TASK_ROOT/.private/r6/espeak/share"
TASK_COMMAND="${1:-start}"
if [[ $# -gt 0 ]]; then shift; fi
if [[ "$TASK_COMMAND" == setup ]]; then
  exec python3 tools/release/setup.py "$@"
fi
if [[ ! -x .venv-gui/bin/python ]]; then
  echo 'FR: Installation requise : ./start_gui.sh setup. Voir INSTALL_LINUX.md.' >&2
  echo 'EN: Setup required: ./start_gui.sh setup. See INSTALL_LINUX.md.' >&2
  exit 2
fi
if [[ "$TASK_COMMAND" == background || "$TASK_COMMAND" == stop ]]; then
  exec .venv-gui/bin/python tools/release/server.py "$TASK_COMMAND" "$@"
fi
exec .venv-gui/bin/python -m sate1_gui.cli "$TASK_COMMAND" "$@"
