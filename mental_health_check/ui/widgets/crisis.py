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


def build_crisis_banner(app: Any, parent: tk.Misc) -> tk.Frame:
    """Create or refresh the crisis banner in the shell's banner slot."""

    clear_crisis_banner(app)
    reasons = tuple(getattr(app, "crisis_reasons", ()) or ())
    if not reasons or getattr(app, "crisis_acknowledged", False):
        return None
    palette = app.palette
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
    tk.Label(
        left,
        text=BANNER_BODY,
        font=app.fonts["body_bold"],
        fg=palette.ink,
        bg=palette.alert_bg,
        anchor="w",
        justify="left",
        wraplength=620,
    ).pack(fill="x", pady=(4, 2))
    detail = "Reason: " + " ".join(reasons)
    tk.Label(
        left,
        text=detail,
        font=app.fonts["small"],
        fg=palette.ink,
        bg=palette.alert_bg,
        anchor="w",
        justify="left",
        wraplength=620,
    ).pack(fill="x")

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
