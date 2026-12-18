"""DSM-5-TR Diagnostics workbench: split-pane reference and evaluation prep."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any

from ... import dsm
from ..widgets.cards import make_badge, make_pill
from ..widgets.chips import criterion_chip_colors, status_label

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
        font=app.fonts[font],
        fg=fg or palette.ink,
        bg=bg,
        anchor="w",
        justify="left",
        **kwargs,
    )


def _btn(app: Any, parent: tk.Misc, text: str, command: Any, *, key: str | None = None, kind: str = "secondary") -> tk.Button:
    palette = app.palette
    if kind == "primary":
        bg, fg, abg, afg = palette.accent, palette.on_accent, palette.accent_hover, palette.on_accent
        border = palette.accent
    elif kind == "ghost":
        bg, fg, abg, afg = palette.bg, palette.accent_dark, palette.accent_soft_light, palette.accent_dark
        border = palette.bg
    else:
        bg, fg, abg, afg = palette.surface, palette.ink, palette.accent_soft_light, palette.ink
        border = palette.border_strong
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
    _lbl(app, page, "DSM-5-TR DIAGNOSTICS · STRUCTURED CLINICAL REFERENCE & EVALUATION PREP", font="overline", fg=palette.accent, bg=palette.bg).pack(fill="x")
    _lbl(app, page, "Diagnostics Workbench", font="page_title", bg=palette.bg).pack(fill="x", pady=(3, 2))
    notice = _lbl(
        app,
        page,
        "Clinical Judgment Required: DSM-5-TR criteria guide assessment; they are not a "
        "mechanical checklist. This tool does not issue a medical diagnosis. Differential "
        "diagnosis requires clinical training and full history. Schemas are original "
        "summaries, not copied manual text.",
        font="small",
        fg=palette.muted,
        bg=palette.bg,
        wraplength=760,
    )
    notice.pack(fill="x", pady=(0, 8))
    app._responsive_wrap(notice, page, margin=40)

    split = tk.Frame(page, bg=palette.bg)
    split.pack(fill="both", expand=True)
    split.grid_columnconfigure(1, weight=1)
    split.grid_rowconfigure(0, weight=1)

    # ------------------------------------------------------------ left pane
    left = tk.Frame(split, bg=palette.surface_alt, width=292, padx=10, pady=10)
    left.grid(row=0, column=0, sticky="nsw", padx=(0, 12))
    left.grid_propagate(False)
    app.workbench_left = left

    search_row = tk.Frame(left, bg=palette.surface_alt)
    search_row.pack(fill="x")
    query_var = tk.StringVar(master=app.root, value=app.dsm_query)
    app.dsm_query_var = query_var
    entry = tk.Entry(
        search_row,
        textvariable=query_var,
        font=app.fonts["body"],
        bg=palette.surface,
        fg=palette.ink,
        insertbackground=palette.ink,
        relief="flat",
        highlightthickness=2,
        highlightbackground=palette.border,
        highlightcolor=palette.focus,
    )
    entry.pack(side="left", fill="x", expand=True)
    entry.bind("<Return>", lambda _e: app.set_dsm_query(query_var.get()) or "break")
    entry.bind("<FocusOut>", lambda _e: app.capture_dsm_query())
    app.dsm_search_entry = entry
    _btn(app, search_row, "Find", lambda: app.set_dsm_query(query_var.get()), key="dsm_search").pack(side="left", padx=(6, 0))
    _lbl(app, left, "Search name, ICD-10-CM code, symptom keyword, chapter or age.", font="small", fg=palette.muted, bg=palette.surface_alt, wraplength=270).pack(fill="x", pady=(4, 6))

    chips = tk.Frame(left, bg=palette.surface_alt)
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
            fg=palette.ink,
            bg=palette.surface_alt,
            activebackground=palette.surface_alt,
            activeforeground=palette.ink,
            selectcolor=palette.surface,
            anchor="w",
            highlightthickness=0,
            padx=2,
            pady=1,
        )
        cb.grid(row=index // 2, column=index % 2, sticky="w")

    age_row = tk.Frame(left, bg=palette.surface_alt)
    age_row.pack(fill="x", pady=(8, 4))
    _lbl(app, age_row, "Age group", font="small", fg=palette.muted, bg=palette.surface_alt).pack(side="left")
    age_var = tk.StringVar(master=app.root, value=app.dsm_age_filter or "All ages")
    app.dsm_age_filter_var = age_var
    age_box = ttk.Combobox(
        age_row,
        textvariable=age_var,
        state="readonly",
        width=16,
        values=("All ages",) + dsm.AGE_GROUPS,
        font=app.fonts["small"],
    )
    age_box.pack(side="right")
    age_box.bind("<<ComboboxSelected>>", lambda _e: app.set_dsm_age_filter(age_var.get()))

    count_text = f"{len(app.filtered_dsm_disorders())} of {len(dsm.load_schema_bundle().disorders)} entries · 22 chapters"
    _lbl(app, left, count_text, font="small", fg=palette.muted, bg=palette.surface_alt).pack(fill="x", pady=(2, 6))

    tree_wrap = tk.Frame(left, bg=palette.surface)
    tree_wrap.pack(fill="both", expand=True)
    tree = ttk.Treeview(tree_wrap, show="tree", selectmode="browse", height=18)
    tree.pack(fill="both", expand=True)
    app.dsm_tree = tree
    matches = app.filtered_dsm_disorders()
    filtered = bool(app.dsm_query.strip() or app.dsm_filter_flags or app.dsm_age_filter)
    if filtered:
        for disorder in matches:
            code = disorder.get("icd10_code") or "—"
            tree.insert("", "end", iid=disorder["id"], text=f"{disorder['name']}  [{code}]")
    else:
        for chapter in dsm.load_schema_bundle().chapters:
            chapter_disorders = [d for d in matches if d.get("chapter") == chapter["id"]]
            if not chapter_disorders:
                continue
            parent = tree.insert("", "end", iid=f"chapter:{chapter['id']}", text=f"{chapter['number']}. {chapter['name']}", open=False)
            for disorder in chapter_disorders:
                code = disorder.get("icd10_code") or "—"
                tree.insert(parent, "end", iid=disorder["id"], text=f"{disorder['name']}  [{code}]")

    def on_tree_select(_event: Any) -> None:
        if getattr(app, "_dsm_tree_syncing", False):
            return
        selection = tree.selection()
        if not selection:
            return
        chosen = selection[0]
        if chosen.startswith("chapter:"):
            return
        if chosen == app.dsm_selected:
            return
        app.open_disorder(chosen)

    tree.bind("<<TreeviewSelect>>", on_tree_select)
    if app.dsm_selected and tree.exists(app.dsm_selected):
        try:
            app._dsm_tree_syncing = True
            tree.selection_set(app.dsm_selected)
            tree.see(app.dsm_selected)
        except tk.TclError:
            pass
        finally:
            app._dsm_tree_syncing = False

    # ----------------------------------------------------------- right pane
    right = tk.Frame(split, bg=palette.bg)
    right.grid(row=0, column=1, sticky="nsew")
    app.workbench_right = right

    if app.dsm_selected is None:
        card = tk.Frame(right, bg=palette.surface, highlightthickness=1, highlightbackground=palette.border, padx=24, pady=24)
        card.pack(fill="x")
        _lbl(app, card, "Select a disorder to begin", font="card_title").pack(fill="x")
        _lbl(
            app,
            card,
            "Browse the 22 chapters on the left, or search by name, ICD-10-CM code, symptom "
            "keyword or age group. Use the tabs to review criteria, subtypes and specifiers, "
            "differential comparisons, context and risk, and a local PDF reference.",
            fg=palette.muted,
            wraplength=560,
        ).pack(fill="x", pady=(6, 0))
        return

    disorder = dsm.load_schema_bundle().disorder(app.dsm_selected)
    evaluation = app.evaluate_current_dsm()
    _render_header(app, right, disorder, evaluation)
    _render_status_strip(app, right, evaluation)
    _render_tabs(app, right)
    body = tk.Frame(right, bg=palette.bg)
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


def _render_header(app: Any, parent: tk.Misc, disorder: dict[str, Any], evaluation: Any) -> None:
    palette = app.palette
    header = tk.Frame(parent, bg=palette.surface, highlightthickness=1, highlightbackground=palette.border, padx=16, pady=12)
    header.pack(fill="x")
    top = tk.Frame(header, bg=palette.surface)
    top.pack(fill="x")
    title_box = tk.Frame(top, bg=palette.surface)
    title_box.pack(side="left", fill="x", expand=True)
    _lbl(app, title_box, disorder["name"], font="card_title", wraplength=420).pack(fill="x")
    badges = tk.Frame(top, bg=palette.surface)
    badges.pack(side="right", anchor="ne")
    code = evaluation.icd10_code or "no code"
    app.dsm_code_label = make_pill(badges, f"ICD-10-CM {code}", palette, bg=palette.accent_soft, fg=palette.accent_dark)
    app.dsm_code_label.pack(side="left", padx=(0, 6))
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
    header_label = _lbl(app, header, evaluation.label, font="small", fg=palette.muted)
    header_label.pack(fill="x", pady=(6, 0))
    app.dsm_header_label = header_label


def _render_status_strip(app: Any, parent: tk.Misc, evaluation: Any) -> None:
    palette = app.palette
    strip = tk.Frame(parent, bg=palette.bg)
    strip.pack(fill="x", pady=(8, 0))
    app.dsm_status_chips = {}
    for criterion in evaluation.criteria:
        bg, fg = criterion_chip_colors(criterion.status, palette)
        chip = tk.Label(
            strip,
            text=f"{criterion.id}: {status_label(criterion.status)}",
            font=app.fonts["small_bold"],
            fg=fg,
            bg=bg,
            padx=9,
            pady=4,
            highlightthickness=1,
            highlightbackground=palette.border,
        )
        chip.pack(side="left", padx=(0, 6))
        app.dsm_status_chips[criterion.id] = chip


def _render_tabs(app: Any, parent: tk.Misc) -> None:
    palette = app.palette
    row = tk.Frame(parent, bg=palette.bg)
    row.pack(fill="x", pady=(8, 0))
    for tab_id, label in TABS:
        active = tab_id == app.dsm_tab
        button = _btn(
            app,
            row,
            label,
            lambda tid=tab_id: app.set_dsm_tab(tid),
            key=f"dsm_tab_{tab_id}",
            kind="primary" if active else "secondary",
        )
        button.pack(side="left", padx=(0, 6))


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
