"""Entry point for ``python3 -m mental_health_check``."""

from __future__ import annotations

import tkinter as tk

from .ui import create_app


def main() -> None:
    try:
        app = create_app()
    except tk.TclError:
        raise SystemExit(
            "Mental Health Check needs a graphical display. "
            "Start it from your desktop session."
        ) from None
    app.root.mainloop()


if __name__ == "__main__":
    main()
