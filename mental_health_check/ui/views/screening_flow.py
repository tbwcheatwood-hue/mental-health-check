"""Screeners view, Stage 1 cross-cutting check, functioning and context forms."""

from __future__ import annotations

import tkinter as tk
from typing import Any, Callable

from ... import adaptive
from ...instruments import CATEGORY_ORDER, categories, search_instruments
from ..widgets.charts import draw_bar_chart, draw_radar_chart, draw_severity_gauge


def _label(app: Any, parent: tk.Misc, text: str, *, font: str = "body", fg: str | None = None, **kwargs: Any) -> tk.Label:
    bg = kwargs.pop("bg", None)
    if bg is None:
        try:
            bg = str(parent.cget("bg"))
        except tk.TclError:
            bg = app.palette.bg
    label = tk.Label(
        parent,
        text=text,
        font=app.fonts[font],
        fg=fg or app.palette.ink,
        bg=bg,
        anchor="w",
        justify="left",
        **kwargs,
    )
    return label


def _card(app: Any, parent: tk.Misc, padx: int = 18, pady: int = 16, bg: str | None = None) -> tuple[tk.Frame, tk.Frame]:
    palette = app.palette
    card_bg = bg or palette.surface
    outer = tk.Frame(
        parent,
        bg=card_bg,
        highlightthickness=1,
        highlightbackground=palette.border,
        highlightcolor=palette.border,
    )
    inner = tk.Frame(outer, bg=card_bg, padx=padx, pady=pady)
    inner.pack(fill="both", expand=True)
    return outer, inner


def _compact_button(
    app: Any,
    parent: tk.Misc,
    text: str,
    command: Callable[[], Any],
    *,
    kind: str = "primary",
    key: str | None = None,
    padx: int = 14,
    pady: int = 8,
) -> tk.Button:
    palette = app.palette
    if kind == "primary":
        bg, fg, active_bg, active_fg = palette.accent, palette.on_accent, palette.accent_hover, palette.on_accent
        border = palette.accent
    elif kind == "ghost":
        bg, fg, active_bg, active_fg = palette.bg, palette.accent_dark, palette.accent_soft_light, palette.accent_dark
        border = palette.bg
    else:
        bg, fg, active_bg, active_fg = palette.surface, palette.ink, palette.accent_soft_light, palette.ink
        border = palette.border_strong
    button = tk.Button(
        parent,
        text=text,
        command=command,
        font=app.fonts["button"],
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
        padx=padx,
        pady=pady,
        anchor="w",
        justify="left",
    )
    button.bind("<Return>", lambda _event, b=button: app._activate_button(b))
    button.bind("<KP_Enter>", lambda _event, b=button: app._activate_button(b))
    setattr(button, "_calm_kind", kind)
    if key is not None:
        app.buttons[key] = button
    return button


