"""Criterion status chips and plain-language labels."""

from __future__ import annotations

from typing import Any

from .controls import token

CRITERION_STATUS_LABELS = {
    "met": "Met",
    "partial": "Partial",
    "unchecked": "Unchecked",
    "excluded": "Excluded",
    "not_met": "Not met",
}


def status_label(status: str) -> str:
    return CRITERION_STATUS_LABELS.get(status, status.replace("_", " ").title())


def criterion_chip_colors(status: str, palette: Any) -> tuple[str, str]:
    """Return (background, foreground) for a criterion status chip."""

    surface = token(palette, "surface", "#181D27")
    surface_alt = token(palette, "surface_alt", "#1F2633")
    accent = token(palette, "accent", "#6D8CFF")
    ink = token(palette, "text_primary", "#EDF1F7")
    muted = token(palette, "text_secondary", "#9AA5B8")
    if status == "met":
        return token(palette, "accent_soft", "#232B3A"), token(palette, "accent_dark", accent)
    if status == "excluded":
        return token(palette, "alert_bg", "#3A1F1A"), token(palette, "alert", "#ED7A6B")
    if status in ("partial", "not_met"):
        return surface_alt, ink
    return token(palette, "chip_bg", surface), muted
