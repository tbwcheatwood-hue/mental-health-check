"""Trends & History view with local longitudinal charts and privacy explainer."""

from __future__ import annotations

import tkinter as tk
from typing import Any

from ... import storage
from ...instruments import get_instrument
from ..widgets.charts import draw_bar_chart


def _lbl(app: Any, parent: tk.Misc, text: str, *, font: str = "body", fg: str | None = None, bg: str | None = None, **kwargs: Any) -> tk.Label:
    palette = app.palette
    if bg is None:
        try:
            bg = str(parent.cget("bg"))
        except tk.TclError:
            bg = palette.bg
    return tk.Label(parent, text=text, font=app.fonts[font], fg=fg or palette.ink, bg=bg, anchor="w", justify="left", **kwargs)


def _btn(app: Any, parent: tk.Misc, text: str, command: Any, key: str, kind: str = "secondary") -> tk.Button:
    palette = app.palette
    if kind == "primary":
        bg, fg, abg, afg, border = palette.accent, palette.on_accent, palette.accent_hover, palette.on_accent, palette.accent
    else:
        bg, fg, abg, afg, border = palette.surface, palette.ink, palette.accent_soft_light, palette.ink, palette.border_strong
    button = tk.Button(parent, text=text, command=command, font=app.fonts["small_bold"], relief="flat", borderwidth=0,
                       highlightthickness=2, takefocus=True, cursor="hand2", bg=bg, fg=fg, activebackground=abg,
                       activeforeground=afg, highlightbackground=border, highlightcolor=palette.focus, padx=12, pady=7,
                       anchor="w", justify="left")
    button.bind("<Return>", lambda _e, b=button: app._activate_button(b))
    app.buttons[key] = button
    return button


