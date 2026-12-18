"""Design tokens, typography scale and accessible palettes.

Every color in the interface comes from one of the three curated palettes in
this module: Obsidian Calm (default dark), Warm Paper (light), and a bold
High-Contrast theme.  The token names cover the layered canvas model:
``canvas`` -> ``rail`` -> ``surface`` / ``surface_hover`` -> ``modal``.
Legacy palette field names stay available so older views keep working while
new components use the richer tokens.
"""

from __future__ import annotations

from dataclasses import dataclass

# 8px spacing scale (with a 4px hairline step).
SPACING: dict[str, int] = {
    "xxs": 2,
    "xs": 4,
    "sm": 8,
    "md": 12,
    "lg": 16,
    "xl": 24,
    "xxl": 32,
    "xxxl": 48,
}

RADII: dict[str, int] = {
    "keycap": 4,
    "control": 8,
    "card": 12,
    "modal": 16,
    "pill": 999,
}

# System-native font stacks. Tk resolves these per platform; the app also
# probes for installed families before falling back to these names.
SANS_STACK = (
    "Inter",
    "SF Pro Text",
    "Segoe UI",
    "Noto Sans",
    "Ubuntu",
    "Cantarell",
    "DejaVu Sans",
    "Liberation Sans",
    "TkDefaultFont",
)
DISPLAY_STACK = (
    "Inter Display",
    "SF Pro Display",
    "Segoe UI",
    "Noto Sans",
    "Ubuntu",
    "DejaVu Sans",
    "TkDefaultFont",
)
MONO_STACK = (
    "JetBrains Mono",
    "SF Mono",
    "Cascadia Mono",
    "DejaVu Sans Mono",
    "Liberation Mono",
    "TkFixedFont",
)
SANS_FAMILY = SANS_STACK[0]
DISPLAY_FAMILY = DISPLAY_STACK[0]
MONO_FAMILY = MONO_STACK[0]

# Default font hierarchy (family, size, weight) with 400/500/600/700 weights.
# Tk maps "normal"/"bold"; the medium/semibold helpers below provide fallbacks.
DEFAULT_FONTS: dict[str, tuple] = {
    "brand": (SANS_FAMILY, 9, "bold"),
    "brand_title": (DISPLAY_FAMILY, 21, "bold"),
    "overline": (SANS_FAMILY, 9, "bold"),
    "display": (DISPLAY_FAMILY, 30, "bold"),
    "page_title": (DISPLAY_FAMILY, 26, "bold"),
    "card_title": (DISPLAY_FAMILY, 18, "bold"),
    "result": (DISPLAY_FAMILY, 21, "bold"),
    "question": (SANS_FAMILY, 13, "bold"),
    "prompt": (SANS_FAMILY, 14, "bold"),
    "h2": (SANS_FAMILY, 15, "bold"),
    "h3": (SANS_FAMILY, 12, "bold"),
    "body": (SANS_FAMILY, 12),
    "body_bold": (SANS_FAMILY, 12, "bold"),
    "small": (SANS_FAMILY, 10),
    "small_bold": (SANS_FAMILY, 10, "bold"),
    "button": (SANS_FAMILY, 11, "bold"),
    "option": (SANS_FAMILY, 12),
    "option_bold": (SANS_FAMILY, 12, "bold"),
    "urgent_title": (DISPLAY_FAMILY, 20, "bold"),
    "urgent_big": (SANS_FAMILY, 16, "bold"),
    "mono": (MONO_FAMILY, 10),
    "mono_bold": (MONO_FAMILY, 10, "bold"),
    "score": (MONO_FAMILY, 15, "bold"),
    "kbd": (MONO_FAMILY, 9, "bold"),
    "eyebrow": (SANS_FAMILY, 9, "bold"),
    "caption": (SANS_FAMILY, 9),
}
# Tk does not expose numeric font weights consistently; "bold" is used for
# both 600 and 700 while normal covers 400/500.
for _key in ("body_bold", "small_bold", "option_bold", "button"):
    _family, _size, *_rest = DEFAULT_FONTS[_key]
    DEFAULT_FONTS[_key] = (_family, _size, "bold")


def medium_font(family: str = SANS_FAMILY, size: int = 12) -> tuple:
    """System fallback for a medium (500) UI font."""

    return (family, size, "normal")


def semibold_font(family: str = SANS_FAMILY, size: int = 12) -> tuple:
    """System fallback for a semibold (600) UI font."""

    return (family, size, "bold")


def eyebrow_font(size: int = 9) -> tuple:
    """Tracked uppercase micro-label font."""

    return (SANS_FAMILY, size, "bold")


def tabular_font(size: int = 10, *, bold: bool = False) -> tuple:
    """Tabular monospace helper for scores, codes, timers and keycaps."""

    return (MONO_FAMILY, size, "bold" if bold else "normal")


