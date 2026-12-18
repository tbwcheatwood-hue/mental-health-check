"""Application shell helpers: sidebar, status controls and command palette."""

from __future__ import annotations

import tkinter as tk
from typing import Any

from .. import dsm
from ..instruments import list_instruments

NAV_ITEMS = (
    ("overview", "Overview", "⌂"),
    ("screeners", "Screeners", "≡"),
    ("workbench", "DSM-5-TR Diagnostics", "§"),
    ("trends", "Trends & History", "↗"),
    ("export", "Clinician Summary", "⇩"),
    ("safety", "Crisis & Safety", "✚"),
    ("settings", "Privacy & Settings", "⚙"),
)

SIDEBAR_EXPANDED_WIDTH = 208
SIDEBAR_COLLAPSED_WIDTH = 58


def nav_button_text(key: str, collapsed: bool) -> str:
    for item_key, label, icon in NAV_ITEMS:
        if item_key == key:
            return icon if collapsed else f"{icon}  {label}"
    return key


def build_sidebar(app: Any, parent: tk.Misc) -> tk.Frame:
    """Build the collapsible navigation column in the body's first column."""

    palette = app.palette
    frame = tk.Frame(parent, bg=palette.surface_alt, padx=8, pady=12)
    frame.grid(row=0, column=0, sticky="nsw", padx=(0, 2), pady=(18, 18))
    frame.grid_propagate(True)
    app.sidebar_frame = frame
    app._sidebar_collapsed = False

    toggle = tk.Button(
        frame,
        text="‹  Collapse",
        command=app.toggle_sidebar,
        font=app.fonts["small_bold"],
        relief="flat",
        borderwidth=0,
        highlightthickness=2,
        takefocus=True,
        cursor="hand2",
        bg=palette.surface_alt,
        fg=palette.muted,
        activebackground=palette.accent_soft,
        activeforeground=palette.ink,
        highlightbackground=palette.surface_alt,
        highlightcolor=palette.focus,
        anchor="w",
        padx=6,
        pady=6,
    )
    toggle.pack(fill="x", pady=(0, 8))
    app.sidebar_toggle = toggle

    app.nav_buttons = {}
    for key, label, icon in NAV_ITEMS:
        button = tk.Button(
            frame,
            text=f"{icon}  {label}",
            command=lambda view=key: app.navigate(view),
            font=app.fonts["small_bold"],
            relief="flat",
            borderwidth=0,
            highlightthickness=2,
            takefocus=True,
            cursor="hand2",
            bg=palette.surface_alt,
            fg=palette.ink,
            activebackground=palette.accent_soft,
            activeforeground=palette.ink,
            highlightbackground=palette.surface_alt,
            highlightcolor=palette.focus,
            anchor="w",
            justify="left",
            padx=8,
            pady=8,
        )
        button.pack(fill="x", pady=1)
        button.bind("<Return>", lambda _event, b=button: app._activate_button(b))
        app.nav_buttons[key] = button
    app._refresh_nav_highlight()
    return frame


def add_status_controls(app: Any, header: tk.Misc) -> None:
    """Add the privacy badge, panic wipe and command palette buttons."""

    palette = app.palette
    frame = tk.Frame(header, bg=palette.bg)
    frame.pack(side="right", anchor="center", padx=(0, 10))
    app.status_frame = frame

    app.privacy_badge_text = tk.StringVar(master=app.root, value="")
    badge = tk.Label(
        frame,
        textvariable=app.privacy_badge_text,
        font=app.fonts["small_bold"],
        fg=palette.accent_dark,
        bg=palette.chip_bg,
        padx=10,
        pady=5,
    )
    badge.pack(side="left", padx=(0, 8))
    app.privacy_badge = badge

    search = tk.Button(
        frame,
        text="Search  Ctrl+K",
        command=app.open_command_palette,
        font=app.fonts["small_bold"],
        relief="flat",
        borderwidth=0,
        highlightthickness=2,
        takefocus=True,
        cursor="hand2",
        bg=palette.surface,
        fg=palette.ink,
        activebackground=palette.accent_soft,
        activeforeground=palette.ink,
        highlightbackground=palette.border_strong,
        highlightcolor=palette.focus,
        padx=10,
        pady=6,
    )
    search.pack(side="left", padx=(0, 8))
    search.bind("<Return>", lambda _event: app.open_command_palette() or "break")
    app.extra_buttons["command_palette"] = search

    panic = tk.Button(
        frame,
        text="Panic wipe",
        command=app.panic_wipe,
        font=app.fonts["small_bold"],
        relief="flat",
        borderwidth=0,
        highlightthickness=2,
        takefocus=True,
        cursor="hand2",
        bg=palette.alert_bg,
        fg=palette.alert,
        activebackground=palette.alert_border,
        activeforeground=palette.ink,
        highlightbackground=palette.alert_border,
        highlightcolor=palette.focus,
        padx=10,
        pady=6,
    )
    panic.pack(side="left")
    panic.bind("<Return>", lambda _event: app.panic_wipe() or "break")
    app.extra_buttons["panic_wipe"] = panic
    app.panic_button = panic


