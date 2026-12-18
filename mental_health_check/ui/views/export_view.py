"""Clinician summary export view with deterministic preview and local AI brief."""

from __future__ import annotations

import json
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
    _lbl(app, page, "Clinician handoff brief", font="page_title").pack(fill="x", pady=(4, 4))
    intro = _lbl(
        app,
        page,
        "Build a clean handoff summary from what you entered: completed screeners, raw scores, "
        "cross-cutting profile, functional impact, stressors, cultural context, and DSM-5-TR "
        "reference checkpoints. It is not a diagnosis. The deterministic summary is always the "
        "default; the optional local AI brief runs only when you enable it and press Generate.",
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

    try:
        app._read_ai_settings_from_vars()
    except (AttributeError, tk.TclError):
        pass
    app.report_data = app.build_report()

    # Mode segmented pill.
    mode_row = tk.Frame(page, bg=palette.bg)
    mode_row.pack(fill="x", pady=(0, 8))
    _lbl(app, mode_row, "MODE", font="overline", fg=palette.muted).pack(side="left", padx=(0, 8))
    _btn(
        app,
        mode_row,
        "Deterministic Summary",
        lambda: app.set_export_mode("deterministic"),
        key="export_mode_deterministic",
        kind="primary" if app.export_mode == "deterministic" else "secondary",
    ).pack(side="left")
    _btn(
        app,
        mode_row,
        "AI-Enhanced Brief",
        lambda: app.set_export_mode("ai"),
        key="export_mode_ai",
        kind="primary" if app.export_mode == "ai" else "secondary",
    ).pack(side="left", padx=(6, 0))

    # Local AI action row.
    ai_row = tk.Frame(page, bg=palette.bg)
    ai_row.pack(fill="x", pady=(0, 2))
    snapshot = None
    has_data = False
    try:
        snapshot = app.build_ai_snapshot()
        has_data = bool(snapshot.get("screeners") or snapshot.get("dsm_entries"))
    except Exception:  # noqa: BLE001 - UI hint only
        has_data = False
    ai_enabled = bool(app.ai_settings.get("enabled"))
    can_generate = bool(ai_enabled and has_data and app.ai_settings.get("model") and not app.ai_loading)
    generate_button = _btn(
        app,
        ai_row,
        "Generate AI Brief",
        app.generate_ai_brief_click,
        key="generate_ai_brief",
        kind="primary",
    )
    generate_button.pack(side="left")
    if not can_generate:
        generate_button.configure(state="disabled", cursor="arrow")
    cancel_button = _btn(
        app,
        ai_row,
        "Cancel",
        app.cancel_ai_generation,
        key="cancel_ai_generation",
    )
    cancel_button.pack(side="left", padx=(6, 0))
    if not app.ai_loading:
        cancel_button.configure(state="disabled", cursor="arrow")
    if app.ai_draft is not None:
        _btn(
            app,
            ai_row,
            "Revert to Deterministic Summary",
            app.revert_to_deterministic_summary,
            key="revert_deterministic_summary",
            kind="ghost",
        ).pack(side="left", padx=(6, 0))
    toggle_label = "Hide Local Payload" if app.ai_payload_visible else "Inspect Local Payload"
    payload_button = _btn(
        app,
        ai_row,
        toggle_label,
        app.toggle_ai_payload_inspector,
        key="toggle_ai_payload",
        kind="ghost",
    )
    payload_button.pack(side="left", padx=(6, 0))
    if app.ai_payload is None:
        payload_button.configure(state="disabled", cursor="arrow")

    if app.ai_loading:
        hint_text = "Generating a local brief. You can cancel at any time; the deterministic summary stays available."
    elif not ai_enabled:
        hint_text = "Local AI is off. Enable it in Privacy & Settings to generate an AI-enhanced brief."
    elif not has_data:
        hint_text = "Complete a screener or add a DSM-5-TR reference item before generating an AI brief."
    elif not app.ai_settings.get("model"):
        hint_text = "Detect and choose a local model in Privacy & Settings first."
    else:
        hint_text = "Local-only: the payload is sent only to your allowed local endpoint. Nothing goes to the cloud."
    app.ai_summary_hint_text.set(hint_text)
    hint = tk.Label(
        page,
        textvariable=app.ai_summary_hint_text,
        font=app.fonts["small"],
        fg=palette.muted,
        bg=palette.bg,
        anchor="w",
        justify="left",
        wraplength=720,
    )
    hint.pack(fill="x")
    app._responsive_wrap(hint, page, margin=40)

    if app.ai_loading:
        progress = tk.Label(
            page,
            textvariable=app.ai_progress_text,
            font=app.fonts["small_bold"],
            fg=palette.accent_dark,
            bg=palette.bg,
            anchor="w",
            justify="left",
        )
        progress.pack(fill="x", pady=(6, 0))
        app.ai_progress_label = progress

    if app.ai_error_text.get():
        error_banner = tk.Frame(
            page,
            bg=palette.alert_bg,
            highlightthickness=1,
            highlightbackground=palette.alert_border,
            padx=12,
            pady=8,
        )
        error_banner.pack(fill="x", pady=(6, 0))
        tk.Label(
            error_banner,
            textvariable=app.ai_error_text,
            font=app.fonts["small_bold"],
            fg=palette.alert,
            bg=palette.alert_bg,
            anchor="w",
            justify="left",
            wraplength=680,
        ).pack(fill="x")
        app.ai_error_banner = error_banner
    else:
        app.ai_error_banner = None

    # AI draft badge, warning banner, and payload inspector.
    draft = app.ai_draft if isinstance(app.ai_draft, dict) else None
    if draft is not None and app.export_mode == "ai":
        verified = bool(draft.get("verified", False))
        badge_text = draft.get("badge") or draft.get("headline") or (
            "LOCAL AI DRAFT \u2022 VERIFIED AGAINST SESSION DATA"
            if verified
            else "VERIFICATION WARNING \u2014 REVIEW MISMATCHES"
        )
        draft_frame = tk.Frame(
            page,
            bg=palette.surface,
            highlightthickness=1,
            highlightbackground=palette.alert_border if not verified else palette.border_strong,
            padx=12,
            pady=8,
        )
        draft_frame.pack(fill="x", pady=(8, 6))
        badge_bg = palette.alert_bg if not verified else palette.accent_soft_light
        badge_fg = palette.alert if not verified else palette.accent_dark
        tk.Label(
            draft_frame,
            text=str(badge_text),
            font=app.fonts["small_bold"],
            fg=badge_fg,
            bg=badge_bg,
            padx=8,
            pady=3,
            anchor="w",
            justify="left",
        ).pack(fill="x")
        app.ai_draft_badge_label = draft_frame.winfo_children()[-1]
        model_text = f"Local model: {draft.get('model') or 'not recorded'}  \u2022  Generated: {draft.get('generated_at') or 'not recorded'}"
        tk.Label(
            draft_frame,
            text=model_text,
            font=app.fonts["small"],
            fg=palette.muted,
            bg=palette.surface,
            anchor="w",
            justify="left",
        ).pack(fill="x", pady=(4, 0))
        warnings = list(draft.get("warnings") or [])
        if warnings:
            warn_box = tk.Frame(draft_frame, bg=palette.alert_bg, padx=8, pady=6)
            warn_box.pack(fill="x", pady=(6, 0))
            tk.Label(
                warn_box,
                text="VERIFICATION WARNING \u2014 REVIEW MISMATCHES",
                font=app.fonts["small_bold"],
                fg=palette.alert,
                bg=palette.alert_bg,
                anchor="w",
                justify="left",
            ).pack(fill="x")
            for warning in warnings:
                tk.Label(
                    warn_box,
                    text=f"\u2022 {warning}",
                    font=app.fonts["small"],
                    fg=palette.alert,
                    bg=palette.alert_bg,
                    anchor="w",
                    justify="left",
                    wraplength=640,
                ).pack(fill="x")
        alerts = list(draft.get("safety_alert") or [])
        if alerts:
            alert_box = tk.Frame(
                draft_frame,
                bg=palette.alert_bg,
                highlightthickness=1,
                highlightbackground=palette.alert_border,
                padx=8,
                pady=6,
            )
            alert_box.pack(fill="x", pady=(6, 0))
            for line in alerts:
                tk.Label(
                    alert_box,
                    text=str(line),
                    font=app.fonts["small_bold"],
                    fg=palette.alert,
                    bg=palette.alert_bg,
                    anchor="w",
                    justify="left",
                    wraplength=640,
                ).pack(fill="x")
    else:
        app.ai_draft_badge_label = None

    if app.ai_payload_visible and isinstance(app.ai_payload, dict):
        payload_frame = tk.Frame(
            page,
            bg=palette.surface,
            highlightthickness=1,
            highlightbackground=palette.border,
        )
        payload_frame.pack(fill="x", pady=(4, 8))
        tk.Label(
            payload_frame,
            text="INSPECT LOCAL PAYLOAD \u2014 EXACT JSON SENT TO THE LOCAL MODEL",
            font=app.fonts["overline"],
            fg=palette.accent,
            bg=palette.surface,
            anchor="w",
            justify="left",
        ).pack(fill="x", padx=10, pady=(8, 4))
        payload_widget = tk.Text(
            payload_frame,
            height=12,
            wrap="none",
            font=app.fonts["mono_small"],
            bg=palette.surface_alt,
            fg=palette.ink,
            insertbackground=palette.ink,
            relief="flat",
            highlightthickness=0,
            padx=8,
            pady=6,
        )
        payload_widget.pack(fill="x", padx=10, pady=(0, 10))
        payload_widget.insert(
            "1.0", json.dumps(app.ai_payload, indent=2, sort_keys=True, ensure_ascii=False)
        )
        payload_widget.configure(state="disabled")
        app.ai_payload_widget = payload_widget
    else:
        if getattr(app, "ai_payload_widget", None) is not None:
            try:
                if app.ai_payload_widget.winfo_exists():
                    app.ai_payload_widget.configure(state="normal")
                    app.ai_payload_widget.delete("1.0", "end")
                    app.ai_payload_widget.configure(state="disabled")
            except tk.TclError:
                pass
        app.ai_payload_widget = None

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
    if app.ai_status_text.get():
        tk.Label(
            page,
            textvariable=app.ai_status_text,
            font=app.fonts["small_bold"],
            fg=palette.accent_dark,
            bg=palette.bg,
            anchor="w",
            justify="left",
            wraplength=720,
        ).pack(fill="x", pady=(4, 0))
