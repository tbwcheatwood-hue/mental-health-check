"""Non-dismissible (until acknowledged) crisis and support banner."""

from __future__ import annotations

import tkinter as tk
from typing import Any

BANNER_TITLE = "Crisis & support"
BANNER_BODY = (
    "A safety concern was endorsed. Do not wait for a score. "
    "Neither questionnaire assesses immediate safety. "
    "If there is immediate danger, call 911 (U.S.). "
    "For U.S. crisis support, call or text 988. "
    "These are U.S. numbers; outside the United States contact your local "
    "emergency or crisis service."
)


def clear_crisis_banner(app: Any) -> None:
    frame = getattr(app, "crisis_banner_frame", None)
    if frame is not None:
        try:
            frame.destroy()
        except tk.TclError:
            pass
    app.crisis_banner_frame = None
    for attribute in (
        "crisis_banner_body_label",
        "crisis_banner_detail_label",
        "crisis_banner_palette",
    ):
        if hasattr(app, attribute):
            setattr(app, attribute, None)
    for key in ("acknowledge_crisis", "banner_safety_plan"):
        buttons = getattr(app, "extra_buttons", None)
        if isinstance(buttons, dict):
            buttons.pop(key, None)


def build_crisis_banner(app: Any, parent: tk.Misc) -> tk.Frame | None:
    """Create or refresh the crisis banner in the shell's banner slot."""

    reasons = tuple(getattr(app, "crisis_reasons", ()) or ())
    if not reasons or getattr(app, "crisis_acknowledged", False):
        clear_crisis_banner(app)
        return None
    palette = app.palette
    existing = getattr(app, "crisis_banner_frame", None)
    if existing is not None:
        try:
            if (
                existing.winfo_exists()
                and getattr(app, "crisis_banner_palette", None) == palette.alert_bg
            ):
                detail = getattr(app, "crisis_banner_detail_label", None)
                if detail is not None and detail.winfo_exists():
                    detail.configure(text="Reason: " + " ".join(reasons))
                buttons = getattr(app, "extra_buttons", {})
                ack_button = buttons.get("acknowledge_crisis")
                plan_button = buttons.get("banner_safety_plan")
                if (
                    ack_button is not None
                    and ack_button.winfo_exists()
                    and plan_button is not None
                    and plan_button.winfo_exists()
                ):
                    return existing
        except tk.TclError:
            pass
    clear_crisis_banner(app)
    slot = app.banner_slot
    slot.configure(bg=palette.alert_bg)
    frame = tk.Frame(
        slot,
        bg=palette.alert_bg,
        highlightthickness=1,
        highlightbackground=palette.alert_border,
        highlightcolor=palette.alert_border,
        padx=18,
        pady=12,
    )
    frame.pack(fill="x", padx=24, pady=(10, 0))
    app.crisis_banner_frame = frame
    app.crisis_banner_palette = palette.alert_bg

    row = tk.Frame(frame, bg=palette.alert_bg)
    row.pack(fill="x")
    left = tk.Frame(row, bg=palette.alert_bg)
    left.pack(side="left", fill="x", expand=True)
    tk.Label(
        left,
        text=BANNER_TITLE,
        font=app.fonts["h2"],
        fg=palette.alert,
        bg=palette.alert_bg,
        anchor="w",
    ).pack(fill="x")
    body_label = tk.Label(
        left,
        text=BANNER_BODY,
        font=app.fonts["body_bold"],
        fg=palette.ink,
        bg=palette.alert_bg,
        anchor="w",
        justify="left",
        wraplength=420,
    )
    body_label.pack(fill="x", pady=(4, 2))
    app.crisis_banner_body_label = body_label
    detail = "Reason: " + " ".join(reasons)
    detail_label = tk.Label(
        left,
        text=detail,
        font=app.fonts["small"],
        fg=palette.ink,
        bg=palette.alert_bg,
        anchor="w",
        justify="left",
        wraplength=420,
    )
    detail_label.pack(fill="x")
    app.crisis_banner_detail_label = detail_label

    def adjust_wrap(event: tk.Event) -> None:
        try:
            wrap = max(200, min(760, int(event.width) - 230))
        except (TypeError, ValueError):
            return
        for label in (body_label, detail_label):
            try:
                if label.winfo_exists():
                    label.configure(wraplength=wrap)
            except tk.TclError:
                pass

    frame.bind("<Configure>", adjust_wrap, add="+")

    actions = tk.Frame(row, bg=palette.alert_bg)
    actions.pack(side="right", anchor="n", padx=(12, 0))
    ack = tk.Button(
        actions,
        text="Acknowledge",
        command=app.acknowledge_crisis,
        font=app.fonts["button"],
        relief="flat",
        borderwidth=0,
        highlightthickness=2,
        takefocus=True,
        cursor="hand2",
        bg=palette.accent,
        fg=palette.on_accent,
        activebackground=palette.accent_hover,
        activeforeground=palette.on_accent,
        highlightbackground=palette.accent,
        highlightcolor=palette.focus,
        padx=14,
        pady=8,
    )
    ack.pack(fill="x")
    ack.bind("<Return>", lambda _event: app.acknowledge_crisis() or "break")
    app.extra_buttons["acknowledge_crisis"] = ack
    plan = tk.Button(
        actions,
        text="Open safety plan",
        command=app.open_safety_plan,
        font=app.fonts["button"],
        relief="flat",
        borderwidth=0,
        highlightthickness=2,
        takefocus=True,
        cursor="hand2",
        bg=palette.surface,
        fg=palette.ink,
        activebackground=palette.accent_soft,
        activeforeground=palette.ink,
        highlightbackground=palette.alert_border,
        highlightcolor=palette.focus,
        padx=14,
        pady=8,
    )
    plan.pack(fill="x", pady=(6, 0))
    plan.bind("<Return>", lambda _event: app.open_safety_plan() or "break")
    app.extra_buttons["banner_safety_plan"] = plan
    return frame
