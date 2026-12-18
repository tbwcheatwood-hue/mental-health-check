"""Minimalist monochrome vector icon library drawn on Tk canvases.

Every icon is original geometry on a 24x24 grid with a 1.5px stroke weight.
Call :func:`draw_icon` with a canvas and top-left anchor; it returns the list
of canvas item ids so callers can recolor, move, or delete an icon as a group.
"""

from __future__ import annotations

import tkinter as tk
from typing import Any

ICON_NAMES: tuple[str, ...] = (
    "home",
    "overview",
    "screeners",
    "trends",
    "export",
    "safety",
    "settings",
    "workbench",
    "search",
    "check",
    "chevron_right",
    "chevron_left",
    "chevron_down",
    "chevron_up",
    "copy",
    "shield",
    "lock",
    "warning",
    "info",
    "close",
    "plus",
    "minus",
    "sparkle",
    "clipboard",
    "download",
    "moon",
    "sun",
    "accessibility",
    "collapse",
    "expand",
    "list",
    "focus",
    "heart",
    "activity",
    "file_text",
    "bookmark",
    "trash",
    "arrow_right",
    "arrow_left",
    "external",
    "command",
    "user",
    "clock",
    "bar_chart",
    "help",
    "eye",
)

# Alias names accepted by draw_icon.
_ALIASES = {
    "dashboard": "overview",
    "screener": "screeners",
    "chart": "bar_chart",
    "sparkles": "sparkle",
    "lockclosed": "lock",
    "alert": "warning",
    "checkmark": "check",
    "document": "file_text",
    "sidebar": "list",
}


class _Pen:
    """Small coordinate helper that maps 24-grid points into a canvas box."""

    def __init__(
        self,
        canvas: tk.Canvas,
        x: float,
        y: float,
        size: float,
        color: str,
        stroke: float,
        tags: Any,
    ) -> None:
        self.canvas = canvas
        self.origin_x = float(x)
        self.origin_y = float(y)
        self.scale = max(0.25, float(size) / 24.0)
        self.color = color
        self.stroke = max(1.0, float(stroke))
        self.tags = tags if tags is not None else ()
        self.ids: list[int] = []

    def _x(self, value: float) -> float:
        return self.origin_x + value * self.scale

    def _y(self, value: float) -> float:
        return self.origin_y + value * self.scale

    def line(self, *points: float, width: float | None = None) -> None:
        coords: list[float] = []
        for index, value in enumerate(points):
            coords.append(self._x(value) if index % 2 == 0 else self._y(value))
        self.ids.append(
            self.canvas.create_line(
                *coords,
                fill=self.color,
                width=width if width is not None else self.stroke,
                capstyle=tk.ROUND,
                joinstyle=tk.ROUND,
                tags=self.tags,
            )
        )

    def poly(self, *points: float, close: bool = True, fill: str = "") -> None:
        coords: list[float] = []
        for index, value in enumerate(points):
            coords.append(self._x(value) if index % 2 == 0 else self._y(value))
        if close:
            coords.extend((coords[0], coords[1]))
        self.ids.append(
            self.canvas.create_polygon(
                *coords,
                fill=fill or "",
                outline=self.color,
                width=self.stroke,
                joinstyle=tk.ROUND,
                tags=self.tags,
            )
        )

    def circle(self, cx: float, cy: float, r: float, *, fill: str = "") -> None:
        self.ids.append(
            self.canvas.create_oval(
                self._x(cx - r),
                self._y(cy - r),
                self._x(cx + r),
                self._y(cy + r),
                outline=self.color,
                fill=fill or "",
                width=self.stroke,
                tags=self.tags,
            )
        )

    def dot(self, cx: float, cy: float, r: float = 1.2) -> None:
        self.ids.append(
            self.canvas.create_oval(
                self._x(cx - r),
                self._y(cy - r),
                self._x(cx + r),
                self._y(cy + r),
                outline="",
                fill=self.color,
                tags=self.tags,
            )
        )

    def arc(self, x1: float, y1: float, x2: float, y2: float, *, start: float, extent: float) -> None:
        self.ids.append(
            self.canvas.create_arc(
                self._x(x1),
                self._y(y1),
                self._x(x2),
                self._y(y2),
                start=start,
                extent=extent,
                style=tk.ARC,
                outline=self.color,
                width=self.stroke,
                tags=self.tags,
            )
        )

    def rect(self, x1: float, y1: float, x2: float, y2: float, *, radius: float = 0.0) -> None:
        if radius <= 0:
            self.ids.append(
                self.canvas.create_rectangle(
                    self._x(x1),
                    self._y(y1),
                    self._x(x2),
                    self._y(y2),
                    outline=self.color,
                    width=self.stroke,
                    tags=self.tags,
                )
            )
            return
        # Rounded rectangle from four arcs and connecting lines.
        r = min(radius, (x2 - x1) / 2, (y2 - y1) / 2)
        self.line(x1 + r, y1, x2 - r, y1)
        self.line(x2, y1 + r, x2, y2 - r)
        self.line(x2 - r, y2, x1 + r, y2)
        self.line(x1, y2 - r, x1, y1 + r)
        self.arc(x1, y1, x1 + 2 * r, y1 + 2 * r, start=90, extent=90)
        self.arc(x2 - 2 * r, y1, x2, y1 + 2 * r, start=0, extent=90)
        self.arc(x2 - 2 * r, y2 - 2 * r, x2, y2, start=270, extent=90)
        self.arc(x1, y2 - 2 * r, x1 + 2 * r, y2, start=180, extent=90)


