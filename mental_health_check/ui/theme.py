"""Design tokens, typography scale and accessible palettes."""

from __future__ import annotations

from dataclasses import dataclass

SPACING = {
    "xs": 4,
    "sm": 8,
    "md": 12,
    "lg": 18,
    "xl": 24,
    "xxl": 32,
}


@dataclass(frozen=True)
class Palette:
    name: str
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


PALETTES: dict[str, Palette] = {
    "light": Palette(
        name="light",
        bg="#F4F1EA",
        surface="#FFFDF9",
        surface_alt="#EEF4F0",
        ink="#1D2B2A",
        muted="#52635F",
        accent="#1F5B54",
        accent_dark="#164540",
        accent_hover="#287168",
        accent_soft="#DDE9E2",
        accent_soft_light="#EEF4F0",
        accent_soft_selected="#D4E6DC",
        border="#D7D2C7",
        border_strong="#B8B2A5",
        focus="#1565A8",
        disabled_bg="#E4E0D7",
        disabled_fg="#555C57",
        urgent_bg="#FFF5E5",
        urgent_border="#E5C595",
        urgent_title="#7A421A",
        urgent_body="#4A3524",
        result_bg="#EDF4EF",
        result_border="#C4D8CC",
        result_accent="#2C6E63",
        ok="#2C6E63",
        warn="#8A5A12",
        alert="#A33A1F",
        alert_bg="#FDEDE8",
        alert_border="#DDA28F",
        chip_bg="#E7EFEA",
        chart_axis="#52635F",
        chart_bar="#2C6E63",
        chart_bar_alert="#A3622F",
    ),
    "dark": Palette(
        name="dark",
        bg="#101817",
        surface="#182423",
        surface_alt="#1F2F2C",
        ink="#EDF3F0",
        muted="#A9BBB5",
        accent="#6FC7B8",
        accent_dark="#9ADFD3",
        accent_hover="#57B7A8",
        accent_soft="#223B37",
        accent_soft_light="#1D302D",
        accent_soft_selected="#2B4C46",
        border="#33443F",
        border_strong="#4A615B",
        focus="#8FC7FF",
        disabled_bg="#2A3532",
        disabled_fg="#A8B9B3",
        urgent_bg="#2A2118",
        urgent_border="#6B5436",
        urgent_title="#F0C48A",
        urgent_body="#E8D8C3",
        result_bg="#1B322E",
        result_border="#3C5D56",
        result_accent="#6FC7B8",
        ok="#7ED6C5",
        warn="#E9C07A",
        alert="#FF9B84",
        alert_bg="#3A1F1A",
        alert_border="#8E4B3D",
        chip_bg="#23332F",
        chart_axis="#A9BBB5",
        chart_bar="#6FC7B8",
        chart_bar_alert="#E9A26F",
        on_accent="#0C1716",
    ),
    "high_contrast": Palette(
        name="high_contrast",
        bg="#000000",
        surface="#0A0A0A",
        surface_alt="#111111",
        ink="#FFFFFF",
        muted="#F2F2F2",
        accent="#FFE45C",
        accent_dark="#FFE45C",
        accent_hover="#FFF3A0",
        accent_soft="#1F1F00",
        accent_soft_light="#141400",
        accent_soft_selected="#333300",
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
        chip_bg="#1C1C1C",
        chart_axis="#FFFFFF",
        chart_bar="#FFE45C",
        chart_bar_alert="#FF9E8A",
        on_accent="#000000",
    ),
}

THEME_NAMES = ("light", "dark", "high_contrast")
THEME_LABELS = {
    "light": "Light",
    "dark": "Dark",
    "high_contrast": "High contrast",
}
FONT_SCALES = {"small": 0.9, "normal": 1.0, "large": 1.15}
FONT_LABELS = {"small": "Small", "normal": "Normal", "large": "Large"}


def get_palette(name: str = "light") -> Palette:
    return PALETTES.get(name, PALETTES["light"])


def scaled_fonts(fonts: dict[str, tuple], scale: float) -> dict[str, tuple]:
    if scale == 1.0:
        return fonts
    result: dict[str, tuple] = {}
    for key, spec in fonts.items():
        if len(spec) >= 2 and isinstance(spec[1], int):
            result[key] = (spec[0], max(8, int(round(spec[1] * scale))), *spec[2:])
        else:
            result[key] = spec
    return result
