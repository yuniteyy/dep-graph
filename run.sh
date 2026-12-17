#!/bin/sh
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT" || exit 1
export PYTHONPATH="$ROOT/src"
exec python3 -m depgraph.demo "$@"