def _draw_home(p: _Pen) -> None:
    p.line(3, 11, 12, 3, 21, 11)
    p.line(5.5, 9.5, 5.5, 21, 18.5, 21, 18.5, 9.5)
    p.line(10, 21, 10, 14, 14, 14, 14, 21)


def _draw_overview(p: _Pen) -> None:
    p.rect(3, 3, 10.5, 10.5, radius=1.5)
    p.rect(13.5, 3, 21, 10.5, radius=1.5)
    p.rect(3, 13.5, 10.5, 21, radius=1.5)
    p.rect(13.5, 13.5, 21, 21, radius=1.5)


def _draw_screeners(p: _Pen) -> None:
    p.rect(5, 3, 19, 21, radius=2)
    p.line(9, 8, 15, 8)
    p.line(9, 12, 15, 12)
    p.line(9, 16, 13, 16)
    p.line(3.5, 7, 5, 7)
    p.line(3.5, 12, 5, 12)
    p.line(3.5, 17, 5, 17)


def _draw_trends(p: _Pen) -> None:
    p.line(3, 20, 21, 20)
    p.line(4, 16, 9, 11, 13, 14, 20, 5)
    p.line(16, 5, 20, 5, 20, 9)


def _draw_export(p: _Pen) -> None:
    p.line(12, 3, 12, 15)
    p.line(8, 7, 12, 3, 16, 7)
    p.line(4, 14, 4, 21, 20, 21, 20, 14)


def _draw_safety(p: _Pen) -> None:
    p.poly(12, 3, 20, 6, 20, 12, 12, 21, 4, 12, 4, 6, close=True)
    p.line(8.5, 12, 11, 14.5, 15.5, 9)


def _draw_settings(p: _Pen) -> None:
    p.circle(12, 12, 3.2)
    p.circle(12, 12, 7.5)
    for x1, y1, x2, y2 in (
        (12, 2.5, 12, 4.5),
        (12, 19.5, 12, 21.5),
        (2.5, 12, 4.5, 12),
        (19.5, 12, 21.5, 12),
        (5.3, 5.3, 6.8, 6.8),
        (17.2, 17.2, 18.7, 18.7),
        (5.3, 18.7, 6.8, 17.2),
        (17.2, 6.8, 18.7, 5.3),
    ):
        p.line(x1, y1, x2, y2)


def _draw_workbench(p: _Pen) -> None:
    p.line(4, 4, 4, 20, 20, 20)
    p.line(7, 16, 11, 12, 14, 15, 20, 7)
    p.line(8, 8, 12, 8)
    p.line(8, 12, 10, 12)


def _draw_search(p: _Pen) -> None:
    p.circle(10.5, 10.5, 6.5)
    p.line(15.5, 15.5, 21, 21)


