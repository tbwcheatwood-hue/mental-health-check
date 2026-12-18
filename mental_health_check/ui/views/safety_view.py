"""Crisis & Safety view with resources and an offline personal safety plan."""

from __future__ import annotations

import tkinter as tk
from typing import Any

PLAN_FIELDS = (
    ("warning_signs", "Warning signs I notice"),
    ("coping_strategies", "Coping strategies that help me"),
    ("trusted_contacts", "Trusted contacts and how to reach them (write them yourself; the app never dials)"),
    ("crisis_resources", "My local crisis resources and professionals"),
    ("reasons_to_live", "Reasons to keep going / things that matter to me"),
)

RESOURCE_POINTS = (
    "Do not wait for a score. Neither questionnaire assesses immediate safety.",
    "United States: call or text 988 for crisis support. Call 911 for immediate physical danger.",
    "These are U.S. numbers. Outside the United States, contact your local emergency or crisis service.",
    "The app never dials, texts, or sends anything. These controls are labels only.",
)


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
    _lbl(app, page, "CRISIS & SAFETY", font="overline", fg=palette.accent).pack(fill="x")
    _lbl(app, page, "Crisis and safety", font="page_title").pack(fill="x", pady=(4, 4))
    intro = _lbl(
        app,
        page,
        "Always available from the sidebar, the persistent urgent-help panel, and the crisis "
        "banner. Building a safety plan here works offline.",
        fg=palette.muted,
        wraplength=700,
    )
    intro.pack(fill="x")
    app._responsive_wrap(intro, page, margin=80)

    resource = tk.Frame(page, bg=palette.urgent_bg, highlightthickness=1, highlightbackground=palette.urgent_border, padx=16, pady=12)
    resource.pack(fill="x", pady=(12, 0))
    _lbl(app, resource, "Urgent help", font="h3", fg=palette.urgent_title, bg=palette.urgent_bg).pack(fill="x")
    for point in RESOURCE_POINTS:
        label = _lbl(app, resource, point, font="body_bold" if "988" in point else "body", fg=palette.urgent_body, bg=palette.urgent_bg, wraplength=660)
        label.pack(fill="x", pady=2)
        app._responsive_wrap(label, page, margin=80)
    app.safety_resource_labels = list(resource.winfo_children())

    if app.crisis_reasons and not app.crisis_acknowledged:
        _lbl(
            app,
            page,
            "A safety concern is currently active. The crisis banner stays visible until you "
            "acknowledge it. Acknowledging does not remove the concern.",
            font="body_bold",
            fg=palette.alert,
            wraplength=700,
        ).pack(fill="x", pady=(8, 0))

    card = tk.Frame(page, bg=palette.surface, highlightthickness=1, highlightbackground=palette.border, padx=16, pady=14)
    card.pack(fill="x", pady=(12, 0))
    tk.Frame(card, bg=getattr(palette, "specular_top", palette.border), height=1).pack(fill="x", pady=(0, 10))
    _lbl(app, card, "Personal Safety Plan (local, optional)", font="h3", bg=palette.surface).pack(fill="x")
    intro = _lbl(
        app,
        card,
        "Write your own plan in your own words. In Ephemeral Mode it stays in memory only. "
        "In Encrypted Vault mode, pressing Save writes it to your local encrypted vault.",
        font="small",
        fg=palette.muted,
        bg=palette.surface,
        wraplength=640,
    )
    intro.pack(fill="x", pady=(2, 8))
    app._responsive_wrap(intro, page, margin=80)

    plan = app.safety_plan_current() if hasattr(app, "safety_plan_current") else {}
    app.safety_plan_entries = {}
    for field_id, label_text in PLAN_FIELDS:
        _lbl(app, card, label_text, font="body_bold", bg=palette.surface).pack(fill="x", pady=(4, 2))
        text = tk.Text(
            card,
            height=3,
            wrap="word",
            font=app.fonts["body"],
            bg=palette.surface_alt,
            fg=palette.ink,
            insertbackground=palette.ink,
            relief="flat",
            highlightthickness=2,
            highlightbackground=palette.border,
            highlightcolor=palette.focus,
            padx=8,
            pady=6,
        )
        text.pack(fill="x")
        existing = str(plan.get(field_id) or "")
        if existing:
            text.insert("1.0", existing)
        app.safety_plan_entries[field_id] = text

    actions = tk.Frame(card, bg=palette.surface)
    actions.pack(fill="x", pady=(10, 0))
    _btn(app, actions, "Save safety plan", app.save_safety_plan_click, key="save_safety_plan", kind="primary").pack(side="left")
    _btn(app, actions, "Clear plan fields", app.clear_safety_plan_fields, key="clear_safety_plan").pack(side="left", padx=(8, 0))
    tk.Label(card, textvariable=app.safety_status_text, font=app.fonts["small_bold"], fg=palette.accent_dark, bg=palette.surface, anchor="w").pack(fill="x", pady=(8, 0))

    actions2 = tk.Frame(page, bg=palette.bg)
    actions2.pack(fill="x", pady=(12, 0))
    _btn(app, actions2, "Open Privacy & Settings", app.open_settings, key="safety_open_settings", kind="ghost").pack(side="left")
    _btn(app, actions2, "Back to overview", app.show_home, key="safety_back_home", kind="ghost").pack(side="left", padx=(8, 0))
