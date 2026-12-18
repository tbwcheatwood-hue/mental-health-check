"""Public Tk interface facade for Mental Health Check.

The GUI is implemented as the :mod:`mental_health_check.ui` package.  This
module keeps the historical import surface stable for launchers, tests, and
callers that do ``from mental_health_check.ui import create_app``.
"""

from __future__ import annotations

from . import theme as _theme
from .app import (
    APP_NAME,
    BRAND_OVERLINE,
    URGENT_HELP_TEXT,
    App,
    create_app,
    source_display_lines,
)
from .theme import PALETTES, THEME_NAMES, get_palette

THEME_LABELS = getattr(
    _theme,
    "THEME_LABELS",
    {
        "light": "Warm Paper",
        "dark": "Obsidian Calm",
        "high_contrast": "High-Contrast",
    },
)
FONT_SCALES = getattr(
    _theme, "FONT_SCALES", {"small": 0.9, "normal": 1.0, "large": 1.15}
)
FONT_LABELS = getattr(
    _theme,
    "FONT_LABELS",
    {"small": "Small", "normal": "Default", "large": "Large"},
)
DENSITY_SCALES = getattr(
    _theme, "DENSITY_SCALES", {"compact": 0.88, "default": 1.0, "large": 1.15}
)
DENSITY_LABELS = getattr(
    _theme,
    "DENSITY_LABELS",
    {"compact": "Compact", "default": "Default", "large": "Large"},
)
SPACING = getattr(
    _theme,
    "SPACING",
    {"xs": 4, "sm": 8, "md": 12, "lg": 18, "xl": 24, "xxl": 32},
)
RADII = getattr(
    _theme,
    "RADII",
    {"keycap": 4, "control": 8, "card": 12, "modal": 16, "pill": 999},
)

_EXPORT_NAMES = {
    "draw_icon": ("icons", "draw_icon"),
    "ICON_NAMES": ("icons", "ICON_NAMES"),
    "TactileButton": ("widgets.controls", "TactileButton"),
    "OptionTile": ("widgets.controls", "OptionTile"),
    "make_button": ("widgets.controls", "make_button"),
    "make_option_tile": ("widgets.controls", "make_option_tile"),
    "show_toast": ("widgets.controls", "show_toast"),
    "make_toast": ("widgets.controls", "make_toast"),
    "make_segmented_control": ("widgets.controls", "make_segmented_control"),
    "make_kbd_badge": ("widgets.controls", "make_kbd_badge"),
    "make_progress_rail": ("widgets.controls", "make_progress_rail"),
    "draw_severity_gauge": ("widgets.charts", "draw_severity_gauge"),
    "draw_bar_chart": ("widgets.charts", "draw_bar_chart"),
    "draw_radar_chart": ("widgets.charts", "draw_radar_chart"),
    "draw_sparkline": ("widgets.charts", "draw_sparkline"),
    "draw_line_chart": ("widgets.charts", "draw_line_chart"),
}


def __getattr__(name: str):
    """Lazily expose optional icon and widget helpers without import cycles."""

    target = _EXPORT_NAMES.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module_name, attribute = target
    try:
        if module_name == "icons":
            module = __import__("mental_health_check.ui.icons", fromlist=[attribute])
        else:
            module = __import__(
                f"mental_health_check.ui.{module_name}", fromlist=[attribute]
            )
    except ImportError as exc:
        raise AttributeError(name) from exc
    value = getattr(module, attribute)
    globals()[name] = value
    return value


__all__ = [
    "APP_NAME",
    "BRAND_OVERLINE",
    "App",
    "DENSITY_LABELS",
    "DENSITY_SCALES",
    "FONT_LABELS",
    "FONT_SCALES",
    "PALETTES",
    "RADII",
    "SPACING",
    "THEME_LABELS",
    "THEME_NAMES",
    "URGENT_HELP_TEXT",
    "create_app",
    "get_palette",
    "source_display_lines",
]