def _draw_check(p: _Pen) -> None:
    p.line(4, 12.5, 9.5, 18, 20, 6)


def _draw_chevron_right(p: _Pen) -> None:
    p.line(9, 5, 16, 12, 9, 19)


def _draw_chevron_left(p: _Pen) -> None:
    p.line(15, 5, 8, 12, 15, 19)


def _draw_chevron_down(p: _Pen) -> None:
    p.line(5, 9, 12, 16, 19, 9)


def _draw_chevron_up(p: _Pen) -> None:
    p.line(5, 15, 12, 8, 19, 15)


def _draw_copy(p: _Pen) -> None:
    p.rect(8, 8, 20, 21, radius=2)
    p.line(5, 16, 4, 16, 4, 4, 15, 4, 15, 5)


def _draw_shield(p: _Pen) -> None:
    p.poly(12, 3, 19, 5.5, 19, 11.5, 12, 21, 5, 11.5, 5, 5.5, close=True)
    p.line(12, 7, 12, 15)


def _draw_lock(p: _Pen) -> None:
    p.rect(5, 10, 19, 21, radius=2)
    p.arc(8, 3, 16, 13, start=0, extent=180)
    p.line(8, 7, 8, 10)
    p.line(16, 7, 16, 10)
    p.circle(12, 15, 1.3)


def _draw_warning(p: _Pen) -> None:
    p.poly(12, 3, 22, 20, 2, 20, close=True)
    p.line(12, 9, 12, 14)
    p.dot(12, 17)


def _draw_info(p: _Pen) -> None:
    p.circle(12, 12, 9)
    p.line(12, 11, 12, 17)
    p.dot(12, 7.5)


def _draw_close(p: _Pen) -> None:
    p.line(5, 5, 19, 19)
    p.line(19, 5, 5, 19)


def _draw_plus(p: _Pen) -> None:
    p.line(5, 12, 19, 12)
    p.line(12, 5, 12, 19)


def _draw_minus(p: _Pen) -> None:
    p.line(5, 12, 19, 12)


def _draw_sparkle(p: _Pen) -> None:
    p.line(10, 3, 12, 9, 18, 11, 12, 13, 10, 19, 8, 13, 2, 11, 8, 9, 10, 3)
    p.line(18.5, 4, 19.2, 6.3, 21.5, 7, 19.2, 7.7, 18.5, 10, 17.8, 7.7, 15.5, 7, 17.8, 6.3, 18.5, 4)


def _draw_clipboard(p: _Pen) -> None:
    p.rect(5, 5, 19, 21, radius=2)
    p.rect(8.5, 3, 15.5, 7, radius=1)
    p.line(8, 11, 16, 11)
    p.line(8, 15, 16, 15)
    p.line(8, 18, 13, 18)


def _draw_download(p: _Pen) -> None:
    p.line(12, 3, 12, 15)
    p.line(8, 11, 12, 15, 16, 11)
    p.line(4, 17, 4, 21, 20, 21, 20, 17)


def _draw_moon(p: _Pen) -> None:
    p.arc(4, 3, 21, 20, start=55, extent=250)
    p.arc(8, 0, 23, 16, start=110, extent=160)


def _draw_sun(p: _Pen) -> None:
    p.circle(12, 12, 4)
    for x1, y1, x2, y2 in (
        (12, 2, 12, 4.5), (12, 19.5, 12, 22),
        (2, 12, 4.5, 12), (19.5, 12, 22, 12),
        (4.9, 4.9, 6.7, 6.7), (17.3, 17.3, 19.1, 19.1),
        (4.9, 19.1, 6.7, 17.3), (17.3, 6.7, 19.1, 4.9),
    ):
        p.line(x1, y1, x2, y2)


def _draw_accessibility(p: _Pen) -> None:
    p.circle(12, 4.5, 1.8)
    p.line(4, 9, 12, 9, 20, 9)
    p.line(12, 9, 12, 15)
    p.line(12, 15, 8, 21)
    p.line(12, 15, 16, 21)


