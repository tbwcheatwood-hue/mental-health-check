"""Application shell helpers: sidebar, status controls and command palette."""

from __future__ import annotations

import tkinter as tk
from typing import Any

from .. import dsm
from ..instruments import list_instruments

NAV_ITEMS = (
    ("overview", "Overview", "home"),
    ("screeners", "Screeners", "screeners"),
    ("workbench", "DSM-5-TR Diagnostics", "workbench"),
    ("trends", "Trends & History", "trends"),
    ("export", "Clinician Summary", "export"),
    ("safety", "Crisis & Safety", "safety"),
    ("settings", "Privacy & Settings", "settings"),
)

NAV_GLYPHS = {
    "overview": "⌂",
    "screeners": "≡",
    "workbench": "§",
    "trends": "↗",
    "export": "⇩",
    "safety": "✚",
    "settings": "⚙",
}

SIDEBAR_EXPANDED_WIDTH = 224
SIDEBAR_COLLAPSED_WIDTH = 62


def _token(palette: Any, name: str, fallback: str) -> str:
    value = getattr(palette, name, None)
    return value if isinstance(value, str) and value else fallback


def nav_button_text(key: str, collapsed: bool) -> str:
    for item_key, label, _icon in NAV_ITEMS:
        if item_key == key:
            glyph = NAV_GLYPHS.get(key, "·")
            return glyph if collapsed else f"{glyph}  {label}"
    return key


def _draw_icon(canvas: tk.Canvas, app: Any, name: str, x: int, y: int, *, size: int = 16, color: str | None = None) -> None:
    color = color or _token(app.palette, "text_secondary", getattr(app.palette, "muted", "#9AA5B8"))
    try:
        from .. import icons as icon_lib  # type: ignore

        drawer = getattr(icon_lib, "draw_icon", None)
    except ImportError:
        drawer = None
    if callable(drawer):
        try:
            drawer(canvas, name, x, y, size=size, color=color)
            return
        except (tk.TclError, TypeError, ValueError):
            pass
    glyph = NAV_GLYPHS.get(name, "·")
    try:
        canvas.create_text(x, y, text=glyph, fill=color, font=("TkDefaultFont", max(9, size - 4), "bold"))
    except tk.TclError:
        pass


def build_sidebar(app: Any, parent: tk.Misc) -> tk.Frame:
    """Build the collapsible navigation rail in the body's first column."""

    palette = app.palette
    rail = _token(palette, "rail", palette.surface_alt)
    text = _token(palette, "text_primary", palette.ink)
    secondary = _token(palette, "text_secondary", palette.muted)
    frame = tk.Frame(parent, bg=rail, padx=8, pady=12)
    frame.grid(row=0, column=0, sticky="nsw", padx=(0, 0), pady=(16, 16))
    frame.grid_propagate(True)
    app.sidebar_frame = frame
    app._sidebar_collapsed = False
    app._nav_indicators = {}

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
        bg=rail,
        fg=secondary,
        activebackground=_token(palette, "surface_hover", palette.accent_soft),
        activeforeground=text,
        highlightbackground=rail,
        highlightcolor=palette.focus,
        anchor="w",
        padx=8,
        pady=7,
    )
    toggle.pack(fill="x", pady=(0, 10))
    toggle.bind("<Return>", lambda _event, b=toggle: app._activate_button(b))
    app.sidebar_toggle = toggle

    section = tk.Label(
        frame,
        text="WORKSPACE",
        font=app.fonts["overline"],
        fg=_token(palette, "text_muted", palette.muted),
        bg=rail,
        anchor="w",
    )
    section.pack(fill="x", padx=8, pady=(0, 4))
    app._sidebar_section_labels = [section]

    app.nav_buttons = {}
    for key, label, icon_name in NAV_ITEMS:
        row = tk.Frame(frame, bg=rail)
        row.pack(fill="x", pady=2)
        indicator = tk.Frame(row, bg=rail, width=3, height=26)
        indicator.pack(side="left", fill="y", padx=(0, 5))
        indicator.pack_propagate(False)
        glyph = NAV_GLYPHS.get(key, "·")
        button = tk.Button(
            row,
            text=f"{glyph}  {label}",
            command=lambda view=key: app.navigate(view),
            font=app.fonts["small_bold"],
            relief="flat",
            borderwidth=0,
            highlightthickness=2,
            takefocus=True,
            cursor="hand2",
            bg=rail,
            fg=text,
            activebackground=_token(palette, "surface_hover", palette.accent_soft),
            activeforeground=text,
            highlightbackground=rail,
            highlightcolor=palette.focus,
            anchor="w",
            justify="left",
            padx=8,
            pady=9,
        )
        button.pack(side="left", fill="x", expand=True)
        button.bind("<Return>", lambda _event, b=button: app._activate_button(b))
        app.nav_buttons[key] = button
        app._nav_indicators[key] = indicator

    # Bottom-pinned privacy status pill.
    sp = frame
    privacy_wrap = tk.Frame(
        sp,
        bg=_token(palette, "accent_tint", palette.accent_soft_light),
        highlightthickness=1,
        highlightbackground=_token(palette, "border", palette.border),
        padx=10,
        pady=8,
    )
    privacy_wrap.pack(side="bottom", fill="x", pady=(18, 0))
    app.sidebar_privacy_frame = privacy_wrap
    tk.Label(
        privacy_wrap,
        text="PRIVACY",
        font=app.fonts["overline"],
        fg=_token(palette, "text_muted", palette.muted),
        bg=_token(palette, "accent_tint", palette.accent_soft_light),
        anchor="w",
    ).pack(fill="x")
    privacy = tk.Label(
        privacy_wrap,
        textvariable=app.privacy_badge_text,
        font=app.fonts["small_bold"],
        fg=_token(palette, "accent_dark", palette.accent_dark),
        bg=_token(palette, "accent_tint", palette.accent_soft_light),
        anchor="w",
        justify="left",
        wraplength=150,
    )
    privacy.pack(fill="x", pady=(2, 0))
    app.sidebar_privacy_label = privacy

    refresh_sidebar(app)
    return frame


