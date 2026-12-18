"""Elevated cards, pills, badges and headings built with themed Tk widgets."""

from __future__ import annotations

import tkinter as tk
from typing import Any

from .controls import token


def make_card(
    parent: tk.Misc,
    palette: Any,
    *,
    bg: str | None = None,
    padx: int = 16,
    pady: int = 14,
) -> tuple[tk.Frame, tk.Frame]:
    """Return (outer card, inner padded body)."""

    card_bg = bg or token(palette, "surface", "#181D27")
    border = token(palette, "border", "#262E3D")
    outer = tk.Frame(
        parent,
        bg=card_bg,
        highlightthickness=1,
        highlightbackground=border,
        highlightcolor=border,
        bd=0,
    )
    # A 1px top specular hairline gives the card a subtle tactile edge.
    sheen = tk.Frame(outer, bg=token(palette, "specular_top", border), height=1, bd=0)
    sheen.pack(fill="x")
    inner = tk.Frame(outer, bg=card_bg, padx=padx, pady=pady, bd=0)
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
    fonts = ("TkDefaultFont", 9, "bold")
    return tk.Label(
        parent,
        text=text,
        font=fonts,
        fg=fg or token(palette, "accent_dark", "#6D8CFF"),
        bg=bg or token(palette, "chip_bg", "#1F2633"),
        padx=9,
        pady=3,
        anchor="w",
        justify="left",
        bd=0,
        highlightthickness=1,
        highlightbackground=token(palette, "border", "#262E3D"),
    )


def make_badge(
    parent: tk.Misc,
    text: str,
    palette: Any,
    *,
    alert: bool = False,
) -> tk.Label:
    fg = token(palette, "alert", "#ED7A6B") if alert else token(palette, "accent_dark", "#6D8CFF")
    bg = token(palette, "alert_bg", "#3A1F1A") if alert else token(palette, "accent_soft", "#1F2633")
    return make_pill(parent, text, palette, bg=bg, fg=fg)


def section_heading(
    parent: tk.Misc,
    text: str,
    app: Any,
    *,
    pady: Any = (4, 6),
) -> tk.Label:
    palette = app.palette
    label = tk.Label(
        parent,
        text=text,
        font=app.fonts["h2"],
        fg=token(palette, "text_primary", token(palette, "ink", "#EDF1F7")),
        bg=token(palette, "canvas", token(palette, "bg", "#0E1116")),
        anchor="w",
        justify="left",
        bd=0,
    )
    label.pack(fill="x", pady=pady)
    return label