def _draw_collapse(p: _Pen) -> None:
    p.line(4, 4, 4, 20)
    p.line(8, 12, 20, 12)
    p.line(16, 8, 20, 12, 16, 16)


def _draw_expand(p: _Pen) -> None:
    p.line(20, 4, 20, 20)
    p.line(4, 12, 16, 12)
    p.line(8, 8, 4, 12, 8, 16)


def _draw_list(p: _Pen) -> None:
    for y in (5, 12, 19):
        p.dot(4.5, y, 1.2)
        p.line(8, y, 21, y)


def _draw_focus(p: _Pen) -> None:
    p.line(4, 8, 4, 4, 8, 4)
    p.line(16, 4, 20, 4, 20, 8)
    p.line(20, 16, 20, 20, 16, 20)
    p.line(8, 20, 4, 20, 4, 16)
    p.circle(12, 12, 3)


def _draw_heart(p: _Pen) -> None:
    p.arc(3, 5, 12, 14, start=170, extent=240)
    p.arc(12, 5, 21, 14, start=130, extent=240)
    p.line(4.5, 13, 12, 21, 19.5, 13)


def _draw_activity(p: _Pen) -> None:
    p.line(2, 12, 7, 12, 9, 5, 13, 19, 15.5, 12, 22, 12)


def _draw_file_text(p: _Pen) -> None:
    p.line(6, 3, 14, 3, 20, 9, 20, 21, 6, 21, 6, 3)
    p.line(14, 3, 14, 9, 20, 9)
    p.line(9, 13, 17, 13)
    p.line(9, 17, 17, 17)


def _draw_bookmark(p: _Pen) -> None:
    p.line(6, 3, 18, 3, 18, 21, 12, 16, 6, 21, 6, 3)


def _draw_trash(p: _Pen) -> None:
    p.line(4, 6, 20, 6)
    p.line(9, 6, 9, 3, 15, 3, 15, 6)
    p.line(6, 6, 7, 21, 17, 21, 18, 6)
    p.line(10, 10, 10, 17)
    p.line(14, 10, 14, 17)


def _draw_arrow_right(p: _Pen) -> None:
    p.line(3, 12, 21, 12)
    p.line(15, 6, 21, 12, 15, 18)


def _draw_arrow_left(p: _Pen) -> None:
    p.line(21, 12, 3, 12)
    p.line(9, 6, 3, 12, 9, 18)


def _draw_external(p: _Pen) -> None:
    p.line(11, 4, 4, 4, 4, 20, 20, 20, 20, 13)
    p.line(13, 3, 21, 3, 21, 11)
    p.line(21, 3, 10, 14)


def _draw_command(p: _Pen) -> None:
    p.circle(7, 7, 3)
    p.circle(17, 7, 3)
    p.circle(7, 17, 3)
    p.circle(17, 17, 3)
    p.line(7, 9, 7, 15)
    p.line(17, 9, 17, 15)
    p.line(9, 7, 15, 7)
    p.line(9, 17, 15, 17)
    p.line(9, 9, 15, 15)
    p.line(15, 9, 9, 15)


def _draw_user(p: _Pen) -> None:
    p.circle(12, 8, 4)
    p.line(4, 21, 5, 15, 12, 13, 19, 15, 20, 21)


def _draw_clock(p: _Pen) -> None:
    p.circle(12, 12, 9)
    p.line(12, 7, 12, 12, 16, 14)


def _draw_bar_chart(p: _Pen) -> None:
    p.line(3, 21, 21, 21)
    p.rect(5, 12, 8.5, 21)
    p.rect(10, 7, 13.5, 21)
    p.rect(15, 14, 18.5, 21)


def _draw_help(p: _Pen) -> None:
    p.circle(12, 12, 9)
    p.arc(8.5, 6, 16.5, 14, start=180, extent=240)
    p.line(12, 13, 12, 15)
    p.dot(12, 17.5)


def _draw_eye(p: _Pen) -> None:
    p.line(2, 12, 7, 7, 12, 5, 17, 7, 22, 12)
    p.line(2, 12, 7, 17, 12, 19, 17, 17, 22, 12)
    p.circle(12, 12, 3)


