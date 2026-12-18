"""Categorized, searchable screener hub with a responsive card grid."""

from __future__ import annotations

import tkinter as tk
from typing import Any, Callable

from ...instruments import CATEGORY_ORDER, categories, list_instruments, search_instruments
from ..widgets.charts import draw_bar_chart  # noqa: F401  (kept for cross-view imports)

try:  # Shared controls arrive with the overlay merge; keep a clean fallback.
    from ..widgets import controls as _controls
except ImportError:  # pragma: no cover - exercised only before integration
    _controls = None

try:
    from ..icons import draw_icon as _shared_draw_icon
except ImportError:  # pragma: no cover
    _shared_draw_icon = None


def _tok(palette: Any, name: str, fallback: str) -> str:
    value = getattr(palette, name, None)
    return str(value) if value else fallback


def _label(
    app: Any,
    parent: tk.Misc,
    text: str,
    *,
    font: str = "body",
    fg: str | None = None,
    bg: str | None = None,
    **kwargs: Any,
) -> tk.Label:
    palette = app.palette
    background = bg
    if background is None:
        try:
            background = str(parent.cget("bg"))
        except tk.TclError:
            background = palette.bg
    return tk.Label(
        parent,
        text=text,
        font=app.fonts.get(font, app.fonts["small"]),
        fg=fg or _tok(palette, "text_primary", palette.ink),
        bg=background,
        anchor="w",
        justify="left",
        **kwargs,
    )


def _card(app: Any, parent: tk.Misc, *, bg: str | None = None) -> tuple[tk.Frame, tk.Frame]:
    palette = app.palette
    card_bg = bg or palette.surface
    outer = tk.Frame(
        parent,
        bg=card_bg,
        highlightthickness=1,
        highlightbackground=_tok(palette, "border", palette.border),
        highlightcolor=_tok(palette, "border_strong", palette.border_strong),
    )
    # A one-pixel inner highlight gives cards a crisp, tactile top edge.
    spec = tk.Frame(outer, bg=_tok(palette, "specular_top", palette.surface_alt), height=1)
    spec.pack(fill="x")
    inner = tk.Frame(outer, bg=card_bg, padx=16, pady=14)
    inner.pack(fill="both", expand=True)
    return outer, inner


def _button(
    app: Any,
    parent: tk.Misc,
    text: str,
    command: Callable[[], Any],
    *,
    kind: str = "primary",
    key: str | None = None,
    compact: bool = False,
    icon: str | None = None,
) -> Any:
    if _controls is not None:
        try:
            button = _controls.make_button(
                parent,
                app,
                text,
                command,
                kind=kind,
                key=key,
                compact=compact,
                icon=icon,
            )
            if key is not None:
                app.buttons[key] = button
            return button
        except (AttributeError, TypeError, tk.TclError):
            pass
    palette = app.palette
    if kind == "primary":
        bg, fg = palette.accent, palette.on_accent
        active_bg, active_fg = palette.accent_hover, palette.on_accent
        border = palette.accent
    elif kind == "ghost":
        bg = _tok(palette, "canvas", palette.bg)
        fg = palette.accent_dark
        active_bg, active_fg = palette.accent_soft_light, palette.accent_dark
        border = bg
    else:
        bg = _tok(palette, "surface_hover", palette.surface)
        fg = palette.ink
        active_bg, active_fg = palette.accent_soft_light, palette.ink
        border = palette.border_strong
    button = tk.Button(
        parent,
        text=text,
        command=command,
        font=app.fonts["small_bold" if compact else "button"],
        relief="flat",
        borderwidth=0,
        highlightthickness=2,
        takefocus=True,
        cursor="hand2",
        bg=bg,
        fg=fg,
        activebackground=active_bg,
        activeforeground=active_fg,
        highlightbackground=border,
        highlightcolor=palette.focus,
        padx=9 if compact else 14,
        pady=5 if compact else 8,
        anchor="w",
        justify="left",
    )
    button.bind("<Return>", lambda _event, b=button: app._activate_button(b))
    button.bind("<KP_Enter>", lambda _event, b=button: app._activate_button(b))
    if key is not None:
        app.buttons[key] = button
    return button


def _category_slug(name: str) -> str:
    return name.lower().replace(" & ", "_and_").replace(" ", "_")


def _draw_dot(canvas: tk.Canvas, x: int, y: int, *, alert: bool, palette: Any) -> None:
    color = _tok(palette, "crisis", palette.alert) if alert else palette.accent
    canvas.create_oval(x - 3, y - 3, x + 3, y + 3, fill=color, outline="")


