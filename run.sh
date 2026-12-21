#!/bin/sh
# macOS/Linux launcher. Run from the project directory.
ROOT="$(cd "$(dirname "$0")" && pwd)" || exit 1
cd "$ROOT" || exit 1
export PYTHONPATH="$ROOT/src"
export PYTHONUTF8=1
if ! command -v python3 >/dev/null 2>&1 ||
   ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))'; then
    echo 'Python 3.9+ required. Run python3 --version.' >&2
    exit 1
fi
if [ "${1:-}" = install ]; then
    echo 'Python OK. No additional Python libraries required.'
    exit 0
fi
exec python3 -m depgraph.demo "$@"
