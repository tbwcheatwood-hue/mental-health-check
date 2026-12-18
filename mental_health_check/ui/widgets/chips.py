"""Criterion status chips and plain-language labels."""

from __future__ import annotations

from typing import Any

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

    if status == "met":
        return palette.accent_soft, palette.accent_dark
    if status == "excluded":
        return palette.alert_bg, palette.alert
    if status in ("partial", "not_met"):
        return palette.surface_alt, palette.ink
    return palette.chip_bg, palette.muted
