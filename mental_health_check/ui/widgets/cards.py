"""Small card and badge helpers built with classic Tk widgets."""

from __future__ import annotations

import tkinter as tk
from typing import Any


def make_card(
    parent: tk.Misc,
    palette: Any,
    *,
    bg: str | None = None,
    padx: int = 16,
    pady: int = 14,
) -> tuple[tk.Frame, tk.Frame]:
    """Return (outer card, inner padded body)."""

    card_bg = bg or palette.surface
    outer = tk.Frame(
        parent,
        bg=card_bg,
        highlightthickness=1,
        highlightbackground=palette.border,
        highlightcolor=palette.border,
    )
    inner = tk.Frame(outer, bg=card_bg, padx=padx, pady=pady)
    inner.pack(fill="both", expand=True)
    return outer, inner


def make_pill(
    parent: tk.Misc,
    text: str,
    palette: Any,
    *,
    bg: str | None = None,
    fg: str | None = None,
) -> tk.Label:
    return tk.Label(
        parent,
        text=text,
        font=("TkDefaultFont", 9, "bold"),
        fg=fg or palette.accent_dark,
        bg=bg or palette.chip_bg,
        padx=8,
        pady=3,
        anchor="w",
        justify="left",
    )


def make_badge(
    parent: tk.Misc,
    text: str,
    palette: Any,
    *,
    alert: bool = False,
) -> tk.Label:
    fg = palette.alert if alert else palette.accent_dark
    bg = palette.alert_bg if alert else palette.chip_bg
    return make_pill(parent, text, palette, bg=bg, fg=fg)


def section_heading(
    parent: tk.Misc,
    text: str,
    app: Any,
    *,
    pady: Any = (4, 6),
) -> tk.Label:
    label = tk.Label(
        parent,
        text=text,
        font=app.fonts["h2"],
        fg=app.palette.ink,
        bg=app.palette.bg,
        anchor="w",
        justify="left",
    )
    label.pack(fill="x", pady=pady)
    return label
