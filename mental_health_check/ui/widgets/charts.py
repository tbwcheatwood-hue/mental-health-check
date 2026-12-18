"""Canvas-based visualizations with custom rounded geometry and hover detail.

Colors are paired with text labels, never color alone.
"""

from __future__ import annotations

import math
import tkinter as tk
from typing import Any, Callable, Mapping, Sequence

from .controls import rounded_polygon, token


def _canvas_bg(canvas: tk.Canvas, palette: Any) -> str:
    try:
        return str(canvas.cget("bg"))
    except (tk.TclError, AttributeError):
        return token(palette, "surface", "#181D27")


def draw_severity_gauge(
    canvas: tk.Canvas,
    *,
    score: int,
    max_score: int,
    threshold: int,
    palette: Any,
) -> None:
    """Draw a responsive segmented severity meter with a cutoff marker."""

    last_width = [0]

    def redraw(width: int | None = None) -> None:
        try:
            if width is None:
                actual = int(canvas.winfo_width())
                configured = int(float(canvas.cget("width") or 420))
                width = actual if actual > 1 else configured
            height = int(canvas.winfo_height())
            if height <= 1:
                height = int(float(canvas.cget("height") or 96))
        except (tk.TclError, ValueError):
            width, height = 420, 96
        width = max(220, min(900, int(width or 420)))
        height = max(68, int(height or 96))
        last_width[0] = width
        try:
            canvas.delete("all")
            bg = _canvas_bg(canvas, palette)
            ink = token(palette, "text_primary", palette.ink)
            muted = token(palette, "text_secondary", palette.muted)
            track = token(palette, "surface_alt", palette.surface_alt)
            border = token(palette, "border", palette.border)
            accent = token(palette, "chart_bar", palette.accent)
            alert_bar = token(palette, "chart_bar_alert", palette.alert)
            left, right = 24, max(60, width - 24)
            span = max(1, int(max_score))
            clamped = max(0, min(int(score), span))
            threshold_pos = max(0, min(int(threshold), span))
            bar_y = max(34, min(height - 34, int(height * 0.48)))
            bar_h = 18
            # Segmented track.
            segments = max(8, min(40, span))
            gap = 2
            seg_w = max(2.0, (right - left - gap * (segments - 1)) / segments)
            for index in range(segments):
                x1 = left + index * (seg_w + gap)
                x2 = x1 + seg_w
                segment_start = span * index / segments
                active = segment_start < clamped
                rounded_polygon(
                    canvas,
                    x1, bar_y, x2, bar_y + bar_h, min(4, seg_w / 2),
                    fill=(alert_bar if clamped >= threshold_pos and threshold_pos > 0 and clamped > 0 else accent)
                    if active else track,
                    outline="",
                )
            rounded_polygon(canvas, left - 1, bar_y - 1, right + 1, bar_y + bar_h + 1, 8, fill="", outline=border, width=1)
            # Score marker bubble.
            score_x = left + (right - left) * clamped / span
            bubble_w = 68
            bx1 = max(4, min(width - bubble_w - 4, score_x - bubble_w / 2))
            rounded_polygon(canvas, bx1, 4, bx1 + bubble_w, 26, 8, fill=accent, outline="")
            canvas.create_text(
                bx1 + bubble_w / 2, 15, text=f"{clamped}/{span}", fill=token(palette, "on_accent", "#FFFFFF"),
                font=("TkFixedFont", 10, "bold"),
            )
            canvas.create_line(score_x, 26, score_x, bar_y - 2, fill=accent, width=1)
            # Cutoff marker hairline and label.
            marker_x = left + (right - left) * threshold_pos / span
            canvas.create_line(
                marker_x, bar_y - 8, marker_x, bar_y + bar_h + 8,
                fill=ink, width=1, dash=(3, 3),
            )
            label_text = f"Threshold {threshold}"
            label_anchor = "n"
            label_x = marker_x
            label_y = bar_y + bar_h + 10
            if marker_x > width * 0.72:
                label_anchor = "ne"
                label_x = min(width - 8, marker_x + 4)
            elif marker_x < width * 0.28:
                label_anchor = "nw"
                label_x = max(8, marker_x - 4)
            canvas.create_text(
                label_x, label_y, text=label_text, anchor=label_anchor, fill=ink,
                font=("TkDefaultFont", 9, "bold"),
            )
            canvas.create_text(left, bar_y + bar_h + 10, text="0", anchor="w", fill=muted, font=("TkFixedFont", 9))
            if label_anchor == "n":
                canvas.create_text(right, bar_y + bar_h + 10, text=str(span), anchor="e", fill=muted, font=("TkFixedFont", 9))
            else:
                canvas.create_text(right, bar_y - 12, text=str(span), anchor="e", fill=muted, font=("TkFixedFont", 9))
        except (tk.TclError, ValueError):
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
    on_click: Callable[[Mapping[str, Any]], Any] | None = None,
) -> None:
    """Draw responsive rounded horizontal bars, threshold hairlines and tooltips."""

    height = max(row_height * max(1, len(rows)) + 18, 60)
    try:
        canvas.configure(height=height, bg=token(palette, "surface", palette.surface), highlightthickness=0)
    except tk.TclError:
        return
    last_width = [0]
    hit_rows: list[tuple[float, float, Mapping[str, Any]]] = []
    tooltip_tag = "chart_tooltip"

    def redraw(actual_width: int | None = None) -> None:
        hit_rows.clear()
        try:
            current = int(canvas.winfo_width())
        except tk.TclError:
            current = 1
        draw_width = int(actual_width or (current if current > 1 else width))
        draw_width = max(220, min(900, draw_width))
        last_width[0] = draw_width
        try:
            canvas.delete("all")
            bg = token(palette, "surface", palette.surface)
            ink = token(palette, "text_primary", palette.ink)
            muted = token(palette, "text_secondary", palette.muted)
            track = token(palette, "surface_hover", palette.surface_alt)
            border = token(palette, "border", palette.border)
            bar_color = token(palette, "chart_bar", palette.accent)
            alert_color = token(palette, "chart_bar_alert", palette.alert)
            if not rows:
                canvas.create_text(
                    16, 24, text="No chart data yet.", anchor="w", fill=muted,
                    font=("TkDefaultFont", 10),
                )
                return
            top = max_value if max_value is not None else max(
                float(row.get("max_value") or row.get("max_score") or row.get("value") or 1)
                for row in rows
            )
            top = max(1.0, float(top))
            label_width = 150 if draw_width < 460 else 172
            right = max(label_width + 50, draw_width - 62)
            for index, row in enumerate(rows):
                y = 14 + index * row_height
                label = str(row.get("label") or "")
                value = float(row.get("value") or 0)
                alert = bool(row.get("alert") or row.get("elevated"))
                canvas.create_text(
                    8, y + 9, text=label[:24], anchor="w", fill=ink,
                    font=("TkDefaultFont", 9),
                )
                bar_left = label_width
                bar_w = max(4, right - bar_left)
                bar_right = max(bar_left + 4, bar_left + int(bar_w * min(value, top) / top))
                rounded_polygon(canvas, bar_left, y, right, y + 18, 9, fill=track, outline="")
                fill = alert_color if alert else bar_color
                rounded_polygon(canvas, bar_left, y, bar_right, y + 18, 9, fill=fill, outline="")
                # Subtle top highlight on the filled pill.
                if bar_right - bar_left > 12:
                    rounded_polygon(
                        canvas, bar_left + 4, y + 3, max(bar_left + 8, bar_right - 4), y + 5, 1,
                        fill=token(palette, "specular_top", "#FFFFFF"), outline="", stipple="gray50",
                    )
                threshold = row.get("threshold") or row.get("cutoff")
                if threshold is not None:
                    try:
                        threshold_x = bar_left + bar_w * max(0.0, min(float(threshold), top)) / top
                        canvas.create_line(threshold_x, y - 2, threshold_x, y + 20, fill=ink, width=1, dash=(3, 3))
                    except (TypeError, ValueError):
                        pass
                value_text = str(row.get("value_label") or (int(value) if value == int(value) else value))
                canvas.create_text(
                    min(draw_width - 4, right + 6), y + 9, text=value_text, anchor="w", fill=ink,
                    font=("TkFixedFont", 9, "bold"),
                )
                hit_rows.append((y - 4, y + 22, row))
                if row.get("callback") is not None or on_click is not None:
                    try:
                        canvas.tag_bind(f"row_{index}", "<Button-1>", lambda _e: None)
                    except tk.TclError:
                        pass
            # Hairline baseline.
            canvas.create_line(label_width, height - 5, right, height - 5, fill=border, width=1)
        except (tk.TclError, ValueError):
            pass

    def row_at(y: float) -> Mapping[str, Any] | None:
        for top_y, bottom_y, row in hit_rows:
            if top_y <= y <= bottom_y:
                return row
        return None

    def on_motion(event: tk.Event) -> None:
        try:
            canvas.delete(tooltip_tag)
            row = row_at(float(event.y))
            if row is None:
                return
            label = str(row.get("label") or "")
            value = row.get("value_label") or row.get("value") or 0
            text = f"{label}: {value}"
            tx = min(max(8, int(event.x) + 12), max(8, int(canvas.winfo_width()) - 160))
            ty = max(8, int(event.y) - 26)
            font = ("TkDefaultFont", 9)
            text_id = canvas.create_text(tx + 8, ty + 5, text=text, anchor="nw", fill=token(palette, "text_primary", palette.ink), font=font, tags=tooltip_tag)
            bbox = canvas.bbox(text_id)
            if bbox:
                rect = rounded_polygon(
                    canvas, bbox[0] - 8, bbox[1] - 4, bbox[2] + 8, bbox[3] + 4, 6,
                    fill=token(palette, "modal", palette.surface), outline=token(palette, "border_strong", palette.border), width=1, tags=tooltip_tag,
                )
                canvas.tag_lower(rect, text_id)
        except (tk.TclError, ValueError, TypeError):
            pass

    def on_leave(_event: tk.Event) -> None:
        try:
            canvas.delete(tooltip_tag)
        except tk.TclError:
            pass

    def on_click(event: tk.Event) -> None:
        row = row_at(float(event.y))
        if row is None:
            return
        callback = row.get("callback")
        if callable(callback):
            callback(row)
            return
        if callable(on_click):
            on_click(row)

    def on_configure(event: tk.Event) -> None:
        try:
            event_width = int(event.width)
        except (TypeError, ValueError):
            return
        if abs(event_width - last_width[0]) > 1:
            redraw(event_width)

    if not getattr(canvas, "_mhc_chart_bound", False):
        try:
            canvas.bind("<Configure>", on_configure, add="+")
            canvas.bind("<Motion>", on_motion, add="+")
            canvas.bind("<Leave>", on_leave, add="+")
            canvas.bind("<Button-1>", on_click, add="+")
            setattr(canvas, "_mhc_chart_bound", True)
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
    """Draw a smooth polygon radar chart for domain scores."""

    try:
        canvas.configure(width=size, height=size, bg=token(palette, "surface", palette.surface), highlightthickness=0)
        canvas.delete("all")
    except tk.TclError:
        return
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
    ink = token(palette, "text_primary", palette.ink)
    border = token(palette, "border", palette.border)
    accent = token(palette, "chart_bar", palette.accent)
    alert = token(palette, "chart_bar_alert", palette.alert)

    def point(index: int, scale: float) -> tuple[float, float]:
        angle = -math.pi / 2 + 2 * math.pi * index / count
        return (cx + math.cos(angle) * radius * scale, cy + math.sin(angle) * radius * scale)

    for ring in (0.25, 0.5, 0.75, 1.0):
        coords: list[float] = []
        for index in range(count):
            x, y = point(index, ring)
            coords.extend([x, y])
        canvas.create_polygon(coords, outline=border, fill="", width=1)
    for index in range(count):
        x, y = point(index, 1.0)
        canvas.create_line(cx, cy, x, y, fill=border, width=1, dash=(2, 3))
    polygon: list[float] = []
    for index, row in enumerate(rows):
        value = max(0.0, min(max_value, float(row.get("value") or 0))) / max_value
        x, y = point(index, value)
        polygon.extend([x, y])
    canvas.create_polygon(
        polygon, outline=alert, fill=token(palette, "accent_soft", palette.accent_soft),
        width=2, smooth=True, splinesteps=24,
    )
    for index, row in enumerate(rows):
        value = max(0.0, min(max_value, float(row.get("value") or 0))) / max_value
        px, py = point(index, value)
        canvas.create_oval(px - 3, py - 3, px + 3, py + 3, fill=accent, outline=ink, width=1)
        x, y = point(index, 1.2)
        canvas.create_text(
            x, y, text=str(row.get("short_label") or row.get("label") or "")[:12],
            anchor="center", fill=ink, font=("TkDefaultFont", 8),
        )


