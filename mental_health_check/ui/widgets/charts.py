"""Canvas-based charts. Colors are paired with text labels, never color alone."""

from __future__ import annotations

import tkinter as tk
from typing import Any, Mapping, Sequence


def draw_severity_gauge(
    canvas: tk.Canvas,
    *,
    score: int,
    max_score: int,
    threshold: int,
    palette: Any,
) -> None:
    """Draw a responsive 0..max score gauge with an explicit threshold marker."""

    last_width = [0]

    def redraw(width: int | None = None) -> None:
        try:
            if width is None:
                actual = int(canvas.winfo_width())
                configured = int(float(canvas.cget("width") or 420))
                width = actual if actual > 1 else configured
        except (tk.TclError, ValueError):
            width = 420
        width = max(220, min(900, int(width or 420)))
        last_width[0] = width
        try:
            canvas.delete("all")
            left, right = 24, max(60, width - 24)
            bar_y = 34
            bar_h = 20
            canvas.create_rectangle(
                left, bar_y, right, bar_y + bar_h, fill=palette.surface_alt, outline=palette.border
            )
            span = max(1, max_score)
            fill_x = left + int((right - left) * max(0, min(score, span)) / span)
            canvas.create_rectangle(
                left, bar_y, fill_x, bar_y + bar_h, fill=palette.chart_bar, outline=""
            )
            marker_x = left + int((right - left) * max(0, min(threshold, span)) / span)
            canvas.create_line(
                marker_x, bar_y - 10, marker_x, bar_y + bar_h + 10,
                fill=palette.ink, width=2,
            )
            canvas.create_text(
                marker_x, bar_y - 16, text=f"Threshold {threshold}", anchor="center",
                fill=palette.ink, font=("TkDefaultFont", 9, "bold"),
            )
            canvas.create_text(
                left, bar_y + bar_h + 14, text="0", anchor="w", fill=palette.muted,
                font=("TkDefaultFont", 9),
            )
            canvas.create_text(
                right, bar_y + bar_h + 14, text=f"{max_score}", anchor="e", fill=palette.muted,
                font=("TkDefaultFont", 9),
            )
            canvas.create_text(
                left, 10, text=f"Score {score} out of {max_score}", anchor="w",
                fill=palette.ink, font=("TkDefaultFont", 10, "bold"),
            )
        except tk.TclError:
            pass

    def on_configure(event: tk.Event) -> None:
        try:
            width = int(event.width)
        except (TypeError, ValueError):
            return
        if abs(width - last_width[0]) > 1:
            redraw(width)

    try:
        canvas.bind("<Configure>", on_configure, add="+")
    except tk.TclError:
        pass
    redraw()


def draw_bar_chart(
    canvas: tk.Canvas,
    rows: Sequence[Mapping[str, Any]],
    palette: Any,
    *,
    max_value: float | None = None,
    width: int = 520,
    row_height: int = 30,
) -> None:
    """Draw responsive horizontal bars. Each row has label, value and alert flag."""

    height = max(row_height * max(1, len(rows)) + 16, 60)
    try:
        canvas.configure(height=height, bg=palette.surface, highlightthickness=0)
    except tk.TclError:
        return
    last_width = [0]

    def redraw(actual_width: int | None = None) -> None:
        try:
            current = int(canvas.winfo_width())
        except tk.TclError:
            current = 1
        draw_width = int(actual_width or (current if current > 1 else width))
        draw_width = max(220, min(900, draw_width))
        last_width[0] = draw_width
        try:
            canvas.delete("all")
            if not rows:
                canvas.create_text(
                    16, 20, text="No chart data yet.", anchor="w", fill=palette.muted,
                    font=("TkDefaultFont", 10),
                )
                return
            top = max_value if max_value is not None else max(
                float(row.get("max_value") or row.get("max_score") or row.get("value") or 1)
                for row in rows
            )
            top = max(1.0, float(top))
            label_width = 150 if draw_width < 460 else 170
            right = max(label_width + 50, draw_width - 58)
            for index, row in enumerate(rows):
                y = 14 + index * row_height
                label = str(row.get("label") or "")
                value = float(row.get("value") or 0)
                alert = bool(row.get("alert") or row.get("elevated"))
                canvas.create_text(
                    8, y + 9, text=label[:24], anchor="w", fill=palette.ink,
                    font=("TkDefaultFont", 9),
                )
                bar_left = label_width
                bar_right = max(bar_left + 4, bar_left + int((right - bar_left) * min(value, top) / top))
                canvas.create_rectangle(
                    bar_left, y, right, y + 18, fill=palette.surface_alt, outline=""
                )
                canvas.create_rectangle(
                    bar_left, y, bar_right, y + 18,
                    fill=palette.chart_bar_alert if alert else palette.chart_bar, outline="",
                )
                value_text = str(row.get("value_label") or (int(value) if value == int(value) else value))
                canvas.create_text(
                    min(draw_width - 4, right + 6), y + 9, text=value_text, anchor="w", fill=palette.ink,
                    font=("TkDefaultFont", 9),
                )
        except tk.TclError:
            pass

    def on_configure(event: tk.Event) -> None:
        try:
            event_width = int(event.width)
        except (TypeError, ValueError):
            return
        if abs(event_width - last_width[0]) > 1:
            redraw(event_width)

    try:
        canvas.bind("<Configure>", on_configure, add="+")
    except tk.TclError:
        pass
    redraw(width)


def draw_radar_chart(
    canvas: tk.Canvas,
    rows: Sequence[Mapping[str, Any]],
    palette: Any,
    *,
    size: int = 300,
) -> None:
    """Draw a simple polygon radar chart for domain scores (also shown as bars)."""

    import math

    canvas.configure(width=size, height=size, bg=palette.surface, highlightthickness=0)
    canvas.delete("all")
    if len(rows) < 3:
        draw_bar_chart(canvas, rows, palette, width=size)
        return
    cx = cy = size / 2
    radius = size * 0.33
    count = len(rows)
    max_value = max(
        1.0,
        max(float(row.get("max_value") or row.get("max_score") or 1) for row in rows),
    )

    def point(index: int, scale: float) -> tuple[float, float]:
        angle = -math.pi / 2 + 2 * math.pi * index / count
        return (cx + math.cos(angle) * radius * scale, cy + math.sin(angle) * radius * scale)

    for ring in (0.25, 0.5, 0.75, 1.0):
        coords: list[float] = []
        for index in range(count):
            x, y = point(index, ring)
            coords.extend([x, y])
        canvas.create_polygon(coords, outline=palette.border, fill="", tags="ring")
    polygon: list[float] = []
    for index, row in enumerate(rows):
        value = max(0.0, min(max_value, float(row.get("value") or 0))) / max_value
        x, y = point(index, value)
        polygon.extend([x, y])
    canvas.create_polygon(polygon, outline=palette.chart_bar_alert, fill=palette.accent_soft)
    for index, row in enumerate(rows):
        x, y = point(index, 1.18)
        canvas.create_text(
            x, y, text=str(row.get("short_label") or row.get("label") or "")[:12],
            anchor="center", fill=palette.ink, font=("TkDefaultFont", 8),
        )
