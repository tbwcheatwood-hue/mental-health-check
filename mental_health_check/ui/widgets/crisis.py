"""Non-dismissible (until acknowledged) crisis and support banner."""

from __future__ import annotations

import tkinter as tk
from typing import Any

from .controls import TactileButton, rounded_polygon, token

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
        "crisis_banner_icon",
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
    detail_text = "Reason: " + " ".join(reasons)
    if existing is not None:
        try:
            if (
                existing.winfo_exists()
                and getattr(app, "crisis_banner_palette", None) == palette.alert_bg
            ):
                detail = getattr(app, "crisis_banner_detail_label", None)
                if detail is not None and detail.winfo_exists():
                    detail.configure(text=detail_text)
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
    alert_bg = token(palette, "alert_bg", "#3A1F1A")
    alert_border = token(palette, "alert_border", "#8E4B3D")
    alert = token(palette, "alert", "#ED7A6B")
    slot.configure(bg=alert_bg)
    frame = tk.Frame(
        slot,
        bg=alert_bg,
        highlightthickness=1,
        highlightbackground=alert_border,
        highlightcolor=alert_border,
        bd=0,
        padx=18,
        pady=12,
    )
    frame.pack(fill="x", padx=24, pady=(10, 0))
    app.crisis_banner_frame = frame
    app.crisis_banner_palette = alert_bg

    # Left severity accent rail.
    rail = tk.Frame(frame, bg=alert, width=4, bd=0)
    rail.pack(side="left", fill="y", padx=(0, 14))

    row = tk.Frame(frame, bg=alert_bg)
    row.pack(side="left", fill="x", expand=True)
    left = tk.Frame(row, bg=alert_bg)
    left.pack(side="left", fill="x", expand=True)

    heading_row = tk.Frame(left, bg=alert_bg)
    heading_row.pack(fill="x")
    icon = tk.Canvas(
        heading_row,
        width=28,
        height=28,
        bg=alert_bg,
        highlightthickness=0,
        bd=0,
        takefocus=0,
    )
    icon.pack(side="left", padx=(0, 8))
    try:
        rounded_polygon(icon, 1, 1, 27, 27, 8, fill=alert_bg, outline=alert, width=1)
        icon.create_line(14, 7, 14, 15, fill=alert, width=2, capstyle=tk.ROUND)
        icon.create_oval(13, 19, 15, 21, fill=alert, outline=alert)
    except tk.TclError:
        pass
    app.crisis_banner_icon = icon
    tk.Label(
        heading_row,
        text=BANNER_TITLE,
        font=getattr(app, "fonts", {}).get("h2", ("TkDefaultFont", 13, "bold")),
        fg=alert,
        bg=alert_bg,
        anchor="w",
    ).pack(side="left", fill="x")
    body_label = tk.Label(
        left,
        text=BANNER_BODY,
        font=getattr(app, "fonts", {}).get("body_bold", ("TkDefaultFont", 10, "bold")),
        fg=token(palette, "text_primary", palette.ink),
        bg=alert_bg,
        anchor="w",
        justify="left",
        wraplength=420,
    )
    body_label.pack(fill="x", pady=(4, 2))
    app.crisis_banner_body_label = body_label
    detail_label = tk.Label(
        left,
        text=detail_text,
        font=getattr(app, "fonts", {}).get("small", ("TkDefaultFont", 9)),
        fg=token(palette, "text_secondary", palette.muted),
        bg=alert_bg,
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

    actions = tk.Frame(row, bg=alert_bg)
    actions.pack(side="right", anchor="n", padx=(12, 0))
    ack = TactileButton(
        actions,
        app,
        "Acknowledge",
        app.acknowledge_crisis,
        kind="primary",
        compact=True,
    )
    ack.pack(fill="x")
    if hasattr(app, "extra_buttons") and isinstance(app.extra_buttons, dict):
        app.extra_buttons["acknowledge_crisis"] = ack
    plan = TactileButton(
        actions,
        app,
        "Open safety plan",
        app.open_safety_plan,
        kind="secondary",
        compact=True,
    )
    plan.pack(fill="x", pady=(6, 0))
    if hasattr(app, "extra_buttons") and isinstance(app.extra_buttons, dict):
        app.extra_buttons["banner_safety_plan"] = plan
    return frame