@dataclass(frozen=True)
class Palette:
    name: str
    # Legacy token names (kept for existing views and tests).
    bg: str
    surface: str
    surface_alt: str
    ink: str
    muted: str
    accent: str
    accent_dark: str
    accent_hover: str
    accent_soft: str
    accent_soft_light: str
    accent_soft_selected: str
    border: str
    border_strong: str
    focus: str
    disabled_bg: str
    disabled_fg: str
    urgent_bg: str
    urgent_border: str
    urgent_title: str
    urgent_body: str
    result_bg: str
    result_border: str
    result_accent: str
    ok: str
    warn: str
    alert: str
    alert_bg: str
    alert_border: str
    chip_bg: str
    chart_axis: str
    chart_bar: str
    chart_bar_alert: str
    on_accent: str = "#FFFFFF"
    # Layered-canvas design tokens.
    canvas: str = ""
    rail: str = ""
    surface_hover: str = ""
    modal: str = ""
    specular_top: str = ""
    text_primary: str = ""
    text_secondary: str = ""
    text_muted: str = ""
    accent_tint: str = ""
    crisis: str = ""
    # Preferences carried with the token snapshot.
    reduced_motion: bool = False
    density: str = "default"

    def __post_init__(self) -> None:
        # Fill new tokens for any legacy Palette(...) construction.
        defaults = {
            "canvas": self.bg,
            "rail": self.surface_alt,
            "surface_hover": self.surface_alt,
            "modal": self.surface,
            "specular_top": self.border_strong,
            "text_primary": self.ink,
            "text_secondary": self.muted,
            "text_muted": self.muted,
            "accent_tint": self.accent_soft,
            "crisis": self.alert,
        }
        for field_name, fallback in defaults.items():
            if not getattr(self, field_name):
                object.__setattr__(self, field_name, fallback)

    @property
    def spacing(self) -> dict[str, int]:
        return SPACING

    @property
    def radii(self) -> dict[str, int]:
        return RADII

    @property
    def fonts(self) -> dict[str, tuple]:
        return DEFAULT_FONTS

    def token(self, key: str, default: str | None = None) -> str | None:
        """Return a color token by name for canvas/widget code."""

        value = getattr(self, key, None)
        if isinstance(value, str):
            return value
        if default is not None:
            return default
        raise KeyError(f"Unknown theme token: {key}")

    def as_dict(self) -> dict[str, object]:
        result: dict[str, object] = {}
        for field_name in self.__dataclass_fields__:
            result[field_name] = getattr(self, field_name)
        result["spacing"] = SPACING
        result["radii"] = RADII
        result["fonts"] = DEFAULT_FONTS
        return result


# ---------------------------------------------------------------------------
# Curated themes
# ---------------------------------------------------------------------------

