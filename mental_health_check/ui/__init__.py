"""Public Tk interface facade for Mental Health Check."""

from .app import (
    APP_NAME,
    BRAND_OVERLINE,
    URGENT_HELP_TEXT,
    App,
    create_app,
    source_display_lines,
)
from .theme import PALETTES, THEME_NAMES, get_palette

__all__ = [
    "APP_NAME",
    "BRAND_OVERLINE",
    "App",
    "PALETTES",
    "THEME_NAMES",
    "URGENT_HELP_TEXT",
    "create_app",
    "get_palette",
    "source_display_lines",
]