def render_screeners(app: Any, page: tk.Frame) -> None:
    palette = app.palette
    _label(app, page, "SCREENERS", font="overline", fg=palette.accent).pack(fill="x")
    _label(app, page, "Choose a screener", font="display").pack(fill="x", pady=(6, 4))
    intro = _label(
        app,
        page,
        f"Browse {sum(len(items) for _name, items in categories())} validated screeners by category or search. "
        "Stage 1 is a 13-domain cross-cutting check that can recommend screeners. "
        "The cross-cutting check is not a diagnosis, and screens stay separate.",
        fg=palette.muted,
    )
    intro.pack(fill="x")
    app._responsive_wrap(intro, page, margin=40)

    if app.has_partial_session():
        card, inner = _card(app, page, bg=palette.accent_soft_light)
        card.pack(fill="x", pady=(14, 0))
        instrument = app.session.instrument
        _label(app, inner, "In progress", font="h3").pack(fill="x")
        _label(
            app,
            inner,
            f"You have unfinished answers for {instrument.title if instrument else 'a screen'}.",
            fg=palette.muted,
        ).pack(fill="x", pady=(2, 8))
        _compact_button(app, inner, "Resume where you left off", app.resume_current_screen, key="resume_screen").pack(anchor="w")

    outer, inner = _card(app, page)
    outer.pack(fill="x", pady=(16, 0))
    _label(app, inner, "STAGE 1 · ABOUT 3 MINUTES", font="overline", fg=palette.accent).pack(fill="x")
    _label(app, inner, "Review of Mental Systems", font="card_title").pack(fill="x", pady=(4, 4))
    body = _label(
        app,
        inner,
        "Two plain-language items for each of 13 domains: depression, anger, mania, anxiety, "
        "somatic symptoms, suicidal ideation, psychosis, sleep, memory, repetitive thoughts "
        "and behaviors, dissociation, personality functioning, and substance use. Elevated "
        "domains suggest which validated screeners may help.",
        fg=palette.muted,
    )
    body.pack(fill="x")
    row = tk.Frame(inner, bg=palette.surface)
    row.pack(fill="x", pady=(12, 0))
    _compact_button(app, row, "Start cross-cutting check", app.start_cross_cutting, key="open_cross_cutting").pack(side="left")
    _compact_button(app, row, "Daily functioning check", app.start_whodas, kind="secondary", key="open_whodas").pack(side="left", padx=(8, 0))
    _compact_button(app, row, "Stressors", app.open_stressors, kind="secondary", key="open_stressors").pack(side="left", padx=(8, 0))
    _compact_button(app, row, "Cultural context", app.open_cultural, kind="secondary", key="open_cultural").pack(side="left", padx=(8, 0))

    if app.cc_result is not None:
        summary = _card(app, page, bg=palette.accent_soft_light)
        summary[0].pack(fill="x", pady=(12, 0))
        _label(app, summary[1], "Last Stage 1 result", font="h3").pack(fill="x")
        elevated = len(app.cc_result.elevated_domains)
        rec = ", ".join(app.cc_result.recommended_screeners) or "none"
        _label(
            app,
            summary[1],
            f"{elevated} elevated domain(s). Recommended validated screeners: {rec}.",
            fg=palette.muted,
        ).pack(fill="x", pady=(2, 8))
        _compact_button(app, summary[1], "View Stage 1 result", app.show_cc_result, kind="secondary", key="view_cc_result").pack(anchor="w")

    _label(app, page, "VALIDATED SCREENERS", font="overline", fg=palette.accent).pack(fill="x", pady=(20, 4))

    search_var = tk.StringVar(master=app.root, value=getattr(app, "screener_query", ""))
    app.screener_search_var = search_var
    search_row = tk.Frame(page, bg=palette.bg)
    search_row.pack(fill="x", pady=(2, 8))
    _label(app, search_row, "Search", font="small_bold", fg=palette.muted).pack(side="left", padx=(0, 8))
    search_entry = tk.Entry(
        search_row,
        textvariable=search_var,
        font=app.fonts["body"],
        bg=palette.surface,
        fg=palette.ink,
        insertbackground=palette.ink,
        relief="flat",
        highlightthickness=2,
        highlightbackground=palette.border,
        highlightcolor=palette.focus,
    )
    search_entry.pack(side="left", fill="x", expand=True)
    app.screener_search_entry = search_entry
    _label(
        app,
        search_row,
        "Try: sleep, alcohol, panic, bipolar, PTSD",
        font="small",
        fg=palette.muted,
    ).pack(side="left", padx=(8, 0))

    def on_search(*_args: Any) -> None:
        app.screener_query = search_var.get()
        app.screener_category = app.screener_category or "All"
        app.screen = "screeners"
        app._pending_focus = "screener_search"
        app.render()

    search_var.trace_add("write", on_search)

    pills = tk.Frame(page, bg=palette.bg)
    pills.pack(fill="x", pady=(0, 6))
    category_options = ["All", *CATEGORY_ORDER]
    for index, category_name in enumerate(category_options):
        selected = (app.screener_category or "All") == category_name
        slug = category_name.lower().replace(" & ", "_and_").replace(" ", "_")
        _compact_button(
            app,
            pills,
            category_name,
            lambda name=category_name: setattr(app, "screener_category", name) or app.render(),
            kind="primary" if selected else "secondary",
            key=f"category_{slug}",
            padx=9,
            pady=5,
        ).grid(row=index // 5, column=index % 5, sticky="ew", padx=(0, 6), pady=(0, 6))
        pills.grid_columnconfigure(index % 5, weight=1, uniform="category_col")

    query = search_var.get().strip()
    matches = list(search_instruments(query))
    active_category = app.screener_category or "All"
    if query:
        active_category = "All"
    elif active_category != "All":
        matches = [item for item in matches if item.category == active_category]

    _label(
        app,
        page,
        f"Showing {len(matches)} screener(s)"
        + (f" · {active_category}" if active_category != "All" else "")
        + (f" · matching “{query}”" if query else ""),
        font="small_bold",
        fg=palette.accent_dark,
    ).pack(fill="x", pady=(2, 4))

    if not matches:
        empty = _label(
            app,
            page,
            "No screeners match this search. Try a symptom word such as “sleep”, “panic”, or “alcohol”.",
            fg=palette.muted,
        )
        empty.pack(fill="x", pady=(6, 10))
    for instrument in matches:
        card, inner = _card(app, page, padx=14, pady=10)
        card.pack(fill="x", pady=(0, 8))
        minutes = instrument.estimated_minutes
        minutes_text = str(int(minutes)) if float(minutes).is_integer() else f"{minutes:g}"
        row = tk.Frame(inner, bg=palette.surface)
        row.pack(fill="x")
        info = tk.Label(
            row,
            text=(
                f"{instrument.title}  ·  {instrument.item_count} questions · "
                f"~{minutes_text} min · {instrument.brief_or_full}\n"
                f"{instrument.category} · {instrument.short_name} — {instrument.home_description}"
            ),
            font=app.fonts["small"],
            fg=palette.ink,
            bg=palette.surface,
            anchor="w",
            justify="left",
            wraplength=560,
        )
        setattr(info, "_mh_wrap_bound", True)
        info.pack(side="left", fill="x", expand=True)
        _compact_button(
            app,
            row,
            f"Start {instrument.screen_name.lower()}",
            lambda instrument_id=instrument.id: app.start_screen(instrument_id),
            key=f"start_{instrument.id}",
            padx=10,
            pady=6,
        ).pack(side="right", padx=(8, 0))

    _compact_button(app, page, "Back to overview", app.show_home, kind="ghost", key="back_to_home").pack(anchor="w", pady=(10, 0))


def _render_scale_items(
    app: Any,
    page: tk.Frame,
    *,
    items: list[tuple[str, str, str]],
    domain_names: dict[str, str],
    scale: tuple[str, ...],
    variables: dict[str, tk.IntVar],
    buttons: dict[str, list[tuple[tk.Radiobutton, int]]],
    on_change: Callable[[str, int], None],
    initial: dict[str, int | None] | None = None,
) -> None:
    palette = app.palette
    current_domain = None
    inner = None
    for domain_id, item_id, text in items:
        if domain_id != current_domain:
            current_domain = domain_id
            card, inner = _card(app, page)
            card.pack(fill="x", pady=(10, 0))
            _label(app, inner, domain_names.get(domain_id, domain_id), font="h3").pack(fill="x", pady=(0, 6))
        assert inner is not None
        row = tk.Frame(inner, bg=palette.surface)
        row.pack(fill="x", pady=(0, 8))
        qlabel = tk.Label(
            row,
            text=text,
            font=app.fonts["body"],
            fg=palette.ink,
            bg=palette.surface,
            anchor="w",
            justify="left",
            wraplength=560,
        )
        qlabel.pack(fill="x", pady=(0, 4))
        app._responsive_wrap(qlabel, page, margin=120)
        current = None if initial is None else initial.get(item_id)
        var = tk.IntVar(master=app.root, value=-1 if current is None else int(current))
        variables[item_id] = var
        choices = tk.Frame(row, bg=palette.surface)
        choices.pack(fill="x")
        entries: list[tuple[tk.Radiobutton, int]] = []
        for col in range(len(scale)):
            choices.grid_columnconfigure(col, weight=1, uniform="scale_col")
        for index, label in enumerate(scale):
            radio = tk.Radiobutton(
                choices,
                text=f"{index} {label}",
                variable=var,
                value=index,
                command=lambda iid=item_id, v=index: on_change(iid, v),
                indicatoron=False,
                anchor="w",
                justify="left",
                takefocus=True,
                cursor="hand2",
                font=app.fonts["small"],
                fg=palette.ink,
                bg=palette.surface_alt,
                activebackground=palette.accent_soft_selected,
                activeforeground=palette.ink,
                selectcolor=palette.accent_soft_selected,
                offrelief="flat",
                relief="flat",
                overrelief="flat",
                borderwidth=0,
                highlightthickness=2,
                highlightbackground=palette.border,
                highlightcolor=palette.focus,
                padx=6,
                pady=6,
            )
            radio.grid(row=0, column=index, sticky="ew", padx=(0, 4) if index < len(scale) - 1 else 0)
            entries.append((radio, index))
        buttons[item_id] = entries

        def make_key_handler(iid: str, idx: int) -> Callable[[tk.Event], str]:
            def handle(event: tk.Event) -> str:
                char = str(getattr(event, "char", "") or "")
                keysym = str(getattr(event, "keysym", "") or "")
                token = char if char.isdigit() else keysym
                if token.isdigit():
                    target_index = int(token)
                    if not 0 <= target_index < len(scale):
                        return ""
                elif keysym in ("Left", "Up"):
                    target_index = (idx - 1) % len(scale)
                elif keysym in ("Right", "Down"):
                    target_index = (idx + 1) % len(scale)
                else:
                    return ""
                group = buttons.get(iid, [])
                if not 0 <= target_index < len(group):
                    return ""
                target_radio, target_value = group[target_index]
                try:
                    variables[iid].set(target_value)
                except tk.TclError:
                    pass
                on_change(iid, target_value)
                try:
                    if target_radio.winfo_exists():
                        target_radio.focus_set()
                except tk.TclError:
                    pass
                return "break"
            return handle

        for option_index, (radio, _value) in enumerate(entries):
            handler = make_key_handler(item_id, option_index)
            for sequence in (
                "<Left>", "<Right>", "<Up>", "<Down>",
                "<Key-0>", "<Key-1>", "<Key-2>", "<Key-3>", "<Key-4>",
            ):
                radio.bind(sequence, handler)


def render_cross_cutting(app: Any, page: tk.Frame) -> None:
    palette = app.palette
    _label(app, page, "STAGE 1 · CROSS-CUTTING CHECK", font="overline", fg=palette.accent).pack(fill="x")
    _label(app, page, "Review of Mental Systems", font="page_title").pack(fill="x", pady=(4, 2))
    meta = adaptive.load_assessment_data()["meta"]
    intro = _label(app, page, str(meta["timeframe"]), fg=palette.muted)
    intro.pack(fill="x", pady=(0, 8))
    app._responsive_wrap(intro, page, margin=40)
    notice = _label(
        app,
        page,
        "This is a structured self-check, not a diagnostic interview. Answer every item. "
        "A skipped item is never counted as zero.",
        font="small",
        fg=palette.muted,
    )
    notice.pack(fill="x")
    app._responsive_wrap(notice, page, margin=40)

    domain_names = {str(item["id"]): str(item["name"]) for item in adaptive.cross_cutting_domains()}
    app.cross_vars = {}
    app.cross_buttons = {}
    _render_scale_items(
        app,
        page,
        items=list(adaptive.cross_cutting_items()),
        domain_names=domain_names,
        scale=adaptive.cross_cutting_scale(),
        variables=app.cross_vars,
        buttons=app.cross_buttons,
        on_change=app.set_cross_answer,
        initial=app.cc_state,
    )
    hint = tk.Label(
        page,
        textvariable=app.cc_hint_text,
        font=app.fonts["small_bold"],
        fg=palette.muted,
        bg=palette.bg,
        anchor="w",
        justify="left",
    )
    hint.pack(fill="x", pady=(12, 6))
    app._responsive_wrap(hint, page, margin=40)
    actions = tk.Frame(page, bg=palette.bg)
    actions.pack(fill="x", pady=(4, 0))
    _compact_button(app, actions, "Back to screeners", app.open_screeners, kind="secondary", key="back_to_screeners").pack(side="left")
    app.cc_submit_button = _compact_button(
        app, actions, "Show Stage 1 result", app.submit_cross_cutting, key="cc_submit"
    )
    app.cc_submit_button.pack(side="right")
    app.update_cc_submit_state()


def render_cross_cutting_result(app: Any, page: tk.Frame) -> None:
    palette = app.palette
    result = app.cc_result
    if result is None:
        _label(app, page, "STAGE 1", font="overline", fg=palette.accent).pack(fill="x")
        _label(app, page, "No Stage 1 result yet.", font="body_bold").pack(fill="x", pady=(6, 4))
        _label(
            app,
            page,
            "Complete the cross-cutting check to see a profile. A skipped answer is never counted as zero.",
            fg=palette.muted,
        ).pack(fill="x", pady=(0, 10))
        _compact_button(app, page, "Back to screeners", app.open_screeners, key="back_to_screeners").pack(anchor="w")
        return
    _label(app, page, "STAGE 1 RESULT · 13 DOMAINS", font="overline", fg=palette.accent).pack(fill="x")
    _label(app, page, "Cross-cutting profile", font="page_title").pack(fill="x", pady=(4, 4))
    elevated = len(result.elevated_domains)
    summary = (
        f"{elevated} of {len(result.domains)} domains are elevated. "
        "Elevated domains are screening signals, not a diagnosis."
    )
    _label(app, page, summary, font="body_bold").pack(fill="x", pady=(0, 4))
    if result.acute_risk:
        _label(
            app,
            page,
            "Suicidal ideation or an acute safety item was endorsed. Use the crisis banner "
            "and the safety plan now. Do not wait for a score.",
            font="body_bold",
            fg=palette.alert,
        ).pack(fill="x", pady=(0, 6))

    rows = [
        {
            "label": item.name,
            "short_label": item.name.split()[0],
            "value": item.score,
            "max_value": item.max_score,
            "elevated": item.elevated,
        }
        for item in result.domains
    ]
    chart_frame = tk.Frame(page, bg=palette.surface, highlightthickness=1, highlightbackground=palette.border)
    chart_frame.pack(fill="x", pady=(10, 0))
    chart = tk.Canvas(chart_frame, bg=palette.surface, highlightthickness=0, height=len(rows) * 30 + 20)
    chart.pack(fill="x", padx=10, pady=10)
    draw_bar_chart(chart, rows, palette, width=560, max_value=8)
    app.cc_chart = chart

    legend = _label(
        app,
        page,
        "Bar color shows elevated domains. Each score is the sum of its two items, "
        "each scored 0 to 4.",
        font="small",
        fg=palette.muted,
    )
    legend.pack(fill="x", pady=(4, 0))
    app._responsive_wrap(legend, page, margin=40)

    routing = _card(app, page, bg=palette.accent_soft_light)
    routing[0].pack(fill="x", pady=(14, 0))
    inner = routing[1]
    _label(app, inner, "Recommended next screeners", font="h3").pack(fill="x")
    if result.recommended_screeners:
        _label(
            app,
            inner,
            "Stage 1 suggests: " + ", ".join(result.recommended_screeners) + ".",
            fg=palette.muted,
        ).pack(fill="x", pady=(2, 8))
        row = tk.Frame(inner, bg=palette.accent_soft_light)
        row.pack(fill="x")
        for screener_id in result.recommended_screeners:
            _compact_button(
                app,
                row,
                f"Start {screener_id.upper()}",
                lambda sid=screener_id: app.start_screen(sid),
                key=f"start_recommended_{screener_id}",
            ).pack(side="left", padx=(0, 8))
    else:
        _label(
            app,
            inner,
            "No validated screener in this build matches the elevated domains. "
            "Discuss them with a qualified clinician or use the DSM-5-TR Diagnostics "
            "reference for evaluation prep.",
            fg=palette.muted,
        ).pack(fill="x", pady=(2, 0))
    if result.routing_notes:
        notes = _label(app, inner, " ".join(result.routing_notes), font="small", fg=palette.muted)
        notes.pack(fill="x", pady=(6, 0))
        app._responsive_wrap(notes, page, margin=80)

    details = _card(app, page)
    details[0].pack(fill="x", pady=(12, 0))
    inner = details[1]
    _label(app, inner, "Domain details", font="h3").pack(fill="x", pady=(0, 6))
    for item in result.domains:
        line = tk.Frame(inner, bg=palette.surface)
        line.pack(fill="x", pady=2)
        _label(app, line, item.name, font="body_bold").pack(side="left")
        state = "Elevated" if item.elevated else "Within range"
        _label(app, line, f"{item.score}/{item.max_score} · {state}", font="small", fg=palette.muted).pack(side="right")
        if item.elevated and item.notice:
            note = _label(app, inner, item.notice, font="small", fg=palette.muted)
            note.pack(fill="x", padx=(12, 0))
            app._responsive_wrap(note, page, margin=90)

    actions = tk.Frame(page, bg=palette.bg)
    actions.pack(fill="x", pady=(14, 0))
    _compact_button(app, actions, "Back to screeners", app.open_screeners, kind="secondary", key="back_to_screeners").pack(side="left")
    _compact_button(app, actions, "Retake Stage 1", app.start_cross_cutting, kind="secondary", key="retake_cc").pack(side="left", padx=(8, 0))
    _compact_button(app, actions, "Open DSM-5-TR Diagnostics", lambda: app.navigate("workbench"), kind="ghost", key="open_workbench").pack(side="left", padx=(8, 0))


def render_whodas(app: Any, page: tk.Frame) -> None:
    palette = app.palette
    data = adaptive.load_assessment_data()["whodas"]
    _label(app, page, "FUNCTIONAL IMPACT", font="overline", fg=palette.accent).pack(fill="x")
    _label(app, page, "Daily functioning check", font="page_title").pack(fill="x", pady=(4, 2))
    intro = _label(app, page, str(data["timeframe"]), fg=palette.muted)
    intro.pack(fill="x")
    app._responsive_wrap(intro, page, margin=40)
    notice = _label(app, page, str(data["notice"]), font="small", fg=palette.muted)
    notice.pack(fill="x", pady=(2, 0))
    app._responsive_wrap(notice, page, margin=40)
    domain_names = {str(item["id"]): str(item["name"]) for item in adaptive.whodas_domains()}
    app.whodas_vars = {}
    app.whodas_buttons = {}
    _render_scale_items(
        app,
        page,
        items=list(adaptive.whodas_items()),
        domain_names=domain_names,
        scale=adaptive.whodas_scale(),
        variables=app.whodas_vars,
        buttons=app.whodas_buttons,
        on_change=app.set_whodas_answer,
        initial=app.whodas_state,
    )
    hint = tk.Label(
        page,
        textvariable=app.whodas_hint_text,
        font=app.fonts["small_bold"],
        fg=palette.muted,
        bg=palette.bg,
        anchor="w",
        justify="left",
    )
    hint.pack(fill="x", pady=(12, 6))
    actions = tk.Frame(page, bg=palette.bg)
    actions.pack(fill="x")
    _compact_button(app, actions, "Back to screeners", app.open_screeners, kind="secondary", key="back_to_screeners").pack(side="left")
    app.whodas_submit_button = _compact_button(app, actions, "Show functioning result", app.submit_whodas, key="whodas_submit")
    app.whodas_submit_button.pack(side="right")
    app.update_whodas_submit_state()


def render_whodas_result(app: Any, page: tk.Frame) -> None:
    palette = app.palette
    result = app.whodas_result
    if result is None:
        _label(app, page, "FUNCTIONAL IMPACT", font="overline", fg=palette.accent).pack(fill="x")
        _label(app, page, "No functioning result yet.", font="body_bold").pack(fill="x", pady=(6, 4))
        _label(
            app,
            page,
            "Complete the daily functioning check to see a result. A skipped answer is never counted as zero.",
            fg=palette.muted,
        ).pack(fill="x", pady=(0, 10))
        _compact_button(app, page, "Back to screeners", app.open_screeners, key="back_to_screeners").pack(anchor="w")
        return
    _label(app, page, "FUNCTIONAL IMPACT RESULT", font="overline", fg=palette.accent).pack(fill="x")
    _label(app, page, "Daily functioning profile", font="page_title").pack(fill="x", pady=(4, 4))
    summary = (
        f"Functional impact score: {result.score_100} out of 100. "
        f"The screening-style impairment threshold is {result.threshold} out of 100. "
        + ("The result is in the impaired range." if result.impaired else "The result is below the impairment threshold.")
    )
    _label(app, page, summary, font="body_bold").pack(fill="x")
    _label(
        app,
        page,
        "This separates symptom presence from daily disability. It is a screening-style "
        "summary, not the official WHODAS 2.0 instrument or scoring, and not a diagnosis.",
        font="small",
        fg=palette.muted,
    ).pack(fill="x", pady=(2, 8))
    canvas = tk.Canvas(page, bg=palette.surface, highlightthickness=1, highlightbackground=palette.border, height=100)
    canvas.pack(fill="x", pady=(4, 10))
    draw_severity_gauge(canvas, score=result.score_100, max_score=100, threshold=result.threshold, palette=palette)
    app.whodas_gauge = canvas

    names = {str(item["id"]): str(item["name"]) for item in adaptive.whodas_domains()}
    rows = [
        {"label": names.get(domain_id, domain_id), "value": value, "max_value": 100, "elevated": value >= result.threshold}
        for domain_id, value in result.domain_scores.items()
    ]
    chart = tk.Canvas(page, bg=palette.surface, highlightthickness=1, highlightbackground=palette.border)
    chart.pack(fill="x")
    draw_bar_chart(chart, rows, palette, width=540, max_value=100)
    app.whodas_chart = chart

    actions = tk.Frame(page, bg=palette.bg)
    actions.pack(fill="x", pady=(14, 0))
    _compact_button(app, actions, "Back to screeners", app.open_screeners, kind="secondary", key="back_to_screeners").pack(side="left")
    _compact_button(app, actions, "Add stressors and context", app.open_stressors, kind="secondary", key="open_stressors").pack(side="left", padx=(8, 0))
    _compact_button(app, actions, "Retake functioning check", app.start_whodas, kind="secondary", key="retake_whodas").pack(side="left", padx=(8, 0))


def render_stressors(app: Any, page: tk.Frame) -> None:
    palette = app.palette
    _label(app, page, "CONTEXT", font="overline", fg=palette.accent).pack(fill="x")
    _label(app, page, "Psychosocial stressors and notes", font="page_title").pack(fill="x", pady=(4, 2))
    intro = _label(
        app,
        page,
        "Optional. Tags align with Z-code context categories and are used only for "
        "trends and the clinician summary. They stay in memory in ephemeral mode.",
        fg=palette.muted,
    )
    intro.pack(fill="x", pady=(0, 8))
    app._responsive_wrap(intro, page, margin=40)

    card, inner = _card(app, page)
    card.pack(fill="x", pady=(4, 0))
    app.stressor_vars = {}
    for item in adaptive.stressor_tags():
        tag = str(item["id"])
        var = tk.BooleanVar(master=app.root, value=tag in app.stressor_tags)
        app.stressor_vars[tag] = var
        tk.Checkbutton(
            inner,
            text=f"{item['name']} ({item['z_code']})",
            variable=var,
            font=app.fonts["body"],
            fg=palette.ink,
            bg=palette.surface,
            activebackground=palette.surface,
            activeforeground=palette.ink,
            selectcolor=palette.surface_alt,
            anchor="w",
            highlightthickness=1,
            highlightbackground=palette.surface,
            highlightcolor=palette.focus,
            padx=6,
            pady=4,
        ).pack(fill="x", anchor="w")

    card, inner = _card(app, page)
    card.pack(fill="x", pady=(10, 0))
    _label(app, inner, "Optional notes", font="h3").pack(fill="x", pady=(0, 4))
    _label(app, inner, "Notes about this period", font="small", fg=palette.muted).pack(fill="x")
    app.session_notes_var = tk.StringVar(master=app.root, value=app.session_notes)
    tk.Entry(
        inner,
        textvariable=app.session_notes_var,
        font=app.fonts["body"],
        bg=palette.surface_alt,
        fg=palette.ink,
        insertbackground=palette.ink,
        relief="flat",
        highlightthickness=2,
        highlightbackground=palette.border,
        highlightcolor=palette.focus,
    ).pack(fill="x", pady=(4, 8))
    _label(app, inner, "Medication or routine note (optional; no advice is given)", font="small", fg=palette.muted).pack(fill="x")
    app.med_note_var = tk.StringVar(master=app.root, value=app.med_note)
    tk.Entry(
        inner,
        textvariable=app.med_note_var,
        font=app.fonts["body"],
        bg=palette.surface_alt,
        fg=palette.ink,
        insertbackground=palette.ink,
        relief="flat",
        highlightthickness=2,
        highlightbackground=palette.border,
        highlightcolor=palette.focus,
    ).pack(fill="x", pady=(4, 0))

    msg = tk.Label(inner, textvariable=app.context_status_text, font=app.fonts["small_bold"], fg=palette.accent_dark, bg=palette.surface, anchor="w", justify="left")
    msg.pack(fill="x", pady=(8, 0))

    actions = tk.Frame(page, bg=palette.bg)
    actions.pack(fill="x", pady=(14, 0))
    _compact_button(app, actions, "Back to screeners", app.open_screeners, kind="secondary", key="back_to_screeners").pack(side="left")
    _compact_button(app, actions, "Save context for this session", app.save_context_click, key="save_context").pack(side="right")


def render_cultural(app: Any, page: tk.Frame) -> None:
    palette = app.palette
    _label(app, page, "CONTEXT", font="overline", fg=palette.accent).pack(fill="x")
    _label(app, page, "Cultural context", font="page_title").pack(fill="x", pady=(4, 2))
    intro = _label(
        app,
        page,
        "Optional prompts inspired by the Cultural Formulation Interview. You decide what "
        "to write. Nothing is interpreted by AI, and entries stay in memory unless you "
        "opt in to the encrypted vault.",
        fg=palette.muted,
    )
    intro.pack(fill="x", pady=(0, 8))
    app._responsive_wrap(intro, page, margin=40)

    card, inner = _card(app, page)
    card.pack(fill="x", pady=(4, 0))
    app.cultural_vars = {}
    for prompt in adaptive.cultural_prompts():
        pid = str(prompt["id"])
        _label(app, inner, str(prompt["label"]), font="body_bold").pack(fill="x", pady=(0, 2))
        var = tk.StringVar(master=app.root, value=app.cultural_responses.get(pid, ""))
        app.cultural_vars[pid] = var
        tk.Entry(
            inner,
            textvariable=var,
            font=app.fonts["body"],
            bg=palette.surface_alt,
            fg=palette.ink,
            insertbackground=palette.ink,
            relief="flat",
            highlightthickness=2,
            highlightbackground=palette.border,
            highlightcolor=palette.focus,
        ).pack(fill="x", pady=(0, 10))
        hint = _label(app, inner, str(prompt.get("placeholder") or ""), font="small", fg=palette.muted)
        hint.pack(fill="x", pady=(0, 8))
    tk.Label(inner, textvariable=app.context_status_text, font=app.fonts["small_bold"], fg=palette.accent_dark, bg=palette.surface, anchor="w").pack(fill="x", pady=(4, 0))

    actions = tk.Frame(page, bg=palette.bg)
    actions.pack(fill="x", pady=(14, 0))
    _compact_button(app, actions, "Back to screeners", app.open_screeners, kind="secondary", key="back_to_screeners").pack(side="left")
    _compact_button(app, actions, "Save cultural context", app.save_cultural_click, key="save_cultural").pack(side="right")
