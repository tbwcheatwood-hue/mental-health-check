#!/bin/sh
# Launch Mental Health Check from any working directory.
set -eu

SCRIPT_DIR=$(CDPATH= cd -P -- "$(dirname -- "$0")" && pwd)
PYTHON=${PYTHON:-python3}
export PYTHONDONTWRITEBYTECODE=1

usage() {
    printf 'Usage: %s [--check]\n' "$0" >&2
}

if ! command -v "$PYTHON" >/dev/null 2>&1; then
    printf 'Mental Health Check: python3 was not found. Install Python 3.10 or newer.\n' >&2
    exit 1
fi

if ! "$PYTHON" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; then
    version=$("$PYTHON" -c 'import platform; print(platform.python_version())' 2>/dev/null || printf 'unknown')
    printf 'Mental Health Check: Python 3.10 or newer is required (found %s).\n' "$version" >&2
    exit 1
fi

if ! "$PYTHON" -c 'import tkinter' >/dev/null 2>&1; then
    printf 'Mental Health Check: tkinter is not available. Install the Tk package for Python.\n' >&2
    exit 1
fi

case "${1:-}" in
    --check)
        if [ "$#" -ne 1 ]; then
            usage
            exit 2
        fi
        "$PYTHON" - <<'PY'
import os
import platform
import tkinter as tk

print(f"Python: OK ({platform.python_version()})")
print(f"Tkinter: OK (Tk {tk.TkVersion}, Tcl {tk.TclVersion})")

display = os.environ.get("DISPLAY")
if not display:
    print("Display: not available (DISPLAY is not set)")
    print("Result: not ready. Start from a graphical desktop session.")
    raise SystemExit(1)

try:
    window = tk.Tk()
    window.withdraw()
    window.update_idletasks()
    window.destroy()
except tk.TclError as exc:
    first_line = str(exc).splitlines()[0] if str(exc) else "Tk could not open the display"
    print(f"Display: not available ({first_line})")
    print("Result: not ready. Start from a graphical desktop session.")
    raise SystemExit(1)

print(f"Display: OK ({display})")
print("Result: ready")
PY
        ;;
    "")
        cd -- "$SCRIPT_DIR"
        exec "$PYTHON" -m mental_health_check
        ;;
    *)
        usage
        exit 2
        ;;
esac