def draw_sparkline(
    canvas: tk.Canvas,
    values: Sequence[float],
    palette: Any,
    *,
    width: int = 140,
    height: int = 36,
    color: str | None = None,
    fill: bool = True,
) -> None:
    """Draw a minimalist smooth sparkline with a faint area fill."""

    try:
        canvas.configure(width=width, height=height, bg=_canvas_bg(canvas, palette), highlightthickness=0)
        canvas.delete("all")
    except tk.TclError:
        return
    points = [float(value) for value in values]
    if not points:
        return
    line_color = color or token(palette, "accent", palette.accent)
    muted = token(palette, "border", palette.border)
    pad_x, pad_y = 4, 5
    left, right = pad_x, max(pad_x + 10, width - pad_x)
    top, bottom = pad_y, max(pad_y + 8, height - pad_y)
    low = min(points)
    high = max(points)
    span = high - low if high != low else 1.0
    if len(points) == 1:
        points = [points[0], points[0]]
    coords: list[float] = []
    for index, value in enumerate(points):
        x = left + (right - left) * index / max(1, len(points) - 1)
        y = bottom - (bottom - top) * (value - low) / span
        coords.extend([x, y])
    if fill and len(coords) >= 4:
        area = [left, bottom, *coords, right, bottom]
        try:
            canvas.create_polygon(area, fill=line_color, outline="", stipple="gray25", smooth=True, splinesteps=20)
        except tk.TclError:
            pass
    try:
        canvas.create_line(*coords, fill=muted, width=1, smooth=True, splinesteps=24)
        canvas.create_line(*coords, fill=line_color, width=2, smooth=True, splinesteps=24, capstyle=tk.ROUND)
        lx, ly = coords[-2], coords[-1]
        canvas.create_oval(lx - 2.5, ly - 2.5, lx + 2.5, ly + 2.5, fill=line_color, outline="")
    except tk.TclError:
        pass