def refresh_sidebar(app: Any) -> None:
    """Refresh nav hover/active styling and the 3px active indicator pill."""

    if not getattr(app, "nav_buttons", None):
        return
    palette = app.palette
    rail = _token(palette, "rail", palette.surface_alt)
    text = _token(palette, "text_primary", palette.ink)
    secondary = _token(palette, "text_secondary", palette.muted)
    active_bg = _token(palette, "surface_hover", palette.accent_soft)
    screen_to_nav = {
        "home": "overview",
        "question": "screeners",
        "result": "screeners",
        "screeners": "screeners",
        "cross_cutting": "screeners",
        "cross_cutting_result": "screeners",
        "whodas": "screeners",
        "whodas_result": "screeners",
        "stressors": "screeners",
        "cultural": "screeners",
        "workbench": "workbench",
        "trends": "trends",
        "export": "export",
        "safety": "safety",
        "settings": "settings",
        "cross_cutting_result": "screeners",
    }
    active = screen_to_nav.get(getattr(app, "screen", "home"), "overview")
    indicators = getattr(app, "_nav_indicators", {})
    for key, button in app.nav_buttons.items():
        try:
            button.configure(
                bg=active_bg if key == active else rail,
                fg=_token(palette, "accent_dark", palette.accent_dark) if key == active else text,
                activebackground=active_bg,
                activeforeground=text,
                highlightbackground=rail,
                highlightcolor=palette.focus,
            )
        except tk.TclError:
            pass
        indicator = indicators.get(key)
        if indicator is not None:
            try:
                indicator.configure(bg=palette.accent if key == active else rail)
            except tk.TclError:
                pass
    for label in getattr(app, "_sidebar_section_labels", []):
        try:
            label.configure(bg=rail, fg=_token(palette, "text_muted", secondary))
        except tk.TclError:
            pass
    privacy_frame = getattr(app, "sidebar_privacy_frame", None)
    if privacy_frame is not None:
        try:
            privacy_frame.configure(
                bg=_token(palette, "accent_tint", palette.accent_soft_light),
                highlightbackground=_token(palette, "border", palette.border),
            )
        except tk.TclError:
            pass