def palette_actions() -> tuple[tuple[str, str, str, str], ...]:
    """Return (action_id, label, detail, method_name)."""

    return (
        ("clear_session", "Clear Session", "Discard answers and return to a neutral screen", "reset"),
        ("panic_wipe", "Panic Wipe", "Clear memory, lock the vault and return home", "panic_wipe"),
        ("export_report", "Export Report", "Open the clinician summary export view", "open_export_view"),
        ("toggle_dark", "Toggle Dark Mode", "Switch between light and dark themes", "toggle_dark_mode"),
        ("open_safety_plan", "Open Safety Plan", "Build or review your local safety plan", "open_safety_plan"),
        ("open_settings", "Open Privacy & Settings", "Theme, privacy mode and local PDF link", "open_settings"),
        ("open_screeners", "Open Screeners", "List Stage 1 and validated screeners", "open_screeners"),
        ("open_trends", "Open Trends & History", "Local score trends and shifts", "open_trends"),
        ("start_cross_cutting", "Start Cross-Cutting Check", "Stage 1: 13-domain review of mental systems", "start_cross_cutting"),
        ("start_whodas", "Start Daily Functioning Check", "WHODAS-style functional impact check", "start_whodas"),
    )


def build_palette_items(app: Any) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for instrument in list_instruments():
        items.append(
            {
                "kind": "screener",
                "value": instrument.id,
                "label": f"Start {instrument.title}",
                "detail": instrument.short_name,
                "search": f"{instrument.short_name} {instrument.title} {instrument.home_description}".lower(),
            }
        )
    items.append(
        {
            "kind": "action",
            "value": "start_cross_cutting",
            "label": "Start Cross-Cutting Check",
            "detail": "13 domains",
            "search": "cross cutting stage 1 screener 13 domains".lower(),
        }
    )
    for action_id, label, detail, _method in palette_actions():
        items.append(
            {
                "kind": "action",
                "value": action_id,
                "label": label,
                "detail": detail,
                "search": f"{label} {detail}".lower(),
            }
        )
    for disorder in dsm.load_schema_bundle().disorders:
        items.append(
            {
                "kind": "disorder",
                "value": disorder["id"],
                "label": str(disorder["name"]),
                "detail": f"{disorder.get('icd10_code') or 'no code'} · {disorder['chapter']}",
                "search": dsm.search_text(disorder),
            }
        )
    return items


def filter_palette(items: list[dict[str, Any]], query: str) -> list[dict[str, Any]]:
    needle = (query or "").strip().lower()
    if not needle:
        return items[:40]
    terms = [term for term in needle.split() if term]
    scored: list[tuple[int, int, dict[str, Any]]] = []
    for index, item in enumerate(items):
        haystack = item["search"]
        if not all(term in haystack for term in terms):
            continue
        label = str(item["label"]).lower()
        if str(item.get("value", "")).lower() == needle:
            score = -1
        elif label.startswith(terms[0]):
            score = 0
        elif terms[0] in label:
            score = 1
        else:
            score = 2
        scored.append((score, index, item))
    scored.sort(key=lambda row: (row[0], row[1]))
    return [item for _score, _index, item in scored]


def run_palette_item(app: Any, item: dict[str, Any]) -> None:
    kind = item.get("kind")
    value = item.get("value")
    if kind == "screener":
        app.start_screen(str(value))
    elif kind == "disorder":
        app.navigate("workbench")
        app.open_disorder(str(value))
    elif kind == "action":
        methods = {action_id: method for action_id, _label, _detail, method in palette_actions()}
        method = methods.get(str(value))
        if method and value != "clear_session":
            getattr(app, method)()
        elif value == "clear_session":
            app.reset()