PALETTES: dict[str, Palette] = {
    "light": Palette(
        name="light",
        # Warm Paper
        bg="#F6F5F1",
        canvas="#F6F5F1",
        rail="#EFECE6",
        surface="#FFFFFF",
        surface_alt="#F0EEE8",
        surface_hover="#F3F1EC",
        modal="#FFFFFF",
        specular_top="#FAF9F6",
        ink="#191C22",
        text_primary="#191C22",
        muted="#525A68",
        text_secondary="#525A68",
        text_muted="#626A79",
        accent="#3F5BBF",
        accent_dark="#29408F",
        accent_hover="#344FAE",
        accent_soft="#E6ECFA",
        accent_soft_light="#F0F3FC",
        accent_soft_selected="#D6E0F8",
        accent_tint="#E6ECFA",
        border="#E2DFD7",
        border_strong="#C7C2B6",
        focus="#1D4E9E",
        disabled_bg="#E7E4DC",
        disabled_fg="#5C6472",
        urgent_bg="#FFF6E7",
        urgent_border="#E5C595",
        urgent_title="#7A421A",
        urgent_body="#4A3524",
        result_bg="#EEF4EF",
        result_border="#C4D8CC",
        result_accent="#2C6E63",
        ok="#276A5E",
        warn="#8A5A12",
        alert="#A33A1F",
        alert_bg="#FDEDE8",
        alert_border="#DDA28F",
        crisis="#B3301B",
        chip_bg="#EAE8E1",
        chart_axis="#525A68",
        chart_bar="#3F5BBF",
        chart_bar_alert="#B45B20",
        on_accent="#FFFFFF",
    ),
    "dark": Palette(
        name="dark",
        # Obsidian Calm
        bg="#0E1116",
        canvas="#0E1116",
        rail="#131720",
        surface="#181D27",
        surface_alt="#1C222E",
        surface_hover="#1F2633",
        modal="#232B3A",
        # 5% white over canvas, flattened for Tk (no alpha channel).
        specular_top="#222938",
        ink="#EDF1F7",
        text_primary="#EDF1F7",
        muted="#9AA5B8",
        text_secondary="#9AA5B8",
        text_muted="#7C889D",
        accent="#6D8CFF",
        accent_dark="#8DA5FF",
        accent_hover="#829BFF",
        accent_soft="#1E2A45",
        accent_soft_light="#1B2438",
        accent_soft_selected="#26375C",
        accent_tint="#1C2944",
        border="#262E3D",
        border_strong="#354055",
        focus="#A8BFFF",
        disabled_bg="#222936",
        disabled_fg="#8E9AAF",
        urgent_bg="#2A2118",
        urgent_border="#6B5436",
        urgent_title="#F0C48A",
        urgent_body="#E8D8C3",
        result_bg="#1B2A26",
        result_border="#3C5D56",
        result_accent="#7ED6C5",
        ok="#7ED6C5",
        warn="#E9C07A",
        alert="#FF9B84",
        alert_bg="#3A1F1A",
        alert_border="#8E4B3D",
        crisis="#FF7A66",
        chip_bg="#202838",
        chart_axis="#9AA5B8",
        chart_bar="#6D8CFF",
        chart_bar_alert="#F0A878",
        on_accent="#0C1020",
    ),
    "high_contrast": Palette(
        name="high_contrast",
        # High-Contrast Accessible
        bg="#000000",
        canvas="#000000",
        rail="#070707",
        surface="#0A0A0A",
        surface_alt="#141414",
        surface_hover="#1C1C1C",
        modal="#121212",
        specular_top="#333333",
        ink="#FFFFFF",
        text_primary="#FFFFFF",
        muted="#F2F2F2",
        text_secondary="#F2F2F2",
        text_muted="#E6E6E6",
        accent="#FFE45C",
        accent_dark="#FFE45C",
        accent_hover="#FFF3A0",
        accent_soft="#1F1F00",
        accent_soft_light="#141400",
        accent_soft_selected="#333300",
        accent_tint="#333300",
        border="#FFFFFF",
        border_strong="#FFFFFF",
        focus="#7FDBFF",
        disabled_bg="#222222",
        disabled_fg="#D0D0D0",
        urgent_bg="#1A1300",
        urgent_border="#FFE45C",
        urgent_title="#FFE45C",
        urgent_body="#FFFFFF",
        result_bg="#0E1A0E",
        result_border="#FFFFFF",
        result_accent="#FFE45C",
        ok="#B8FFB0",
        warn="#FFE45C",
        alert="#FF9E8A",
        alert_bg="#2A0800",
        alert_border="#FF9E8A",
        crisis="#FF8A75",
        chip_bg="#1C1C1C",
        chart_axis="#FFFFFF",
        chart_bar="#FFE45C",
        chart_bar_alert="#FF9E8A",
        on_accent="#000000",
    ),
}

THEME_NAMES: tuple[str, ...] = ("light", "dark", "high_contrast")
THEME_LABELS: dict[str, str] = {
    "light": "Warm Paper",
    "dark": "Obsidian Calm",
    "high_contrast": "High-Contrast",
}
DEFAULT_THEME = "dark"

FONT_SCALES: dict[str, float] = {"small": 0.9, "normal": 1.0, "large": 1.2}
FONT_LABELS: dict[str, str] = {"small": "Small", "normal": "Default", "large": "Large"}
DENSITY_SCALES: dict[str, float] = {"compact": 0.88, "default": 1.0, "large": 1.15}
DENSITY_LABELS: dict[str, str] = {"compact": "Compact", "default": "Default", "large": "Large"}
DENSITY_NAMES: tuple[str, ...] = ("compact", "default", "large")

# Shared spacing alias used by callers that think in control heights.
CONTROL_HEIGHTS: dict[str, int] = {
    "compact": 32,
    "default": 40,
    "large": 48,
}
NAV_ITEM_HEIGHT = 40
READING_MEASURE = (680, 780)
LAYOUT_MIN_SIZE = (960, 680)
LAYOUT_REFERENCE_SIZE = (1280, 720)
LAYOUT_LARGE_SIZE = (3840, 2160)
MOTION_FAST_MS = 120
MOTION_BASE_MS = 160


def get_palette(name: str = DEFAULT_THEME) -> Palette:
    """Return a curated palette by key (default: Obsidian Calm)."""

    return PALETTES.get(name, PALETTES[DEFAULT_THEME])


def theme_tokens(name: str = DEFAULT_THEME) -> dict[str, object]:
    """Return the complete token dictionary for a theme."""

    return get_palette(name).as_dict()


def scaled_fonts(fonts: dict[str, tuple], scale: float) -> dict[str, tuple]:
    """Scale pixel sizes in a Tk font dictionary, keeping a readable floor."""

    if scale == 1.0:
        return dict(fonts)
    result: dict[str, tuple] = {}
    for key, spec in fonts.items():
        if len(spec) >= 2 and isinstance(spec[1], int):
            result[key] = (spec[0], max(8, int(round(spec[1] * scale))), *spec[2:])
        else:
            result[key] = spec
    return result


def scaled_spacing(density: str = "default") -> dict[str, int]:
    """Return the spacing scale adjusted for a density preference."""

    scale = DENSITY_SCALES.get(density, 1.0)
    return {key: max(1, int(round(value * scale))) for key, value in SPACING.items()}
