"""Clinician summary export view with preview and explicit download."""

from __future__ import annotations

import tkinter as tk
from typing import Any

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
    _lbl(app, page, "CLINICIAN SUMMARY", font="overline", fg=palette.accent).pack(fill="x")
    _lbl(app, page, "Offline clinician prep summary", font="page_title").pack(fill="x", pady=(4, 4))
    intro = _lbl(
        app,
        page,
        "A clean handoff summary built only from what you entered: completed screeners, raw "
        "scores, cross-cutting profile, functional impact, stressors, cultural context, and "
        "DSM-5-TR reference checkpoints. It is not a diagnosis. Files are written only when "
        "you choose an export format and a save location.",
        fg=palette.muted,
        wraplength=720,
    )
    intro.pack(fill="x")
    app._responsive_wrap(intro, page, margin=40)

    notice = _lbl(
        app,
        page,
        "Privacy reminder: an exported file contains sensitive health information and sits "
        "outside the app's memory. Store it carefully. In Ephemeral Mode the app still writes "
        "only the file you explicitly export.",
        font="small",
        fg=palette.warn,
        wraplength=720,
    )
    notice.pack(fill="x", pady=(4, 8))
    app._responsive_wrap(notice, page, margin=40)

    app.report_data = app.build_report()
    cross = app.report_data.get("cross_cutting")
    if cross:
        rows = [
            {"label": d.get("name", ""), "value": d.get("score", 0), "max_value": d.get("max_score", 8), "elevated": d.get("elevated", False)}
            for d in cross.get("domains") or []
        ]
        chart = tk.Canvas(page, bg=palette.surface, highlightthickness=1, highlightbackground=palette.border)
        chart.pack(fill="x", pady=(0, 10))
        draw_bar_chart(chart, rows, palette, width=560, max_value=8)
        app.export_chart = chart

    preview_label = _lbl(app, page, "MARKDOWN PREVIEW", font="overline", fg=palette.accent)
    preview_label.pack(fill="x", pady=(4, 4))
    wrap = tk.Frame(page, bg=palette.surface, highlightthickness=1, highlightbackground=palette.border)
    wrap.pack(fill="both", expand=True)
    tk.Frame(wrap, bg=getattr(palette, "specular_top", palette.border), height=1).pack(fill="x")
    app.export_preview = tk.Text(
        wrap,
        height=18,
        wrap="word",
        font=app.fonts["small"],
        bg=palette.surface,
        fg=palette.ink,
        insertbackground=palette.ink,
        relief="flat",
        highlightthickness=0,
        padx=12,
        pady=10,
    )
    app.export_preview.pack(fill="both", expand=True)
    preview_text = str(app.render_report_preview("md"))
    app.export_preview.insert("1.0", preview_text)
    app.export_preview.configure(state="disabled")

    actions = tk.Frame(page, bg=palette.bg)
    actions.pack(fill="x", pady=(12, 0))
    _btn(app, actions, "Export Markdown (.md)", lambda: app.export_report_click("md"), key="export_md", kind="primary").pack(side="left")
    _btn(app, actions, "Export JSON (.json)", lambda: app.export_report_click("json"), key="export_json").pack(side="left", padx=(8, 0))
    _btn(app, actions, "Export PDF (.pdf)", lambda: app.export_report_click("pdf"), key="export_pdf").pack(side="left", padx=(8, 0))
    _btn(app, actions, "Refresh preview", app.refresh_report_preview, key="refresh_preview", kind="ghost").pack(side="left", padx=(8, 0))
    status = tk.Label(page, textvariable=app.export_status_text, font=app.fonts["small_bold"], fg=palette.accent_dark, bg=palette.bg, anchor="w", justify="left")
    status.pack(fill="x", pady=(8, 0))
    app.export_status_label = status
