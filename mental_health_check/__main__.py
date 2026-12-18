"""Entry point for ``python3 -m mental_health_check``."""

from __future__ import annotations

import os
import platform
import sys

USAGE = "Usage: python3 -m mental_health_check [--check]\n"
DISPLAY_ERROR = (
    "Mental Health Check needs a graphical display. "
    "Start it from your desktop session."
)
TKINTER_ERROR = (
    "Mental Health Check: tkinter is not available. "
    "Install the Tk package for Python."
)
PYTHON_ERROR = (
    "Mental Health Check: Python 3.10 or newer is required "
    "(found {version})."
)


def _display_detail() -> str:
    detail = "DISPLAY is not set"
    if os.environ.get("WAYLAND_DISPLAY"):
        detail += "; WAYLAND_DISPLAY is set, but Tk needs X11 or XWayland"
    return detail


def check_environment() -> int:
    """Print Python, Tkinter and display readiness without starting the app."""

    if sys.version_info < (3, 10):
        print(
            f"Python: unsupported ({platform.python_version()}); "
            "Python 3.10 or newer is required"
        )
        print("Result: not ready")
        return 1
    print(f"Python: OK ({platform.python_version()})")
    try:
        import tkinter as tk
    except ImportError:
        print("Tkinter: not available (install the Tk package for Python)")
        print("Result: not ready")
        return 1
    print(f"Tkinter: OK (Tk {tk.TkVersion}, Tcl {tk.TclVersion})")

    display = os.environ.get("DISPLAY")
    if not display:
        print(f"Display: not available ({_display_detail()})")
        print("Result: not ready. Start from a graphical desktop session.")
        return 1

    window = None
    try:
        window = tk.Tk()
        window.withdraw()
        window.update_idletasks()
    except tk.TclError as exc:
        message = str(exc).strip()
        first_line = message.splitlines()[0] if message else "Tk could not open the display"
        print(f"Display: not available ({first_line})")
        print("Result: not ready. Start from a graphical desktop session.")
        return 1
    finally:
        if window is not None:
            try:
                window.destroy()
            except tk.TclError:
                pass

    print(f"Display: OK ({display})")
    print("Result: ready")
    return 0


def _print_display_error() -> None:
    print(DISPLAY_ERROR, file=sys.stderr)
    if not os.environ.get("DISPLAY"):
        print(_display_detail(), file=sys.stderr)
    elif os.environ.get("WAYLAND_DISPLAY"):
        print("Tk needs X11 or XWayland.", file=sys.stderr)


def launch() -> int:
    """Start the desktop app and return a clean process exit code."""

    if sys.version_info < (3, 10):
        print(PYTHON_ERROR.format(version=platform.python_version()), file=sys.stderr)
        return 1

    if not os.environ.get("DISPLAY"):
        _print_display_error()
        return 1

    try:
        import tkinter as tk
    except ImportError:
        print(TKINTER_ERROR, file=sys.stderr)
        return 1

    try:
        from .ui import create_app

        app = create_app()
    except tk.TclError:
        _print_display_error()
        return 1

    exit_code = 0
    try:
        app.root.mainloop()
    except KeyboardInterrupt:
        exit_code = 130
    except tk.TclError:
        _print_display_error()
        exit_code = 1
    finally:
        try:
            if not getattr(app, "closed", False):
                app.close()
        except tk.TclError:
            pass
    return exit_code


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args == ["--check"]:
        return check_environment()
    if args in (["--help"], ["-h"]):
        print(USAGE, end="")
        return 0
    if args:
        print(USAGE, end="", file=sys.stderr)
        return 2
    return launch()


if __name__ == "__main__":
    raise SystemExit(main())