def add_status_controls(app: Any, header: tk.Misc) -> None:
    """Add the privacy badge, panic wipe and command palette buttons."""

    palette = app.palette
    canvas_bg = _token(palette, "canvas", palette.bg)
    frame = tk.Frame(header, bg=canvas_bg)
    frame.pack(side="right", anchor="center", padx=(0, 10))
    app.status_frame = frame

    app.privacy_badge_text = tk.StringVar(master=app.root, value="")
    badge = tk.Label(
        frame,
        textvariable=app.privacy_badge_text,
        font=app.fonts["small_bold"],
        fg=_token(palette, "accent_dark", palette.accent_dark),
        bg=_token(palette, "accent_tint", palette.chip_bg),
        padx=10,
        pady=5,
        highlightthickness=1,
        highlightbackground=_token(palette, "border", palette.border),
    )
    badge.pack(side="left", padx=(0, 8))
    app.privacy_badge = badge

    search = tk.Button(
        frame,
        text="⌕  Search   Ctrl+K",
        command=app.open_command_palette,
        font=app.fonts["small_bold"],
        relief="flat",
        borderwidth=0,
        highlightthickness=2,
        takefocus=True,
        cursor="hand2",
        bg=_token(palette, "surface", palette.surface),
        fg=_token(palette, "text_primary", palette.ink),
        activebackground=_token(palette, "surface_hover", palette.accent_soft),
        activeforeground=_token(palette, "text_primary", palette.ink),
        highlightbackground=_token(palette, "border_strong", palette.border_strong),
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
        bg=canvas_bg,
        fg=palette.alert,
        activebackground=palette.alert_bg,
        activeforeground=palette.alert,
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
    """Open or focus the floating Ctrl+K fuzzy command palette."""

    if app.closed:
        return
    existing = getattr(app, "palette_window", None)
    if existing is not None:
        try:
            if existing.winfo_exists():
                existing.lift()
                existing.focus_force()
                if app.palette_entry is not None:
                    app.palette_entry.focus_set()
                return
        except tk.TclError:
            pass

    palette = app.palette
    previous = app.root.focus_get() if hasattr(app.root, "focus_get") else None
    app._palette_prev_focus = previous

    # Dim backdrop floating behind the centered modal.
    backdrop = tk.Toplevel(app.root)
    backdrop.overrideredirect(True)
    backdrop.configure(bg="#000000")
    try:
        backdrop.attributes("-alpha", 0.35)
        backdrop.geometry(
            f"{max(1, app.root.winfo_screenwidth())}x{max(1, app.root.winfo_screenheight())}+0+0"
        )
    except tk.TclError:
        pass
    app._palette_backdrop = backdrop

    window = tk.Toplevel(app.root)
    window.withdraw()
    window.title("Command palette")
    window.configure(bg=_token(palette, "modal", palette.surface))
    window.transient(app.root)
    window.overrideredirect(True)
    window.configure(highlightthickness=1, highlightbackground=_token(palette, "border_strong", palette.border_strong))
    app.palette_window = window

    width, height = 680, 540
    try:
        root_w = max(1, app.root.winfo_width())
        root_h = max(1, app.root.winfo_height())
        root_x = app.root.winfo_rootx()
        root_y = app.root.winfo_rooty()
        if root_w <= 1 or root_h <= 1:
            root_x, root_y = 40, 40
        x = root_x + max(0, (root_w - width) // 2)
        y = root_y + max(0, (root_h - height) // 3)
    except tk.TclError:
        x, y = 80, 80
    window.geometry(f"{width}x{height}+{x}+{y}")

    shell = tk.Frame(window, bg=_token(palette, "modal", palette.surface), padx=18, pady=16)
    shell.pack(fill="both", expand=True)

    heading = tk.Frame(shell, bg=_token(palette, "modal", palette.surface))
    heading.pack(fill="x", pady=(0, 10))
    tk.Label(
        heading,
        text="COMMAND PALETTE",
        font=app.fonts["overline"],
        fg=_token(palette, "text_muted", palette.muted),
        bg=_token(palette, "modal", palette.surface),
        anchor="w",
    ).pack(side="left")
    tk.Label(
        heading,
        text="Esc",
        font=app.fonts["kbd"] if "kbd" in app.fonts else app.fonts["small_bold"],
        fg=_token(palette, "text_secondary", palette.muted),
        bg=_token(palette, "modal", palette.surface),
        padx=8,
        pady=2,
        highlightthickness=1,
        highlightbackground=_token(palette, "border", palette.border),
    ).pack(side="right")

    search_row = tk.Frame(
        shell,
        bg=_token(palette, "surface", palette.surface),
        highlightthickness=1,
        highlightbackground=_token(palette, "border_strong", palette.border_strong),
    )
    search_row.pack(fill="x", pady=(0, 12))
    tk.Label(
        search_row,
        text="⌕",
        font=app.fonts["page_title"],
        fg=_token(palette, "text_secondary", palette.muted),
        bg=_token(palette, "surface", palette.surface),
        padx=10,
    ).pack(side="left")
    query_var = tk.StringVar(master=app.root, value="")
    app.palette_query_var = query_var
    entry = tk.Entry(
        search_row,
        textvariable=query_var,
        font=app.fonts["h2"],
        relief="flat",
        borderwidth=0,
        bg=_token(palette, "surface", palette.surface),
        fg=_token(palette, "text_primary", palette.ink),
        insertbackground=_token(palette, "text_primary", palette.ink),
        highlightthickness=0,
        takefocus=True,
    )
    entry.pack(side="left", fill="x", expand=True, padx=(0, 10), pady=12)
    app.palette_entry = entry

    listbox = tk.Listbox(
        shell,
        font=app.fonts["body"],
        bg=_token(palette, "surface", palette.surface),
        fg=_token(palette, "text_primary", palette.ink),
        selectbackground=_token(palette, "accent_tint", palette.accent_soft_selected),
        selectforeground=_token(palette, "accent_dark", palette.accent_dark),
        highlightthickness=0,
        activestyle="none",
        borderwidth=0,
        selectmode="browse",
    )
    listbox.pack(fill="both", expand=True)
    app.palette_listbox = listbox

    footer = tk.Frame(shell, bg=_token(palette, "modal", palette.surface))
    footer.pack(fill="x", pady=(10, 0))
    tk.Label(
        footer,
        text="Enter select   ·   ↑ ↓ move   ·   Screener, action, or DSM-5-TR entry",
        font=app.fonts["small"],
        fg=_token(palette, "text_muted", palette.muted),
        bg=_token(palette, "modal", palette.surface),
        anchor="w",
    ).pack(side="left")

    all_items = build_palette_items(app)
    app.palette_visible_items = []

    def refresh(*_args: Any) -> None:
        matches = filter_palette(all_items, query_var.get())
        app.palette_visible_items = matches
        listbox.delete(0, "end")
        for item in matches:
            category = str(item.get("kind", "item")).capitalize()
            listbox.insert("end", f"  {category}   ·   {item['label']}   ·   {item['detail']}")
        if matches:
            listbox.selection_clear(0, "end")
            listbox.selection_set(0)
            listbox.activate(0)

    def close(*_args: Any) -> None:
        previous_focus = getattr(app, "_palette_prev_focus", None)
        if hasattr(app, "_close_palette_window"):
            app._close_palette_window()
        else:
            app.palette_window = None
            try:
                window.destroy()
            except tk.TclError:
                pass
        try:
            if previous_focus is not None and previous_focus.winfo_exists():
                previous_focus.focus_set()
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

    trace_id: list[str | None] = [None]

    def cleanup(*_args: Any) -> None:
        nonlocal trace_id
        if trace_id[0] is not None:
            try:
                query_var.trace_remove("write", trace_id[0])
            except (tk.TclError, ValueError):
                pass
            trace_id[0] = None
        backdrop_widget = getattr(app, "_palette_backdrop", None)
        if backdrop_widget is not None:
            try:
                if backdrop_widget.winfo_exists():
                    backdrop_widget.destroy()
            except tk.TclError:
                pass
        if getattr(app, "_palette_backdrop", None) is backdrop_widget:
            app._palette_backdrop = None
        if getattr(app, "palette_window", None) is window:
            app.palette_window = None
            app.palette_entry = None
            app.palette_listbox = None

    try:
        trace_id[0] = query_var.trace_add("write", refresh)
    except (AttributeError, tk.TclError):
        trace_id[0] = None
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
    window.bind("<Escape>", close)
    entry.bind("<Escape>", lambda _e: close() or "break")
    listbox.bind("<Escape>", lambda _e: close() or "break")
    window.protocol("WM_DELETE_WINDOW", close)
    window.bind("<Destroy>", cleanup, add="+")

    refresh()
    window.deiconify()
    try:
        window.lift()
        window.focus_force()
        entry.focus_set()
    except tk.TclError:
        pass