def draw_line_chart(
    canvas: tk.Canvas,
    series: Sequence[Any],
    palette: Any,
    *,
    width: int = 420,
    height: int = 160,
    x_labels: Sequence[str] | None = None,
) -> None:
    """Draw a smooth multi-series line chart with faint gridlines and tooltips."""

    try:
        canvas.configure(width=width, height=height, bg=_canvas_bg(canvas, palette), highlightthickness=0)
        canvas.delete("all")
    except tk.TclError:
        return
    normalized: list[dict[str, Any]] = []
    for item in series:
        if isinstance(item, Mapping):
            values = [float(v) for v in (item.get("values") or [])]
            if values:
                normalized.append({"label": str(item.get("label") or ""), "values": values, "color": item.get("color")})
        else:
            values = [float(v) for v in (item or [])]
            if values:
                normalized.append({"label": "", "values": values, "color": None})
    if not normalized:
        return
    ink = token(palette, "text_primary", palette.ink)
    muted = token(palette, "text_secondary", palette.muted)
    grid = token(palette, "border", palette.border)
    colors = [
        token(palette, "accent", palette.accent),
        token(palette, "chart_bar_alert", palette.alert),
        token(palette, "warn", palette.warn),
    ]
    all_values = [value for series_item in normalized for value in series_item["values"]]
    low = min(all_values)
    high = max(all_values)
    if high == low:
        high = low + 1.0
    left, right, top, bottom = 34, max(60, width - 18), 18, max(40, height - 28)
    for step in range(4):
        y = top + (bottom - top) * step / 3
        try:
            canvas.create_line(left, y, right, y, fill=grid, width=1, dash=(2, 4))
        except tk.TclError:
            pass
    max_points = max(len(item["values"]) for item in normalized)
    for index, item in enumerate(normalized):
        values = item["values"]
        coords: list[float] = []
        for point_index, value in enumerate(values):
            x = left + (right - left) * (point_index / max(1, max_points - 1))
            y = bottom - (bottom - top) * (value - low) / (high - low)
            coords.extend([x, y])
        color = item.get("color") or colors[index % len(colors)]
        if len(coords) >= 4:
            area = [coords[0], bottom, *coords, coords[-2], bottom]
            try:
                canvas.create_polygon(area, fill=color, outline="", stipple="gray12", smooth=True, splinesteps=20)
            except tk.TclError:
                pass
        if len(coords) >= 4:
            canvas.create_line(*coords, fill=color, width=2, smooth=True, splinesteps=24, capstyle=tk.ROUND)
        else:
            canvas.create_line(*coords, fill=color, width=2)
        for point_index, value in enumerate(values):
            x = left + (right - left) * (point_index / max(1, max_points - 1))
            y = bottom - (bottom - top) * (value - low) / (high - low)
            canvas.create_oval(x - 2.5, y - 2.5, x + 2.5, y + 2.5, fill=color, outline="")
        if item["label"]:
            canvas.create_text(
                left + index * 100, 10, text=item["label"][:18], anchor="w", fill=ink,
                font=("TkDefaultFont", 8, "bold"),
            )
    canvas.create_text(6, top, text=f"{high:g}", anchor="w", fill=muted, font=("TkFixedFont", 8))
    canvas.create_text(6, bottom, text=f"{low:g}", anchor="w", fill=muted, font=("TkFixedFont", 8))
    if x_labels:
        for index, label in enumerate(x_labels[:max_points]):
            x = left + (right - left) * (index / max(1, max_points - 1))
            canvas.create_text(x, height - 8, text=str(label)[:10], anchor="center", fill=muted, font=("TkDefaultFont", 8))


__all__ = [
    "draw_bar_chart",
    "draw_line_chart",
    "draw_radar_chart",
    "draw_severity_gauge",
    "draw_sparkline",
]
