"""DSM-5-TR Diagnostics workbench: split-pane reference and evaluation prep."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from ... import dsm
from ..widgets.cards import make_badge, make_pill
from ..widgets.chips import criterion_chip_colors, status_label

try:
    from ..widgets import controls as _controls
except ImportError:  # pragma: no cover
    _controls = None

try:
    from ..icons import draw_icon as _shared_draw_icon
except ImportError:  # pragma: no cover
    _shared_draw_icon = None


def _tok(palette: Any, name: str, fallback: str) -> str:
    value = getattr(palette, name, None)
    return str(value) if value else fallback


def _toast(app: Any, message: str) -> None:
    for attr in ("show_toast", "push_toast", "toast"):
        method = getattr(app, attr, None)
        if callable(method):
            try:
                method(message)
                return
            except (TypeError, tk.TclError):
                pass
    if _controls is not None:
        try:
            _controls.show_toast(app, message)
            return
        except (AttributeError, TypeError, tk.TclError):
            pass


def _draw_icon_widget(canvas: tk.Canvas, name: str, x: int, y: int, size: int, color: str) -> None:
    if _shared_draw_icon is not None:
        try:
            _shared_draw_icon(canvas, name, x, y, size=size, color=color)
            return
        except tk.TclError:
            pass
    canvas.create_oval(x - 2, y - 2, x + 2, y + 2, fill=color, outline="")

TABS = (
    ("criteria", "Criteria Checklist"),
    ("specifiers", "Subtypes & Specifiers"),
    ("differential", "Differential"),
    ("context", "Context & Risk"),
    ("pdf", "Local PDF Ref"),
)
FLAG_CHIPS = (
    ("has_screener", "Has Screener Match"),
    ("flagged", "Flagged"),
    ("z_codes", "Z-Codes"),
    ("section_iii", "Section III"),
)
MODIFIER_OPTIONS = (
    ("none", "No diagnostic status modifier"),
    ("provisional", "Provisional (pending history or criteria)"),
    ("other_specified", "Other specified (record a reason)"),
    ("unspecified", "Unspecified"),
)


def _lbl(app: Any, parent: tk.Misc, text: str, *, font: str = "body", fg: str | None = None, bg: str | None = None, **kwargs: Any) -> tk.Label:
    palette = app.palette
    if bg is None:
        try:
            bg = str(parent.cget("bg"))
        except tk.TclError:
            bg = palette.surface
    return tk.Label(
        parent,
        text=text,
        font=app.fonts.get(font, app.fonts["small"]),
        fg=fg or palette.ink,
        bg=bg,
        anchor="w",
        justify="left",
        **kwargs,
    )


def _btn(app: Any, parent: tk.Misc, text: str, command: Any, *, key: str | None = None, kind: str = "secondary") -> Any:
    if _controls is not None:
        try:
            button = _controls.make_button(parent, app, text, command, kind=kind, key=key, compact=True)
            if key:
                app.buttons[key] = button
            return button
        except (AttributeError, TypeError, tk.TclError):
            pass
    palette = app.palette
    if kind == "primary":
        bg, fg, abg, afg = palette.accent, palette.on_accent, palette.accent_hover, palette.on_accent
        border = palette.accent
    elif kind == "ghost":
        bg, fg = _tok(palette, "canvas", palette.bg), palette.accent_dark
        abg, afg = palette.accent_soft_light, palette.accent_dark
        border = bg
    else:
        bg, fg = _tok(palette, "surface_hover", palette.surface), palette.ink
        abg, afg = palette.accent_soft_light, palette.ink
        border = _tok(palette, "border_strong", palette.border_strong)
    button = tk.Button(
        parent,
        text=text,
        command=command,
        font=app.fonts["small_bold"],
        relief="flat",
        borderwidth=0,
        highlightthickness=2,
        takefocus=True,
        cursor="hand2",
        bg=bg,
        fg=fg,
        activebackground=abg,
        activeforeground=afg,
        highlightbackground=border,
        highlightcolor=palette.focus,
        padx=9,
        pady=6,
        anchor="w",
        justify="left",
    )
    button.bind("<Return>", lambda _event, b=button: app._activate_button(b))
    button.bind("<KP_Enter>", lambda _event, b=button: app._activate_button(b))
    if key:
        app.buttons[key] = button
    return button


def render(app: Any, page: tk.Frame) -> None:
    palette = app.palette
    canvas_bg = _tok(palette, "canvas", palette.bg)
    border = _tok(palette, "border", palette.border)
    surface_alt = _tok(palette, "surface_alt", palette.surface_alt)
    top = tk.Frame(page, bg=canvas_bg)
    top.pack(fill="x")
    title_box = tk.Frame(top, bg=canvas_bg)
    title_box.pack(side="left", fill="x", expand=True)
    _lbl(app, title_box, "DSM-5-TR DIAGNOSTICS  ·  STRUCTURED CLINICAL REFERENCE & EVALUATION PREP", font="overline", fg=palette.accent, bg=canvas_bg).pack(fill="x")
    _lbl(app, title_box, "Diagnostics Workbench", font="page_title", bg=canvas_bg).pack(fill="x", pady=(3, 2))
    collapse_label = "Show chapters" if getattr(app, "_dsm_sidebar_collapsed", False) else "Hide chapters"
    _btn(app, top, collapse_label, lambda: _toggle_sidebar(app), key="dsm_toggle_sidebar", kind="ghost").pack(side="right", anchor="ne", padx=(8, 0))
    notice = _lbl(
        app,
        page,
        "Clinical Judgment Required: DSM-5-TR criteria guide assessment; they are not a "
        "mechanical checklist. This tool does not issue a medical diagnosis. Differential "
        "diagnosis requires clinical training and full history. Schemas are original "
        "summaries, not copied manual text.",
        font="small",
        fg=_tok(palette, "text_secondary", palette.muted),
        bg=canvas_bg,
        wraplength=760,
    )
    notice.pack(fill="x", pady=(0, 8))
    app._responsive_wrap(notice, page, margin=40)

    split = tk.Frame(page, bg=canvas_bg)
    split.pack(fill="both", expand=True)
    split.grid_columnconfigure(2, weight=1)
    split.grid_rowconfigure(0, weight=1)

    collapsed = bool(getattr(app, "_dsm_sidebar_collapsed", False))
    left = tk.Frame(split, bg=surface_alt, width=300, padx=12, pady=12)
    left.grid(row=0, column=0, sticky="nsw", padx=(0, 0))
    left.grid_propagate(False)
    app.workbench_left = left
    app.dsm_left_pane = left
    sash = tk.Frame(split, bg=border, width=7, cursor="sb_h_double_arrow")
    sash.grid(row=0, column=1, sticky="ns", padx=(4, 8))
    app.dsm_pane_sash = sash
    if collapsed:
        left.grid_remove()
        sash.grid_remove()

    def start_drag(event: tk.Event) -> None:
        app._dsm_drag_start = (int(event.x_root), int(left.winfo_width()))

    def drag_pane(event: tk.Event) -> None:
        start = getattr(app, "_dsm_drag_start", None)
        if not start:
            return
        delta = int(event.x_root) - start[0]
        width = max(236, min(440, start[1] + delta))
        try:
            left.configure(width=width)
        except tk.TclError:
            pass

    def end_drag(_event: tk.Event | None = None) -> None:
        app._dsm_drag_start = None

    sash.bind("<ButtonPress-1>", start_drag)
    sash.bind("<B1-Motion>", drag_pane)
    sash.bind("<ButtonRelease-1>", end_drag)

    search_shell = tk.Frame(left, bg=palette.surface, highlightthickness=1, highlightbackground=border)
    search_shell.pack(fill="x")
    search_row = tk.Frame(search_shell, bg=palette.surface)
    search_row.pack(fill="x", padx=8, pady=6)
    search_icon = tk.Canvas(search_row, width=20, height=18, bg=palette.surface, highlightthickness=0)
    search_icon.pack(side="left", padx=(0, 4))
    _draw_icon_widget(search_icon, "search", 10, 9, 14, palette.muted)
    query_var = tk.StringVar(master=app.root, value=app.dsm_query)
    app.dsm_query_var = query_var
    entry = tk.Entry(
        search_row,
        textvariable=query_var,
        font=app.fonts["body"],
        bg=palette.surface,
        fg=_tok(palette, "text_primary", palette.ink),
        insertbackground=_tok(palette, "text_primary", palette.ink),
        relief="flat",
        highlightthickness=0,
        borderwidth=0,
    )
    entry.pack(side="left", fill="x", expand=True)
    entry.bind("<Return>", lambda _e: app.set_dsm_query(query_var.get()) or "break")
    entry.bind("<FocusOut>", lambda _e: app.capture_dsm_query())
    app.dsm_search_entry = entry
    _btn(app, search_row, "Find", lambda: app.set_dsm_query(query_var.get()), key="dsm_search").pack(side="left", padx=(5, 0))
    _lbl(app, left, "Search name, ICD-10-CM code, symptom keyword, chapter or age.", font="small", fg=_tok(palette, "text_muted", palette.muted), bg=surface_alt, wraplength=272).pack(fill="x", pady=(4, 6))

    chips = tk.Frame(left, bg=surface_alt)
    chips.pack(fill="x")
    app.dsm_filter_vars = {}
    for index, (chip_id, label) in enumerate(FLAG_CHIPS):
        var = tk.BooleanVar(master=app.root, value=chip_id in app.dsm_filter_flags)
        app.dsm_filter_vars[chip_id] = var
        cb = tk.Checkbutton(
            chips,
            text=label,
            variable=var,
            command=lambda cid=chip_id, v=var: app.toggle_dsm_filter(cid, bool(v.get())),
            font=app.fonts["small"],
            fg=_tok(palette, "text_secondary", palette.muted),
            bg=surface_alt,
            activebackground=surface_alt,
            activeforeground=palette.ink,
            selectcolor=palette.accent_soft_selected,
            anchor="w",
            highlightthickness=0,
            padx=2,
            pady=1,
        )
        cb.grid(row=index // 2, column=index % 2, sticky="w")

    age_row = tk.Frame(left, bg=surface_alt)
    age_row.pack(fill="x", pady=(8, 4))
    _lbl(app, age_row, "Age group", font="small", fg=_tok(palette, "text_muted", palette.muted), bg=surface_alt).pack(side="left")
    age_var = tk.StringVar(master=app.root, value=app.dsm_age_filter or "All ages")
    app.dsm_age_filter_var = age_var
    age_box = ttk.Combobox(
        age_row,
        textvariable=age_var,
        state="readonly",
        width=14,
        values=("All ages",) + dsm.AGE_GROUPS,
        font=app.fonts["small"],
    )
    age_box.pack(side="right")
    age_box.bind("<<ComboboxSelected>>", lambda _e: app.set_dsm_age_filter(age_var.get()))

    matches = app.filtered_dsm_disorders()
    count_text = f"{len(matches)} of {len(dsm.load_schema_bundle().disorders)} entries  ·  22 chapters"
    _lbl(app, left, count_text, font="mono_small", fg=_tok(palette, "text_muted", palette.muted), bg=surface_alt).pack(fill="x", pady=(2, 6))

    tree_wrap = tk.Frame(left, bg=palette.surface, highlightthickness=1, highlightbackground=border)
    tree_wrap.pack(fill="both", expand=True)
    tree_canvas = tk.Canvas(tree_wrap, bg=palette.surface, highlightthickness=0, width=260, bd=0)
    tree_scroll = tk.Scrollbar(tree_wrap, orient="vertical", command=tree_canvas.yview, width=8)
    tree_canvas.configure(yscrollcommand=tree_scroll.set)
    tree_scroll.pack(side="right", fill="y")
    tree_canvas.pack(side="left", fill="both", expand=True)
    tree_inner = tk.Frame(tree_canvas, bg=palette.surface)
    tree_window = tree_canvas.create_window((0, 0), window=tree_inner, anchor="nw")
    app.dsm_tree = tree_canvas
    app.dsm_tree_inner = tree_inner

    def sync_tree_scroll(_event: Any = None) -> None:
        try:
            tree_canvas.configure(scrollregion=tree_canvas.bbox("all"))
            tree_canvas.itemconfigure(tree_window, width=tree_canvas.winfo_width())
        except tk.TclError:
            pass

    tree_inner.bind("<Configure>", sync_tree_scroll)
    tree_canvas.bind("<Configure>", sync_tree_scroll)

    def wheel(event: tk.Event) -> str:
        number = getattr(event, "num", None)
        if number == 4:
            delta = -1
        elif number == 5:
            delta = 1
        else:
            delta = -1 if int(getattr(event, "delta", 0) or 0) > 0 else 1
        try:
            tree_canvas.yview_scroll(delta * 3, "units")
        except tk.TclError:
            pass
        return "break"

    # Bind on the tree canvas itself; a global bind_all here swallowed the main
    # page scroll and outlived the view when the pointer was still inside it.
    for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
        tree_canvas.bind(sequence, wheel)

    def row_hover(widgets: list[tk.Widget], base: str, hover: str) -> None:
        def enter(_event: Any) -> None:
            for w in widgets:
                try:
                    w.configure(bg=hover)
                except tk.TclError:
                    pass

        def leave(_event: Any) -> None:
            for w in widgets:
                try:
                    w.configure(bg=base)
                except tk.TclError:
                    pass

        for widget in widgets:
            widget.bind("<Enter>", enter, add="+")
            widget.bind("<Leave>", leave, add="+")

    def make_disorder_row(parent: tk.Frame, disorder: dict[str, Any], *, indent: int = 0) -> None:
        selected = app.dsm_selected == disorder["id"]
        bg = _tok(palette, "accent_tint", palette.accent_soft_light) if selected else palette.surface
        hover = _tok(palette, "surface_hover", palette.surface_alt)
        row = tk.Frame(parent, bg=bg, padx=6 + indent, pady=5, cursor="hand2")
        row.pack(fill="x", pady=(0, 1))
        dot = tk.Canvas(row, width=12, height=14, bg=bg, highlightthickness=0)
        dot.pack(side="left", padx=(0, 3))
        evaluated = bool(app.dsm_work.get(disorder["id"], {}).get("answers"))
        dot_color = palette.accent if evaluated else palette.border_strong
        dot.create_oval(3, 4, 9, 10, fill=dot_color, outline="")
        name = _lbl(app, row, str(disorder["name"]), font="small_bold" if selected else "small", fg=palette.ink, bg=bg, wraplength=184 if indent else 204)
        name.pack(side="left", fill="x", expand=True)
        code = str(disorder.get("icd10_code") or "—")
        code_label = _lbl(app, row, code, font="mono_small", fg=_tok(palette, "text_muted", palette.muted), bg=bg)
        code_label.pack(side="right", padx=(4, 0))
        row_hover([row, dot, name, code_label], bg, hover)

        def choose(_event: Any = None, oid: str = disorder["id"]) -> str:
            app.open_disorder(oid)
            return "break"

        row.configure(takefocus=1, highlightthickness=1, highlightbackground=bg, highlightcolor=palette.focus)
        for widget in (row, dot, name, code_label):
            widget.bind("<Button-1>", choose)
        row.bind("<Return>", choose)
        row.bind("<space>", choose)
        app.dsm_tree_rows = getattr(app, "dsm_tree_rows", {})
        app.dsm_tree_rows[disorder["id"]] = row

    filtered = bool(app.dsm_query.strip() or app.dsm_filter_flags or app.dsm_age_filter)
    if not matches:
        _lbl(app, tree_inner, "No entries match this search.", font="small", fg=_tok(palette, "text_muted", palette.muted), bg=palette.surface).pack(fill="x", padx=10, pady=12)
    elif filtered:
        for disorder in matches:
            make_disorder_row(tree_inner, disorder)
    else:
        open_chapters = getattr(app, "_dsm_open_chapters", None)
        if open_chapters is None:
            open_chapters = set()
            app._dsm_open_chapters = open_chapters
        if app.dsm_selected:
            selected_disorder = dsm.load_schema_bundle().disorder(app.dsm_selected)
            if selected_disorder and selected_disorder.get("chapter"):
                open_chapters.add(str(selected_disorder["chapter"]))
        for chapter in dsm.load_schema_bundle().chapters:
            chapter_disorders = [d for d in matches if d.get("chapter") == chapter["id"]]
            if not chapter_disorders:
                continue
            is_open = str(chapter["id"]) in open_chapters
            row_bg = _tok(palette, "surface_alt", palette.surface_alt)
            hover = _tok(palette, "surface_hover", palette.surface_alt)
            chapter_row = tk.Frame(tree_inner, bg=row_bg, padx=4, pady=6, cursor="hand2")
            chapter_row.pack(fill="x", pady=(1, 0))
            chevron = tk.Canvas(chapter_row, width=16, height=16, bg=row_bg, highlightthickness=0)
            chevron.pack(side="left", padx=(0, 3))
            _draw_icon_widget(chevron, "chevron_down" if is_open else "chevron_right", 8, 8, 12, palette.accent)
            chapter_title = _lbl(app, chapter_row, f"{chapter['number']}. {chapter['name']}", font="small_bold", fg=palette.ink, bg=row_bg, wraplength=188)
            chapter_title.pack(side="left", fill="x", expand=True)
            count_badge = _lbl(app, chapter_row, str(len(chapter_disorders)), font="mono_small", fg=palette.accent_dark, bg=_tok(palette, "accent_tint", palette.accent_soft), padx=5, pady=0)
            count_badge.pack(side="right", padx=(4, 0))
            row_hover([chapter_row, chevron, chapter_title, count_badge], row_bg, hover)

            def toggle_chapter(_event: Any = None, cid: str = str(chapter["id"])) -> str:
                if cid in open_chapters:
                    open_chapters.discard(cid)
                else:
                    open_chapters.add(cid)
                app.render()
                return "break"

            for widget in (chapter_row, chevron, chapter_title, count_badge):
                widget.bind("<Button-1>", toggle_chapter)
            chapter_row.configure(takefocus=1, highlightthickness=1, highlightbackground=row_bg, highlightcolor=palette.focus)
            chapter_row.bind("<Return>", toggle_chapter)
            chapter_row.bind("<space>", toggle_chapter)
            if is_open:
                for disorder in chapter_disorders:
                    make_disorder_row(tree_inner, disorder, indent=10)

    # ----------------------------------------------------------- right pane
    right = tk.Frame(split, bg=canvas_bg)
    right.grid(row=0, column=2, sticky="nsew")
    app.workbench_right = right

    if app.dsm_selected is None:
        card = tk.Frame(right, bg=palette.surface, highlightthickness=1, highlightbackground=border, padx=24, pady=24)
        card.pack(fill="x")
        _lbl(app, card, "Select a disorder to begin", font="card_title").pack(fill="x")
        _lbl(
            app,
            card,
            "Browse the 22 chapters on the left, or search by name, ICD-10-CM code, symptom "
            "keyword or age group. Use the tabs to review criteria, subtypes and specifiers, "
            "differential comparisons, context and risk, and a local PDF reference.",
            fg=_tok(palette, "text_secondary", palette.muted),
            wraplength=560,
        ).pack(fill="x", pady=(6, 0))
        return

    disorder = dsm.load_schema_bundle().disorder(app.dsm_selected)
    evaluation = app.evaluate_current_dsm()
    _render_header(app, right, disorder, evaluation)
    _render_status_strip(app, right, evaluation)
    _render_tabs(app, right)
    body = tk.Frame(right, bg=canvas_bg)
    body.pack(fill="both", expand=True, pady=(10, 0))
    app.workbench_body = body
    if app.dsm_tab == "criteria":
        _render_criteria(app, body, disorder, evaluation)
    elif app.dsm_tab == "specifiers":
        _render_specifiers(app, body, disorder, evaluation)
    elif app.dsm_tab == "differential":
        _render_differential(app, body, disorder)
    elif app.dsm_tab == "context":
        _render_context(app, body, disorder)
    else:
        _render_pdf(app, body, disorder)


def _toggle_sidebar(app: Any) -> None:
    app._dsm_sidebar_collapsed = not bool(getattr(app, "_dsm_sidebar_collapsed", False))
    app.render()

def _render_header(app: Any, parent: tk.Misc, disorder: dict[str, Any], evaluation: Any) -> None:
    palette = app.palette
    border = _tok(palette, "border", palette.border)
    header = tk.Frame(parent, bg=palette.surface, highlightthickness=1, highlightbackground=border, padx=16, pady=12)
    header.pack(fill="x")
    tk.Frame(header, bg=_tok(palette, "specular_top", palette.surface_alt), height=1).pack(fill="x", pady=(0, 8))
    top = tk.Frame(header, bg=palette.surface)
    top.pack(fill="x")
    title_box = tk.Frame(top, bg=palette.surface)
    title_box.pack(side="left", fill="x", expand=True)
    _lbl(app, title_box, disorder["name"], font="card_title", wraplength=420).pack(fill="x")
    badges = tk.Frame(top, bg=palette.surface)
    badges.pack(side="right", anchor="ne")
    code = evaluation.icd10_code or "no code"
    code_pill = make_pill(badges, f"ICD-10-CM {code}", palette, bg=_tok(palette, "accent_tint", palette.accent_soft), fg=palette.accent_dark)
    code_pill.configure(cursor="hand2")
    code_pill.pack(side="left", padx=(0, 6))

    def copy_code(_event: Any = None) -> str:
        copier = getattr(app, "copy_dsm_icd_code", None)
        if callable(copier):
            copier()
            return "break"
        try:
            app.root.clipboard_clear()
            app.root.clipboard_append(str(evaluation.icd10_code or ""))
        except tk.TclError:
            pass
        _toast(app, f"Copied ICD-10-CM code {evaluation.icd10_code or ''}".strip())
        return "break"

    code_pill.bind("<Button-1>", copy_code)
    code_pill.bind("<Return>", copy_code)
    app.dsm_code_label = code_pill
    status_text = status_label(evaluation.status)
    if evaluation.provisional and evaluation.status != "meets_threshold":
        status_text += " · Provisional"
    app.dsm_status_badge = make_badge(badges, status_text, palette, alert=evaluation.status == "excluded")
    app.dsm_status_badge.pack(side="left", padx=(0, 6))
    if evaluation.subtype_id:
        subtype_name = next((s["name"] for s in disorder.get("subtypes", []) if s["id"] == evaluation.subtype_id), evaluation.subtype_id)
        make_pill(badges, subtype_name, palette).pack(side="left", padx=(0, 6))

    actions = tk.Frame(header, bg=palette.surface)
    actions.pack(fill="x", pady=(8, 0))
    _btn(app, actions, "Add to Clinician Summary", app.add_dsm_to_summary, key="dsm_add_to_summary", kind="primary").pack(side="left")
    cross = dsm.screeners_for_disorder(disorder)
    for screener_id in cross:
        _btn(
            app,
            actions,
            f"Open {screener_id.upper()} screener",
            lambda sid=screener_id: app.start_screen(sid),
            key=f"dsm_screener_{screener_id}",
        ).pack(side="left", padx=(8, 0))
    error_label = _lbl(
        app,
        actions,
        evaluation.code_error or "",
        font="small",
        fg=palette.alert,
        bg=palette.surface,
    )
    error_label.pack(side="left", padx=(10, 0))
    app.dsm_error_label = error_label
    header_label = _lbl(app, header, evaluation.label, font="small", fg=_tok(palette, "text_secondary", palette.muted))
    header_label.pack(fill="x", pady=(6, 0))
    app.dsm_header_label = header_label

def _render_status_strip(app: Any, parent: tk.Misc, evaluation: Any) -> None:
    palette = app.palette
    strip = tk.Frame(parent, bg=_tok(palette, "canvas", palette.bg))
    strip.pack(fill="x", pady=(8, 0))
    app.dsm_status_chips = {}
    for index, criterion in enumerate(evaluation.criteria):
        bg, fg = criterion_chip_colors(criterion.status, palette)
        label_id = "Exclusions" if str(criterion.id).lower().startswith("exclusion") else str(criterion.id)
        chip = tk.Label(
            strip,
            text=f"{label_id}: {status_label(criterion.status)}",
            font=app.fonts["small_bold"],
            fg=fg,
            bg=bg,
            padx=9,
            pady=4,
            highlightthickness=1,
            highlightbackground=_tok(palette, "border", palette.border),
        )
        chip.grid(row=index // 4, column=index % 4, sticky="w", padx=(0, 6), pady=(0, 5))
        app.dsm_status_chips[criterion.id] = chip


def _render_tabs(app: Any, parent: tk.Misc) -> None:
    palette = app.palette
    row = tk.Frame(parent, bg=_tok(palette, "canvas", palette.bg))
    row.pack(fill="x", pady=(8, 0))
    track = tk.Frame(
        row,
        bg=_tok(palette, "surface_alt", palette.surface_alt),
        highlightthickness=1,
        highlightbackground=_tok(palette, "border", palette.border),
        padx=4,
        pady=4,
    )
    track.pack(side="left")
    for tab_id, label in TABS:
        active = tab_id == app.dsm_tab
        button = _btn(
            app,
            track,
            label,
            lambda tid=tab_id: app.set_dsm_tab(tid),
            key=f"dsm_tab_{tab_id}",
            kind="primary" if active else "ghost",
        )
        button.pack(side="left", padx=(0, 3))

def _hint_text(app: Any, disorder_id: str, criterion_id: str) -> str:
    hints = app.dsm_hints.get(disorder_id, {})
    hint = hints.get(criterion_id)
    if not hint:
        return ""
    return (
        f"From screener — verify clinically: {hint['screener'].upper()} answers suggest "
        f"reviewing {', '.join(hint['items'])}. These are hints only and are not checked automatically."
    )


def _render_criteria(app: Any, parent: tk.Misc, disorder: dict[str, Any], evaluation: Any) -> None:
    palette = app.palette
    answers = app.dsm_work[disorder["id"]]["answers"]
    work = app.dsm_work[disorder["id"]]
    app.dsm_criterion_chips = {}
    hint_map = app.dsm_hints.get(disorder["id"], {})
    if hint_map:
        hint_card = tk.Frame(parent, bg=palette.accent_soft_light, highlightthickness=1, highlightbackground=palette.border, padx=14, pady=10)
        hint_card.pack(fill="x", pady=(0, 8))
        _lbl(
            app,
            hint_card,
            "Screener hints are available from a completed validated screener. "
            "From screener — verify clinically before checking any item.",
            font="small",
            fg=palette.accent_dark,
            bg=palette.accent_soft_light,
        ).pack(fill="x")
        _btn(app, hint_card, "Review / prefill hints", app.apply_dsm_hints, key="dsm_apply_hints").pack(anchor="w", pady=(6, 0))

    age_row = tk.Frame(parent, bg=palette.bg)
    age_row.pack(fill="x", pady=(0, 8))
    _lbl(app, age_row, "Age for age-adjusted rules (optional):", font="small", fg=palette.muted, bg=palette.bg).pack(side="left")
    var = tk.StringVar(master=app.root, value=app.dsm_age_text)
    app.dsm_age_var = var
    age_entry = tk.Entry(
        age_row,
        textvariable=var,
        width=6,
        font=app.fonts["small"],
        bg=palette.surface,
        fg=palette.ink,
        insertbackground=palette.ink,
        relief="flat",
        highlightthickness=1,
        highlightbackground=palette.border,
        highlightcolor=palette.focus,
    )
    age_entry.pack(side="left", padx=(6, 6))
    age_entry.bind("<Return>", lambda _e: app.set_dsm_age(var.get()) or "break")
    _btn(app, age_row, "Apply age", lambda: app.set_dsm_age(var.get()), key="dsm_apply_age").pack(side="left")

    for criterion in disorder.get("criteria", []) or []:
        cid = str(criterion["id"])
        card = tk.Frame(parent, bg=palette.surface, highlightthickness=1, highlightbackground=palette.border, padx=14, pady=10)
        card.pack(fill="x", pady=(0, 8))
        status = evaluation.criterion(cid)
        head = tk.Frame(card, bg=palette.surface)
        head.pack(fill="x")
        _lbl(app, head, f"Criterion {cid} · {criterion.get('label') or criterion.get('kind')}", font="h3").pack(side="left")
        bg, fg = criterion_chip_colors(status.status, palette)
        criterion_chip = tk.Label(head, text=status_label(status.status), font=app.fonts["small_bold"], fg=fg, bg=bg, padx=8, pady=2)
        criterion_chip.pack(side="right")
        text = _lbl(app, card, str(criterion.get("text") or ""), font="small", fg=palette.muted, wraplength=540)
        text.pack(fill="x", pady=(2, 4))
        detail = _lbl(app, card, status.detail, font="small", fg=palette.muted)
        detail.pack(fill="x", pady=(0, 6))
        app.dsm_criterion_chips[cid] = (criterion_chip, detail)

        kind = criterion.get("kind")
        if kind == "symptom_count":
            checked_set = set(answers.get(cid) or [])
            for item in criterion.get("items", []) or []:
                item_id = str(item["id"])
                item_var = tk.BooleanVar(master=app.root, value=item_id in checked_set)
                app.dsm_item_vars[(cid, item_id)] = item_var
                tk.Checkbutton(
                    card,
                    text=str(item["text"]),
                    variable=item_var,
                    command=lambda c=cid, iid=item_id, v=item_var: app.toggle_dsm_item(c, iid, bool(v.get())),
                    font=app.fonts["body"],
                    fg=palette.ink,
                    bg=palette.surface,
                    activebackground=palette.surface,
                    activeforeground=palette.ink,
                    selectcolor=palette.surface_alt,
                    anchor="w",
                    justify="left",
                    wraplength=520,
                    highlightthickness=1,
                    highlightbackground=palette.surface,
                    highlightcolor=palette.focus,
                    padx=4,
                    pady=2,
                ).pack(fill="x", anchor="w")
            hint = _hint_text(app, disorder["id"], cid)
            if hint:
                _lbl(app, card, hint, font="small", fg=palette.warn).pack(fill="x", pady=(4, 0))
        elif kind == "duration":
            row = tk.Frame(card, bg=palette.surface)
            row.pack(fill="x")
            _lbl(app, row, "Months (or fraction):", font="small", fg=palette.muted).pack(side="left")
            current = answers.get(cid)
            dur_var = tk.StringVar(master=app.root, value="" if current is None else str(current))
            app.dsm_duration_var = dur_var
            entry = tk.Entry(
                row,
                textvariable=dur_var,
                width=8,
                font=app.fonts["body"],
                bg=palette.surface_alt,
                fg=palette.ink,
                insertbackground=palette.ink,
                relief="flat",
                highlightthickness=1,
                highlightbackground=palette.border,
                highlightcolor=palette.focus,
            )
            entry.pack(side="left", padx=(6, 6))
            entry.bind("<Return>", lambda _e, c=cid, v=dur_var: app.set_dsm_duration(c, v.get()) or "break")
            _btn(app, row, "Apply duration", lambda c=cid, v=dur_var: app.set_dsm_duration(c, v.get()), key=f"dsm_duration_{cid}").pack(side="left")
        elif kind == "exclusion":
            gates = [str(gate) for gate in criterion.get("gates", [])]
            gate_answers = answers.get(cid) if isinstance(answers.get(cid), dict) else {}
            for gate in gates:
                gate_var = tk.BooleanVar(master=app.root, value=bool(gate_answers.get(gate)))
                app.dsm_gate_vars[(cid, gate)] = gate_var
                tk.Checkbutton(
                    card,
                    text=f"Rule-out applies: {gate.replace('_', ' ')}",
                    variable=gate_var,
                    command=lambda c=cid, g=gate, v=gate_var, gs=gates: app.set_dsm_gate(c, g, bool(v.get()), gs),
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
                    padx=4,
                    pady=2,
                ).pack(fill="x", anchor="w")
        elif kind == "multi_setting":
            current = answers.get(cid)
            current_bool = bool(current) if not isinstance(current, list) else len(current) >= int(criterion.get("min_settings", 2))
            var = tk.BooleanVar(master=app.root, value=current_bool)
            app.dsm_value_vars[cid] = var
            tk.Checkbutton(
                card,
                text="Present in two or more settings",
                variable=var,
                command=lambda c=cid, v=var: app.set_dsm_value(c, bool(v.get())),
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
                padx=4,
                pady=2,
            ).pack(fill="x", anchor="w")
        else:
            current = answers.get(cid)
            var = tk.BooleanVar(master=app.root, value=bool(current))
            app.dsm_value_vars[cid] = var
            label = "Clinical significance met" if kind in ("impairment", "functional_impact") else "Criterion met"
            tk.Checkbutton(
                card,
                text=label,
                variable=var,
                command=lambda c=cid, v=var: app.set_dsm_value(c, bool(v.get())),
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
                padx=4,
                pady=2,
            ).pack(fill="x", anchor="w")


def _render_specifiers(app: Any, parent: tk.Misc, disorder: dict[str, Any], evaluation: Any) -> None:
    palette = app.palette
    work = app.dsm_work[disorder["id"]]
    subtypes = disorder.get("subtypes", []) or []
    card = tk.Frame(parent, bg=palette.surface, highlightthickness=1, highlightbackground=palette.border, padx=14, pady=12)
    card.pack(fill="x", pady=(0, 8))
    _lbl(app, card, "Subtypes — choose at most one", font="h3").pack(fill="x")
    _lbl(app, card, "Subtypes are mutually exclusive. Select one or leave blank.", font="small", fg=palette.muted).pack(fill="x", pady=(1, 6))
    if subtypes:
        subtype_var = tk.StringVar(master=app.root, value=work.get("subtype") or "")
        app.dsm_subtype_var = subtype_var
        for subtype in subtypes:
            row = tk.Frame(card, bg=palette.surface)
            row.pack(fill="x", pady=1)
            tk.Radiobutton(
                row,
                text=f"{subtype['name']} ({subtype.get('icd10_code') or 'same code'})",
                variable=subtype_var,
                value=subtype["id"],
                command=lambda sid=subtype["id"]: app.set_dsm_subtype(sid),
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
                padx=4,
                pady=2,
            ).pack(anchor="w")
            if subtype.get("description"):
                _lbl(app, row, str(subtype["description"]), font="small", fg=palette.muted).pack(side="left", padx=(8, 0))
        _btn(app, card, "Clear subtype", lambda: app.set_dsm_subtype(None), key="dsm_clear_subtype").pack(anchor="w", pady=(6, 0))
    else:
        _lbl(app, card, "No subtypes are listed for this entry.", font="small", fg=palette.muted).pack(fill="x")

    spec_card = tk.Frame(parent, bg=palette.surface, highlightthickness=1, highlightbackground=palette.border, padx=14, pady=12)
    spec_card.pack(fill="x", pady=(0, 8))
    _lbl(app, spec_card, "Specifiers — select all that apply", font="h3").pack(fill="x")
    _lbl(app, spec_card, "Specifiers add severity, course or feature detail. Groups marked single accept one choice.", font="small", fg=palette.muted).pack(fill="x", pady=(1, 6))
    groups = disorder.get("specifiers", []) or []
    if not groups:
        _lbl(app, spec_card, "No specifiers are listed for this entry.", font="small", fg=palette.muted).pack(fill="x")
    for group in groups:
        gid = str(group["id"])
        _lbl(app, spec_card, f"{group['name']} ({'multi-select' if group.get('multiple', True) else 'single choice'})", font="body_bold").pack(fill="x", pady=(6, 2))
        selected = set(work.get("specifiers", {}).get(gid, set()))
        if group.get("multiple", True):
            for option in group.get("options", []) or []:
                oid = str(option["id"])
                var = tk.BooleanVar(master=app.root, value=oid in selected)
                app.dsm_specifier_vars[(gid, oid)] = var
                tk.Checkbutton(
                    spec_card,
                    text=str(option["name"]),
                    variable=var,
                    command=lambda g=gid, o=oid, v=var: app.set_dsm_specifier(g, o, bool(v.get())),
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
                    padx=4,
                    pady=1,
                ).pack(fill="x", anchor="w")
        else:
            current = next(iter(selected), "")
            var = tk.StringVar(master=app.root, value=current)
            app.dsm_specifier_vars[gid] = var
            for option in group.get("options", []) or []:
                oid = str(option["id"])
                tk.Radiobutton(
                    spec_card,
                    text=str(option["name"]),
                    variable=var,
                    value=oid,
                    command=lambda g=gid, o=oid: app.set_dsm_specifier(g, o, True),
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
                    padx=4,
                    pady=1,
                ).pack(fill="x", anchor="w")
            _btn(app, spec_card, f"Clear {group['name']}", lambda g=gid: app.clear_dsm_specifier_group(g), key=f"dsm_clear_spec_{gid}").pack(anchor="w", pady=(2, 4))

    mod_card = tk.Frame(parent, bg=palette.surface, highlightthickness=1, highlightbackground=palette.border, padx=14, pady=12)
    mod_card.pack(fill="x", pady=(0, 8))
    _lbl(app, mod_card, "Diagnostic status modifiers", font="h3").pack(fill="x")
    _lbl(app, mod_card, "Status modifiers change the recording format, not the underlying evaluation facts.", font="small", fg=palette.muted).pack(fill="x", pady=(1, 6))
    mod_var = tk.StringVar(master=app.root, value=work.get("modifier", "none"))
    app.dsm_modifier_var = mod_var
    for value, label in MODIFIER_OPTIONS:
        tk.Radiobutton(
            mod_card,
            text=label,
            variable=mod_var,
            value=value,
            command=lambda v=value: app.set_dsm_modifier(v),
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
            padx=4,
            pady=2,
        ).pack(fill="x", anchor="w")
    reason_row = tk.Frame(mod_card, bg=palette.surface)
    reason_row.pack(fill="x", pady=(6, 0))
    _lbl(app, reason_row, "Other specified reason:", font="small", fg=palette.muted).pack(side="left")
    reason_var = tk.StringVar(master=app.root, value=work.get("reason", ""))
    app.dsm_reason_var = reason_var
    entry = tk.Entry(
        reason_row,
        textvariable=reason_var,
        font=app.fonts["body"],
        bg=palette.surface_alt,
        fg=palette.ink,
        insertbackground=palette.ink,
        relief="flat",
        highlightthickness=1,
        highlightbackground=palette.border,
        highlightcolor=palette.focus,
    )
    entry.pack(side="left", fill="x", expand=True, padx=(6, 6))
    entry.bind("<Return>", lambda _e: app.set_dsm_reason(reason_var.get()) or "break")
    _btn(app, mod_card, "Apply reason", lambda: app.set_dsm_reason(reason_var.get()), key="dsm_apply_reason").pack(anchor="w", pady=(6, 0))
    spec_code = _lbl(
        app,
        mod_card,
        f"Current ICD-10-CM code: {evaluation.icd10_code or 'none'} · "
        f"{evaluation.icd10_notes}",
        font="small",
        fg=palette.muted,
        wraplength=560,
    )
    spec_code.pack(fill="x", pady=(8, 0))
    app.dsm_spec_code_label = spec_code


def _render_differential(app: Any, parent: tk.Misc, disorder: dict[str, Any]) -> None:
    palette = app.palette
    bundle = dsm.load_schema_bundle()
    related = dsm.related_disorders(disorder)
    card = tk.Frame(parent, bg=palette.surface, highlightthickness=1, highlightbackground=palette.border, padx=14, pady=12)
    card.pack(fill="x", pady=(0, 8))
    _lbl(app, card, "Differential diagnosis comparison", font="h3").pack(fill="x")
    _lbl(app, card, "Discuss these distinctions with a licensed clinician; a checklist cannot make a differential diagnosis.", font="small", fg=palette.muted).pack(fill="x", pady=(1, 8))

    if not related:
        _lbl(app, card, "No direct differential comparisons are mapped for this entry. Review the full criteria set and history with a clinician.", font="body", fg=palette.muted).pack(fill="x")
    for row in disorder.get("differential", []) or []:
        other_id = row.get("disorder_id")
        other = bundle.disorder(other_id) if other_id and bundle.has_disorder(other_id) else None
        block = tk.Frame(card, bg=palette.surface_alt, padx=10, pady=8)
        block.pack(fill="x", pady=(0, 6))
        head = tk.Frame(block, bg=palette.surface_alt)
        head.pack(fill="x")
        name = other["name"] if other else row.get("name", other_id)
        code = (other.get("icd10_code") if other else "") or "—"
        _lbl(app, head, f"{name}  [{code}]", font="body_bold", bg=palette.surface_alt).pack(side="left")
        if other:
            _btn(app, head, "Open", lambda oid=other["id"]: app.open_disorder(oid), key=f"dsm_diff_open_{other['id']}").pack(side="right")
        _lbl(app, block, str(row.get("distinguish") or ""), bg=palette.surface_alt, wraplength=520).pack(fill="x", pady=(3, 0))
        if other:
            _lbl(app, block, f"Shared context to check: {other.get('summary', '')}", font="small", fg=palette.muted, bg=palette.surface_alt, wraplength=520).pack(fill="x", pady=(3, 0))

    if related:
        matrix = dsm.differential_matrix([disorder["id"]] + [item["id"] for item in related])
        mcard = tk.Frame(parent, bg=palette.surface, highlightthickness=1, highlightbackground=palette.border, padx=14, pady=12)
        mcard.pack(fill="x", pady=(0, 8))
        _lbl(app, mcard, "Side-by-side comparison matrix", font="h3").pack(fill="x", pady=(0, 6))
        cols = matrix["columns"]
        for index, column in enumerate(cols):
            _lbl(
                app,
                mcard,
                f"{column['name']} [{column['icd10_code'] or '—'}] — {column['summary']}",
                font="small",
                fg=palette.muted,
                wraplength=560,
            ).pack(fill="x", pady=1)
        for comparison in matrix["comparisons"]:
            _lbl(
                app,
                mcard,
                f"{comparison['left_name']} vs {comparison['right_name']}: {comparison['distinguish']}",
                font="small",
                wraplength=560,
            ).pack(fill="x", pady=(4, 0))

    cross_card = tk.Frame(parent, bg=palette.accent_soft_light, highlightthickness=1, highlightbackground=palette.border, padx=14, pady=10)
    cross_card.pack(fill="x", pady=(0, 8))
    _lbl(app, cross_card, "Cross-link to validated screeners", font="h3", bg=palette.accent_soft_light).pack(fill="x")
    screeners = dsm.screeners_for_disorder(disorder)
    if screeners:
        text = "Matching screener(s) in this app: " + ", ".join(item.upper() for item in screeners) + "."
        _lbl(app, cross_card, text, bg=palette.accent_soft_light, wraplength=540).pack(fill="x", pady=(2, 0))
        hint = dsm.screener_hints(disorder, screeners[0], app.latest_screener_answers(screeners[0]) or [])
        if hint:
            _lbl(
                app,
                cross_card,
                "Completed screener responses map to checklist hints marked 'From screener — verify clinically' on the Criteria tab.",
                font="small",
                fg=palette.muted,
                bg=palette.accent_soft_light,
                wraplength=540,
            ).pack(fill="x", pady=(4, 0))
        else:
            _lbl(app, cross_card, "Complete the screener, then return to see non-automatic hints on the Criteria tab.", font="small", fg=palette.muted, bg=palette.accent_soft_light, wraplength=540).pack(fill="x", pady=(4, 0))
    else:
        _lbl(app, cross_card, "No validated screener in this build maps directly to this entry. Use clinical interview and the full reference.", font="small", fg=palette.muted, bg=palette.accent_soft_light, wraplength=540).pack(fill="x", pady=(2, 0))


def _render_context(app: Any, parent: tk.Misc, disorder: dict[str, Any]) -> None:
    palette = app.palette
    flags = dsm.reference_flags(disorder)
    card = tk.Frame(parent, bg=palette.surface, highlightthickness=1, highlightbackground=palette.border, padx=14, pady=12)
    card.pack(fill="x", pady=(0, 8))
    _lbl(app, card, "Course, development and context", font="h3").pack(fill="x")
    lines = [
        ("Age-of-onset group", flags["age_group"]),
        ("Typical onset", flags["onset"] or "not specified"),
        ("Chapter", dsm.load_schema_bundle().chapter(disorder["chapter"])["name"]),
    ]
    for label, value in lines:
        _lbl(app, card, f"{label}: {value}", wraplength=560).pack(fill="x", pady=1)
    _lbl(app, card, "Developmental and course notes: " + (" ".join(flags["comorbidity"]) if flags["comorbidity"] else "none recorded."), font="small", fg=palette.muted, wraplength=540).pack(fill="x", pady=(6, 0))

    high_risk = bool(flags["flag"] or flags["risk_signal"])
    risk_bg = palette.alert_bg if high_risk else palette.surface
    risk_card = tk.Frame(parent, bg=risk_bg, highlightthickness=1, highlightbackground=palette.alert_border if high_risk else palette.border, padx=14, pady=12)
    risk_card.pack(fill="x", pady=(0, 8))
    _lbl(app, risk_card, "Comorbidity and risk signals", font="h3", bg=risk_bg).pack(fill="x")
    _lbl(app, risk_card, "Common co-occurring conditions: " + (", ".join(flags["comorbidity"]) or "none recorded."), bg=risk_bg, wraplength=540).pack(fill="x", pady=(2, 4))
    risk_text = flags["risk"]
    if high_risk:
        risk_text = "Association with suicidal thoughts or behavior: " + risk_text
    _lbl(app, risk_card, risk_text, font="body_bold" if high_risk else "body", fg=palette.alert if high_risk else palette.ink, bg=risk_bg, wraplength=540).pack(fill="x")

    context_card = tk.Frame(parent, bg=palette.surface, highlightthickness=1, highlightbackground=palette.border, padx=14, pady=12)
    context_card.pack(fill="x", pady=(0, 8))
    _lbl(app, context_card, "Culture- and sex/gender-related considerations", font="h3").pack(fill="x")
    _lbl(app, context_card, "Culture: " + (flags["culture"] or "not recorded."), wraplength=540).pack(fill="x", pady=(2, 4))
    _lbl(app, context_card, "Sex and gender: " + (flags["sex_gender"] or "not recorded."), wraplength=540).pack(fill="x")
    _lbl(app, context_card, "These notes support formulation. They do not override the person's own account or cultural context.", font="small", fg=palette.muted, wraplength=540).pack(fill="x", pady=(8, 0))

    action_row = tk.Frame(parent, bg=palette.bg)
    action_row.pack(fill="x")
    _btn(app, action_row, "Open Crisis & Safety / Safety Plan", app.open_safety_plan, key="dsm_open_safety_plan", kind="secondary").pack(side="left")
    if flags["z_code"]:
        tags = [item for item in dsm.load_schema_bundle().disorders if item.get("id") == disorder.get("id")]
        if tags:
            _lbl(app, action_row, "Z/T/R context code entry. Tagging it does not create a mental disorder diagnosis.", font="small", fg=palette.muted, bg=palette.bg).pack(side="left", padx=(10, 0))


def _render_pdf(app: Any, parent: tk.Misc, disorder: dict[str, Any]) -> None:
    palette = app.palette
    card = tk.Frame(parent, bg=palette.surface, highlightthickness=1, highlightbackground=palette.border, padx=14, pady=12)
    card.pack(fill="x", pady=(0, 8))
    _lbl(app, card, "Local PDF reference (optional, user-supplied)", font="h3").pack(fill="x")
    index = app.pdf_index
    pdf_path = str(index.get("pdf_path") or "")
    if pdf_path:
        _lbl(app, card, "Linked local PDF: " + pdf_path, wraplength=540).pack(fill="x", pady=(4, 2))
    else:
        _lbl(app, card, "No local PDF is linked. No PDF is included with this app. Link your own local copy in Privacy & Settings, then record page references here.", fg=palette.muted, wraplength=540).pack(fill="x", pady=(4, 2))
    page = dsm.page_for(index, disorder["id"])
    _lbl(app, card, f"Recorded page for this entry: {page if page is not None else 'not set'}", font="body_bold").pack(fill="x", pady=(6, 2))
    row = tk.Frame(card, bg=palette.surface)
    row.pack(fill="x", pady=(4, 0))
    _lbl(app, row, "Page number:", font="small", fg=palette.muted).pack(side="left")
    page_var = tk.StringVar(master=app.root, value="" if page is None else str(page))
    app.dsm_pdf_page_var = page_var
    entry = tk.Entry(
        row,
        textvariable=page_var,
        width=8,
        font=app.fonts["body"],
        bg=palette.surface_alt,
        fg=palette.ink,
        insertbackground=palette.ink,
        relief="flat",
        highlightthickness=1,
        highlightbackground=palette.border,
        highlightcolor=palette.focus,
    )
    entry.pack(side="left", padx=(6, 6))
    _btn(app, row, "Save local page reference", lambda: app.save_disorder_pdf_page_click(disorder["id"], page_var.get()), key="dsm_save_pdf_page", kind="primary").pack(side="left")
    _lbl(app, card, "Saving a page reference writes only a small local index file. The PDF stays where you keep it and is never copied, uploaded or bundled.", font="small", fg=palette.muted, wraplength=540).pack(fill="x", pady=(8, 0))