def _escalation_source(instrument_id: str) -> str:
    sources: list[str] = []
    for instrument in list_instruments():
        for link in getattr(instrument, "escalations", ()):
            if getattr(link, "target_id", "") == instrument_id and instrument.id != instrument_id:
                sources.append(instrument.short_name)
                break
    return ", ".join(sources[:2])


def _meta(instrument: Any) -> str:
    minutes = instrument.estimated_minutes
    minutes_text = str(int(minutes)) if float(minutes).is_integer() else f"{minutes:g}"
    meta = f"{instrument.item_count} items  ·  ~{minutes_text} min"
    source = _escalation_source(instrument.id)
    if source:
        meta += f"  ·  Escalates from {source}"
    return meta


def _pill(app: Any, parent: tk.Misc, text: str, *, bg: str, fg: str) -> tk.Label:
    return tk.Label(
        parent,
        text=text,
        font=app.fonts.get("pill", app.fonts["small_bold"]),
        fg=fg,
        bg=bg,
        padx=8,
        pady=2,
    )


def render_screeners(app: Any, page: tk.Frame) -> None:
    palette = app.palette
    border = _tok(palette, "border", palette.border)
    canvas_bg = _tok(palette, "canvas", palette.bg)
    accent_tint = _tok(palette, "accent_tint", palette.accent_soft_light)

    header = tk.Frame(page, bg=canvas_bg)
    header.pack(fill="x")
    _label(app, header, "SCREENERS", font="overline", fg=palette.accent, bg=canvas_bg).pack(fill="x")
    _label(app, header, "Choose a screener", font="display", bg=canvas_bg).pack(fill="x", pady=(4, 2))
    total = sum(len(items) for _name, items in categories())
    intro = _label(
        app,
        header,
        f"Browse {total} validated screeners by category or search. Stage 1 is a 13-domain "
        "cross-cutting check that can recommend screeners. The cross-cutting check is not a "
        "diagnosis, and screens stay separate.",
        fg=_tok(palette, "text_secondary", palette.muted),
        bg=canvas_bg,
    )
    intro.pack(fill="x")
    app._responsive_wrap(intro, page, margin=40)

    if app.has_partial_session():
        card, inner = _card(app, page, bg=accent_tint)
        card.pack(fill="x", pady=(14, 0))
        instrument = app.session.instrument
        _label(app, inner, "In progress", font="h3", bg=accent_tint).pack(fill="x")
        _label(
            app,
            inner,
            f"You have unfinished answers for {instrument.title if instrument else 'a screen'}.",
            fg=_tok(palette, "text_secondary", palette.muted),
            bg=accent_tint,
        ).pack(fill="x", pady=(2, 8))
        _button(
            app, inner, "Resume where you left off", app.resume_current_screen, key="resume_screen"
        ).pack(anchor="w")

    stage_card, stage_inner = _card(app, page)
    stage_card.pack(fill="x", pady=(16, 0))
    stage_head = tk.Frame(stage_inner, bg=palette.surface)
    stage_head.pack(fill="x")
    badge_canvas = tk.Canvas(stage_head, width=26, height=18, bg=palette.surface, highlightthickness=0)
    badge_canvas.pack(side="left")
    if _shared_draw_icon is not None:
        try:
            _shared_draw_icon(badge_canvas, "activity", 12, 9, size=14, color=palette.accent)
        except tk.TclError:
            pass
    else:
        _draw_dot(badge_canvas, 12, 9, alert=False, palette=palette)
    _label(
        app, stage_head, "STAGE 1  ·  ABOUT 3 MINUTES", font="overline", fg=palette.accent,
        bg=palette.surface,
    ).pack(side="left")
    _label(app, stage_inner, "Review of Mental Systems", font="card_title", bg=palette.surface).pack(
        fill="x", pady=(4, 4)
    )
    body = _label(
        app,
        stage_inner,
        "Two plain-language items for each of 13 domains: depression, anger, mania, anxiety, "
        "somatic symptoms, suicidal ideation, psychosis, sleep, memory, repetitive thoughts "
        "and behaviors, dissociation, personality functioning, and substance use. Elevated "
        "domains suggest which validated screeners may help.",
        fg=_tok(palette, "text_secondary", palette.muted),
        bg=palette.surface,
    )
    body.pack(fill="x")
    app._responsive_wrap(body, stage_inner, margin=50)
    row = tk.Frame(stage_inner, bg=palette.surface)
    row.pack(fill="x", pady=(12, 0))
    _button(app, row, "Start cross-cutting check", app.start_cross_cutting, key="open_cross_cutting").pack(side="left")
    _button(app, row, "Daily functioning check", app.start_whodas, kind="secondary", key="open_whodas").pack(
        side="left", padx=(8, 0)
    )
    _button(app, row, "Stressors", app.open_stressors, kind="secondary", key="open_stressors").pack(
        side="left", padx=(8, 0)
    )
    _button(app, row, "Cultural context", app.open_cultural, kind="secondary", key="open_cultural").pack(
        side="left", padx=(8, 0)
    )

    if app.cc_result is not None:
        summary = _card(app, page, bg=accent_tint)
        summary[0].pack(fill="x", pady=(12, 0))
        _label(app, summary[1], "Last Stage 1 result", font="h3", bg=accent_tint).pack(fill="x")
        elevated = len(app.cc_result.elevated_domains)
        rec = ", ".join(app.cc_result.recommended_screeners) or "none"
        _label(
            app,
            summary[1],
            f"{elevated} elevated domain(s). Recommended validated screeners: {rec}.",
            fg=_tok(palette, "text_secondary", palette.muted),
            bg=accent_tint,
        ).pack(fill="x", pady=(2, 8))
        _button(
            app, summary[1], "View Stage 1 result", app.show_cc_result, kind="secondary",
            key="view_cc_result",
        ).pack(anchor="w")

    _label(app, page, "VALIDATED SCREENERS", font="overline", fg=palette.accent, bg=canvas_bg).pack(
        fill="x", pady=(20, 4)
    )

    # --------------------------------------------------------------- search
    search_var = getattr(app, "screener_search_var", None)
    if search_var is None:
        search_var = tk.StringVar(master=app.root, value=getattr(app, "screener_query", ""))
        app.screener_search_var = search_var
    if hasattr(app, "_sync_screener_var"):
        app._sync_screener_var()
    search_shell = tk.Frame(
        page,
        bg=palette.surface,
        highlightthickness=1,
        highlightbackground=border,
        highlightcolor=_tok(palette, "border_strong", palette.border_strong),
    )
    search_shell.pack(fill="x", pady=(2, 8))
    search_row = tk.Frame(search_shell, bg=palette.surface)
    search_row.pack(fill="x", padx=10, pady=7)
    search_canvas = tk.Canvas(search_row, width=22, height=20, bg=palette.surface, highlightthickness=0)
    search_canvas.pack(side="left", padx=(0, 6))
    if _shared_draw_icon is not None:
        try:
            _shared_draw_icon(search_canvas, "search", 11, 10, size=15, color=palette.muted)
        except tk.TclError:
            pass
    search_entry = tk.Entry(
        search_row,
        textvariable=search_var,
        font=app.fonts["body"],
        bg=palette.surface,
        fg=_tok(palette, "text_primary", palette.ink),
        insertbackground=_tok(palette, "text_primary", palette.ink),
        relief="flat",
        highlightthickness=0,
        borderwidth=0,
    )
    search_entry.pack(side="left", fill="x", expand=True)
    app.screener_search_entry = search_entry
    note_keypress = getattr(app, "note_screener_keypress", None)
    if callable(note_keypress):
        search_entry.bind("<KeyPress>", note_keypress, add="+")
    _label(
        app,
        search_row,
        "Try: sleep, alcohol, panic, bipolar, PTSD",
        font="small",
        fg=_tok(palette, "text_muted", palette.muted),
        bg=palette.surface,
    ).pack(side="left", padx=(8, 0))

    # The variable owns one long-lived trace in the app; this view only renders
    # its current value, so repeated renders cannot stack duplicate callbacks.

    # ----------------------------------------------------------- categories
    pills = tk.Frame(page, bg=canvas_bg)
    pills.pack(fill="x", pady=(0, 6))
    category_options = ["All", *CATEGORY_ORDER]
    for index, category_name in enumerate(category_options):
        selected = (app.screener_category or "All") == category_name
        slug = _category_slug(category_name)
        _button(
            app,
            pills,
            category_name,
            lambda name=category_name: setattr(app, "screener_category", name) or app.render(),
            kind="primary" if selected else "secondary",
            key=f"category_{slug}",
            compact=True,
        ).grid(row=index // 6, column=index % 6, sticky="ew", padx=(0, 5), pady=(0, 5))
        pills.grid_columnconfigure(index % 6, weight=1, uniform="category_col")

    query = search_var.get().strip()
    matches = list(search_instruments(query))
    active_category = app.screener_category or "All"
    if query:
        active_category = "All"
    elif active_category != "All":
        matches = [item for item in matches if item.category == active_category]

    meta_row = tk.Frame(page, bg=canvas_bg)
    meta_row.pack(fill="x", pady=(2, 6))
    _label(
        app,
        meta_row,
        f"Showing {len(matches)} screener(s)"
        + (f"  ·  {active_category}" if active_category != "All" else "")
        + (f"  ·  matching “{query}”" if query else ""),
        font="small_bold",
        fg=palette.accent_dark,
        bg=canvas_bg,
    ).pack(side="left")

    # ---------------------------------------------------------- card grid
    grid = tk.Frame(page, bg=canvas_bg)
    grid.pack(fill="x")
    cards: list[tk.Frame] = []

    if not matches:
        empty_card, empty_inner = _card(app, page)
        empty_card.pack(fill="x", pady=(6, 10))
        _label(app, empty_inner, "No screeners match this search", font="h3").pack(fill="x")
        _label(
            app,
            empty_inner,
            "Try a symptom word such as “sleep”, “panic”, or “alcohol”.",
            fg=_tok(palette, "text_secondary", palette.muted),
        ).pack(fill="x", pady=(2, 0))

    for instrument in matches:
        card, inner = _card(app, grid)
        cards.append(card)
        top = tk.Frame(inner, bg=palette.surface)
        top.pack(fill="x")
        dot_canvas = tk.Canvas(top, width=14, height=14, bg=palette.surface, highlightthickness=0)
        dot_canvas.pack(side="left", padx=(0, 5))
        _draw_dot(dot_canvas, 7, 7, alert=instrument.brief_or_full == "Full", palette=palette)
        _label(
            app, top, instrument.category.upper(), font="overline",
            fg=_tok(palette, "text_muted", palette.muted), bg=palette.surface,
        ).pack(side="left")
        pill_bg = _tok(palette, "accent_tint", palette.accent_soft)
        _pill(
            app,
            top,
            instrument.brief_or_full,
            bg=pill_bg,
            fg=palette.accent_dark,
        ).pack(side="right")

        title_row = tk.Frame(inner, bg=palette.surface)
        title_row.pack(fill="x", pady=(7, 2))
        _label(app, title_row, instrument.short_name, font="h3", bg=palette.surface).pack(side="left")
        _label(
            app,
            title_row,
            f"  {instrument.title.replace(' (' + instrument.short_name + ')', '')}",
            font="body_bold",
            fg=_tok(palette, "text_secondary", palette.muted),
            bg=palette.surface,
        ).pack(side="left", fill="x", expand=True)

        desc = _label(
            app,
            inner,
            instrument.home_description,
            font="small",
            fg=_tok(palette, "text_secondary", palette.muted),
            bg=palette.surface,
            wraplength=300,
        )
        desc.pack(fill="x", pady=(2, 8))
        app._responsive_wrap(desc, inner, margin=60)

        footer = tk.Frame(inner, bg=palette.surface)
        footer.pack(fill="x")
        _label(
            app, footer, _meta(instrument), font="mono_small",
            fg=_tok(palette, "text_muted", palette.muted), bg=palette.surface,
        ).pack(side="left")
        _button(
            app,
            footer,
            f"Start {instrument.screen_name.lower()}",
            lambda instrument_id=instrument.id: app.start_screen(instrument_id),
            key=f"start_{instrument.id}",
            compact=True,
        ).pack(side="right", padx=(8, 0))

    def _reflow(width: int | None = None) -> None:
        if not cards:
            return
        try:
            actual = int(width if width is not None else grid.winfo_width())
        except (TypeError, ValueError, tk.TclError):
            actual = 1
        if actual <= 1:
            # Before the grid is mapped, estimate from the page canvas so cards
            # do not briefly stack in one tall column and then reflow.
            try:
                page_width = int(app.canvas.winfo_width()) - 80
            except (AttributeError, TypeError, ValueError, tk.TclError):
                page_width = 0
            actual = page_width if page_width > 1 else 880
        if actual >= 1060:

            cols = 3
        elif actual >= 680:
            cols = 2
        else:
            cols = 1
        for column in range(3):
            grid.grid_columnconfigure(column, weight=1 if column < cols else 0, uniform="screener_col")
        for index, card in enumerate(cards):
            card.grid(
                row=index // cols,
                column=index % cols,
                sticky="nsew",
                padx=(0, 8) if index % cols < cols - 1 else 0,
                pady=(0, 8),
            )

    last_layout = {"width": 0, "after": None}

    def _on_grid_configure(event: tk.Event) -> None:
        try:
            width = int(event.width)
        except (TypeError, ValueError):
            return
        if abs(width - last_layout["width"]) < 24:
            return
        last_layout["width"] = width
        _reflow(width)

    grid.bind("<Configure>", _on_grid_configure, add="+")
    _reflow()

    _button(app, page, "Back to overview", app.show_home, kind="ghost", key="back_to_home").pack(
        anchor="w", pady=(10, 0)
    )