def open_command_palette(app: Any) -> None:
    """Open or focus the Ctrl+K fuzzy command palette."""

    if app.closed:
        return
    existing = getattr(app, "palette_window", None)
    if existing is not None:
        try:
            if existing.winfo_exists():
                existing.lift()
                existing.focus_force()
                return
        except tk.TclError:
            pass
    palette = app.palette
    try:
        app._palette_prev_focus = app.root.focus_get()
    except (tk.TclError, AttributeError):
        app._palette_prev_focus = None
    window = tk.Toplevel(app.root)
    window.title("Command palette")
    window.configure(bg=palette.bg)
    window.transient(app.root)
    window.geometry("640x420")
    window.minsize(420, 280)
    try:
        x = app.root.winfo_rootx() + 120
        y = app.root.winfo_rooty() + 100
        window.geometry(f"+{max(0, x)}+{max(0, y)}")
    except tk.TclError:
        pass
    app.palette_window = window

    tk.Label(
        window,
        text="Jump to a screener, a DSM-5-TR reference entry, an ICD-10-CM code, or an action.",
        font=app.fonts["small"],
        fg=palette.muted,
        bg=palette.bg,
        anchor="w",
        justify="left",
        wraplength=600,
    ).pack(fill="x", padx=14, pady=(12, 6))
    query_var = tk.StringVar(master=window, value="")
    entry = tk.Entry(
        window,
        textvariable=query_var,
        font=app.fonts["body"],
        bg=palette.surface,
        fg=palette.ink,
        insertbackground=palette.ink,
        relief="flat",
        highlightthickness=2,
        highlightbackground=palette.border_strong,
        highlightcolor=palette.focus,
    )
    entry.pack(fill="x", padx=14, pady=(0, 8))

    listbox = tk.Listbox(
        window,
        font=app.fonts["body"],
        bg=palette.surface,
        fg=palette.ink,
        selectbackground=palette.accent,
        selectforeground=palette.on_accent,
        highlightthickness=1,
        highlightbackground=palette.border,
        activestyle="none",
        borderwidth=0,
    )
    listbox.pack(fill="both", expand=True, padx=14, pady=(0, 12))

    all_items = build_palette_items(app)
    app.palette_visible_items = []

    def refresh(*_args: Any) -> None:
        matches = filter_palette(all_items, query_var.get())
        app.palette_visible_items = matches
        listbox.delete(0, "end")
        for item in matches:
            listbox.insert("end", f"{item['label']}  ·  {item['detail']}")
        if matches:
            listbox.selection_clear(0, "end")
            listbox.selection_set(0)
            listbox.activate(0)

    def close(*_args: Any) -> None:
        window_to_close = window
        previous = getattr(app, "_palette_prev_focus", None)
        if hasattr(app, "_close_palette_window"):
            app._close_palette_window()
        else:
            app.palette_window = None
            try:
                window_to_close.destroy()
            except tk.TclError:
                pass
        try:
            if previous is not None and previous.winfo_exists():
                previous.focus_set()
        except (tk.TclError, AttributeError):
            pass

    def activate(*_args: Any) -> None:
        selection = listbox.curselection()
        if not selection:
            return
        items = app.palette_visible_items
        if 0 <= selection[0] < len(items):
            chosen = items[selection[0]]
            close()
            run_palette_item(app, chosen)

    def on_return(_event: Any) -> str:
        activate()
        return "break"

    def move(delta: int) -> None:
        size = listbox.size()
        if size == 0:
            return
        selection = listbox.curselection()
        index = selection[0] if selection else 0
        index = (index + delta) % size
        listbox.selection_clear(0, "end")
        listbox.selection_set(index)
        listbox.activate(index)
        listbox.see(index)

    query_var.trace_add("write", refresh)
    listbox.configure(takefocus=True)
    listbox.bind("<Double-Button-1>", activate)
    listbox.bind("<Return>", on_return)
    listbox.bind("<KP_Enter>", on_return)
    entry.bind("<Return>", on_return)
    entry.bind("<KP_Enter>", on_return)
    entry.bind("<Down>", lambda _e: move(1) or "break")
    entry.bind("<Up>", lambda _e: move(-1) or "break")
    listbox.bind("<Down>", lambda _e: move(1) or "break")
    listbox.bind("<Up>", lambda _e: move(-1) or "break")

    def cycle_focus(next_widget: tk.Misc) -> str:
        try:
            if next_widget.winfo_exists():
                next_widget.focus_set()
        except tk.TclError:
            pass
        return "break"

    entry.bind("<Tab>", lambda _e: cycle_focus(listbox))
    entry.bind("<Shift-Tab>", lambda _e: cycle_focus(listbox))
    listbox.bind("<Tab>", lambda _e: cycle_focus(entry))
    listbox.bind("<Shift-Tab>", lambda _e: cycle_focus(entry))
    entry.bind("<Escape>", lambda _e: close() or "break")
    listbox.bind("<Escape>", lambda _e: close() or "break")
    window.bind("<Escape>", lambda _e: close() or "break")
    window.bind("<Control-k>", lambda _e: close() or "break")
    window.bind("<Control-K>", lambda _e: close() or "break")
    window.protocol("WM_DELETE_WINDOW", lambda: close())

    def on_destroy(event: tk.Event) -> None:
        if event.widget is window and getattr(app, "palette_window", None) is window:
            app.palette_window = None
            app.palette_entry = None
            app.palette_listbox = None
            app.palette_query_var = None
            app.palette_visible_items = []

    window.bind("<Destroy>", on_destroy)
    refresh()
    try:
        entry.focus_set()
    except tk.TclError:
        pass
    app.palette_entry = entry
    app.palette_listbox = listbox
    app.palette_query_var = query_var
