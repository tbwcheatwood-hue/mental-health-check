#!/usr/bin/env bash
# Launch Mental Health Check from any working directory.
set -euo pipefail

SCRIPT_DIR=$(CDPATH= cd -P -- "$(dirname -- "$0")" && pwd)
PYTHON=${PYTHON:-python3}
export PYTHONDONTWRITEBYTECODE=1

usage() {
    printf 'Usage: %s [--check]\n' "$0" >&2
}

if [ "$#" -gt 1 ]; then
    usage
    exit 2
fi

case "${1:-}" in
    -h|--help)
        printf 'Usage: %s [--check]\n' "$0"
        exit 0
        ;;
    --check|"")
        ;;
    *)
        usage
        exit 2
        ;;
esac

if ! PYTHON_BIN=$(command -v -- "$PYTHON" 2>/dev/null); then
    printf 'Mental Health Check: python3 was not found. Install Python 3.10 or newer.\n' >&2
    exit 1
fi
case "$PYTHON_BIN" in
    /*)
        ;;
    *)
        PYTHON_BIN="$(pwd -P)/$PYTHON_BIN"
        ;;
esac

if ! "$PYTHON_BIN" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; then
    version=$("$PYTHON_BIN" -c 'import platform; print(platform.python_version())' 2>/dev/null || printf 'unknown')
    printf 'Mental Health Check: Python 3.10 or newer is required (found %s).\n' "$version" >&2
    exit 1
fi

if ! "$PYTHON_BIN" -c 'import tkinter' >/dev/null 2>&1; then
    printf 'Mental Health Check: tkinter is not available. Install the Tk package for Python.\n' >&2
    exit 1
fi

cd -- "$SCRIPT_DIR"
exec "$PYTHON_BIN" -m mental_health_check "$@"