_DRAWERS = {
    "home": _draw_home,
    "overview": _draw_overview,
    "screeners": _draw_screeners,
    "trends": _draw_trends,
    "export": _draw_export,
    "safety": _draw_safety,
    "settings": _draw_settings,
    "workbench": _draw_workbench,
    "search": _draw_search,
    "check": _draw_check,
    "chevron_right": _draw_chevron_right,
    "chevron_left": _draw_chevron_left,
    "chevron_down": _draw_chevron_down,
    "chevron_up": _draw_chevron_up,
    "copy": _draw_copy,
    "shield": _draw_shield,
    "lock": _draw_lock,
    "warning": _draw_warning,
    "info": _draw_info,
    "close": _draw_close,
    "plus": _draw_plus,
    "minus": _draw_minus,
    "sparkle": _draw_sparkle,
    "clipboard": _draw_clipboard,
    "download": _draw_download,
    "moon": _draw_moon,
    "sun": _draw_sun,
    "accessibility": _draw_accessibility,
    "collapse": _draw_collapse,
    "expand": _draw_expand,
    "list": _draw_list,
    "focus": _draw_focus,
    "heart": _draw_heart,
    "activity": _draw_activity,
    "file_text": _draw_file_text,
    "bookmark": _draw_bookmark,
    "trash": _draw_trash,
    "arrow_right": _draw_arrow_right,
    "arrow_left": _draw_arrow_left,
    "external": _draw_external,
    "command": _draw_command,
    "user": _draw_user,
    "clock": _draw_clock,
    "bar_chart": _draw_bar_chart,
    "help": _draw_help,
    "eye": _draw_eye,
}


def icon_primitives(name: str) -> tuple[str, ...]:
    """Return semantic primitive names for an icon (useful for tests/a11y)."""

    normalized = _ALIASES.get(name, name)
    if normalized not in _DRAWERS:
        normalized = "help"
    return (normalized, "stroke-1.5", "grid-24")


def draw_icon(
    canvas: tk.Canvas,
    name: str,
    x: float,
    y: float,
    size: float = 18,
    color: str = "#000000",
    stroke: float = 1.5,
    tags: Any = None,
) -> list[int]:
    """Draw an icon on a Tk canvas and return its item ids."""

    normalized = _ALIASES.get(str(name), str(name))
    drawer = _DRAWERS.get(normalized, _DRAWERS["help"])
    pen = _Pen(canvas, x, y, size, color, stroke, tags)
    try:
        drawer(pen)
    except tk.TclError:
        return pen.ids
    return pen.ids


def draw_empty_illustration(
    canvas: tk.Canvas,
    kind: str,
    x: float,
    y: float,
    size: float = 96,
    color: str = "#888888",
    *,
    accent: str | None = None,
    tags: Any = None,
) -> list[int]:
    """Draw a calm monochrome line illustration for empty/loading/error states."""

    accent = accent or color
    pen = _Pen(canvas, x, y, size, color, 1.5, tags)
    pen.ids.clear()
    kind = (kind or "empty").lower()
    try:
        if kind == "locked":
            _draw_lock(pen)
            pen.circle(12, 12, 10.5)
        elif kind == "search":
            _draw_search(pen)
            pen.line(3, 21, 8, 16)
            pen.circle(12, 11, 8.5)
        elif kind == "error":
            _draw_warning(pen)
            pen.line(3, 20, 12, 4, 21, 20, 3, 20)
        elif kind == "chart":
            _draw_bar_chart(pen)
            pen.line(2, 21, 22, 21)
        elif kind == "loading":
            pen.circle(12, 12, 8.5)
            pen.arc(3.5, 3.5, 20.5, 20.5, start=40, extent=260)
            pen.line(12, 4, 12, 8)
        else:
            # Empty tray with a soft rising line.
            pen.line(3, 18, 8, 18, 10, 21, 14, 21, 16, 18, 21, 18)
            pen.line(4, 14, 7, 14, 7, 8, 17, 8, 17, 14, 20, 14)
            pen.line(12, 4, 12, 11)
            pen.line(9, 7, 12, 4, 15, 7)
        pen.circle(20, 4, 1.6)
        return pen.ids
    except tk.TclError:
        return pen.ids