def render(app: Any, page: tk.Frame) -> None:
    palette = app.palette
    _lbl(app, page, "TRENDS & HISTORY", font="overline", fg=palette.accent).pack(fill="x")
    _lbl(app, page, "Your local trend view", font="page_title").pack(fill="x", pady=(4, 4))
    intro = _lbl(
        app,
        page,
        "Track baseline and follow-up scores across this session or your encrypted local vault. "
        "Score changes are compared with tagged stressors and notes. A change is a conversation "
        "prompt, not a diagnosis.",
        fg=palette.muted,
        wraplength=700,
    )
    intro.pack(fill="x")
    app._responsive_wrap(intro, page, margin=40)

    if app.store.mode == "ephemeral":
        info_bg = palette.accent_soft_light
        info_title = "Ephemeral Session Mode"
        info_body = (
            "Records exist in memory only for this window and are never written to disk. "
            "Close the app, reset, or use Panic Wipe and they are gone. Enable the "
            "encrypted local vault in Privacy & Settings if you choose to keep history "
            "on this device."
        )
        _info(app, page, info_title, info_body, info_bg, key="trends_privacy_note")
    elif not app.store.unlocked:
        _info(
            app,
            page,
            "Encrypted vault is locked",
            "Unlock the vault in Privacy & Settings to view saved history. Nothing is decrypted or read while locked.",
            palette.surface_alt,
            key="trends_privacy_note",
        )
    else:
        _info(
            app,
            page,
            "Encrypted vault is unlocked",
            "History is stored only in the local encrypted vault on this device. It is never uploaded.",
            palette.accent_soft_light,
            key="trends_privacy_note",
        )

    records = app.all_records()
    if not records:
        card, inner = app_card(app, page)
        card.pack(fill="x", pady=(14, 0))
        _lbl(app, inner, "No completed screens yet", font="h3", bg=palette.surface).pack(fill="x")
        _lbl(
            app,
            inner,
            "Complete a validated screener, the Stage 1 cross-cutting check, or the daily "
            "functioning check to see a trend here.",
            fg=palette.muted,
            bg=palette.surface,
            wraplength=620,
        ).pack(fill="x", pady=(2, 10))
        _btn(app, inner, "Open screeners", app.open_screeners, key="trends_start_screeners", kind="primary").pack(anchor="w")
        return

    trends = storage.all_trends(records)
    for instrument_id, summary in trends.items():
        try:
            name = get_instrument(instrument_id).title
        except ValueError:
            name = instrument_id.upper()
        card, inner = app_card(app, page)
        card.pack(fill="x", pady=(12, 0))
        _lbl(app, inner, name, font="card_title", bg=palette.surface).pack(fill="x")
        baseline = summary["baseline"]
        latest = summary["latest"]
        overall = summary["overall"]
        _lbl(
            app,
            inner,
            f"{summary['count']} completed record(s). Baseline {baseline['score']} → latest "
            f"{latest['score']} out of {baseline.get('max_score') or 6}. "
            f"Overall direction: {overall['direction']} (change {overall['delta']:+d}).",
            font="body_bold",
            bg=palette.surface,
        ).pack(fill="x", pady=(2, 2))
        _lbl(app, inner, overall["wording"], font="small", fg=palette.muted, bg=palette.surface).pack(fill="x")

        rows = [
            {
                "label": str(point["timestamp"])[:16].replace("T", " "),
                "value": point["score"],
                "max_value": point.get("max_score") or 6,
                "elevated": bool(point.get("at_or_above_threshold")),
            }
            for point in summary["series"]
        ]
        chart = tk.Canvas(inner, bg=palette.surface, highlightthickness=1, highlightbackground=palette.border)
        chart.pack(fill="x", pady=(8, 4))
        draw_bar_chart(chart, rows, palette, width=540, max_value=6)
        if hasattr(app, "trend_charts"):
            app.trend_charts[instrument_id] = chart
        else:
            app.trend_charts = {instrument_id: chart}

        if summary["changes"]:
            _lbl(app, inner, "Session-to-session changes", font="h3", bg=palette.surface).pack(fill="x", pady=(8, 2))
            for change in summary["changes"]:
                line = (
                    f"{change['from']} → {change['to']} ({change['delta']:+d}): "
                    f"{change['direction']}"
                )
                _lbl(app, inner, line, font="body_bold", bg=palette.surface).pack(fill="x", pady=1)
                extra = []
                if change.get("stressors"):
                    extra.append("stressors: " + ", ".join(change["stressors"]))
                if change.get("notes"):
                    extra.append("note: " + change["notes"])
                if change.get("medication_or_routine_note"):
                    extra.append("medication/routine note: " + change["medication_or_routine_note"])
                if extra:
                    _lbl(app, inner, "; ".join(extra), font="small", fg=palette.muted, bg=palette.surface, wraplength=560).pack(fill="x")
                if change["meaningful"] and change.get("stressors"):
                    _lbl(
                        app,
                        inner,
                        "This meaningful shift coincided with a tagged stressor. It suggests a topic to discuss, not a cause.",
                        font="small",
                        fg=palette.muted,
                        bg=palette.surface,
                        wraplength=560,
                    ).pack(fill="x")
        if summary["stressor_correlations"]:
            _lbl(app, inner, "Tagged stressors near score shifts", font="h3", bg=palette.surface).pack(fill="x", pady=(8, 2))
            for item in summary["stressor_correlations"]:
                _lbl(app, inner, item["note"], font="small", fg=palette.muted, bg=palette.surface, wraplength=560).pack(fill="x")

    cross = storage.latest_cross_cutting(records)
    whodas = storage.latest_whodas(records)
    if cross or whodas:
        card, inner = app_card(app, page)
        card.pack(fill="x", pady=(12, 0))
        _lbl(app, inner, "Context and functioning snapshots", font="h3", bg=palette.surface).pack(fill="x")
        if cross:
            cc = cross["cross_cutting"]
            _lbl(
                app,
                inner,
                f"Latest Stage 1: {len(cc.get('elevated_domains') or [])} elevated domain(s); "
                f"acute risk flag: {cc.get('acute_risk')}.",
                bg=palette.surface,
                wraplength=560,
            ).pack(fill="x", pady=2)
        if whodas:
            w = whodas["whodas"]
            _lbl(
                app,
                inner,
                f"Latest functioning check: {w.get('score_100')} out of 100 "
                f"(threshold {w.get('threshold')}; impaired range: {w.get('impaired')}).",
                bg=palette.surface,
                wraplength=560,
            ).pack(fill="x", pady=2)

    actions = tk.Frame(page, bg=palette.bg)
    actions.pack(fill="x", pady=(14, 0))
    _btn(app, actions, "Open clinician summary", app.open_export_view, key="trends_open_export", kind="primary").pack(side="left")
    _btn(app, actions, "Open privacy settings", app.open_settings, key="trends_open_settings").pack(side="left", padx=(8, 0))


def app_card(app: Any, parent: tk.Misc) -> tuple[tk.Frame, tk.Frame]:
    palette = app.palette
    card = tk.Frame(parent, bg=palette.surface, highlightthickness=1, highlightbackground=palette.border, padx=16, pady=14)
    tk.Frame(card, bg=getattr(palette, "specular_top", palette.border), height=1).pack(fill="x", pady=(0, 10))
    inner = tk.Frame(card, bg=palette.surface)
    inner.pack(fill="both", expand=True)
    return card, inner


def _info(app: Any, parent: tk.Misc, title: str, body: str, bg: str, *, key: str) -> None:
    palette = app.palette
    frame = tk.Frame(parent, bg=bg, highlightthickness=1, highlightbackground=palette.border, padx=14, pady=10)
    frame.pack(fill="x", pady=(12, 0))
    tk.Frame(frame, bg=palette.accent, width=28, height=2).pack(anchor="w", pady=(0, 6))
    _lbl(app, frame, title, font="h3", bg=bg).pack(fill="x")
    label = _lbl(app, frame, body, fg=palette.muted, bg=bg, wraplength=680)
    label.pack(fill="x", pady=(2, 0))
    app._responsive_wrap(label, parent, margin=80)
    setattr(app, key, label)
