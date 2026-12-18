"""Calm, keyboard-accessible Tk interface for Mental Health Check.

This module contains no scoring logic. All scores and result text come from
``screening.Session``. In the default Ephemeral Session Mode, answers live only
in memory. Nothing here opens network connections, logs answers, or sends data.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk
from typing import Any, Callable, Iterable

from .. import adaptive, dsm, reports, storage
from ..instruments import list_instruments
from ..screening import IncompleteScreenError, Session
from . import layout
from .theme import (
    FONT_SCALES,
    get_palette,
    scaled_fonts,
)
from .views import (
    dashboard,
    dsm_workbench,
    export_view,
    safety_view,
    screening_flow,
    settings as settings_view,
    trends as trends_view,
)
from .widgets import crisis as crisis_widget
from .widgets.charts import draw_severity_gauge

APP_NAME = "Mental Health Check"
BRAND_OVERLINE = "PRIVATE  ·  OFFLINE  ·  ADULTS 18+"

FOOTER_NOTE = (
    "Screening aid only. Not a diagnosis. "
    "Only a qualified healthcare professional can assess your health."
)
RELEASE_NOTE = (
    "Pre-release · requires review by a qualified clinician before public release."
)
HOME_INTRO = (
    "Choose one short screening. Each asks two questions about the last 2 weeks, "
    "then shows one clear result. The screens are separate. They do not diagnose "
    "a condition."
)
PRIVACY_HEADING = "Your answers stay private"
PRIVACY_BODY = (
    "They stay in memory on this device only. Nothing is sent or saved.\n"
    "No account, no tracking, no AI."
)
QUESTION_HINT_INCOMPLETE = (
    "Answer both questions to see your result. "
    "A skipped answer is not counted as zero."
)
QUESTION_HINT_COMPLETE = "Both questions answered. Select Show result to see your score."
CALCULATION_EXPLANATION = (
    "Each answer scores 0 to 3. The two answers are added for a total out of 6. "
    "A score of 3 or higher is at or above the follow-up threshold; a score of "
    "0 to 2 is below it."
)
RESULT_NOTE = "This is a screening result, not a diagnosis."

URGENT_HELP_TEXT = (
    "Urgent help\n"
    "Do not wait for a score. Neither questionnaire assesses immediate safety.\n"
    "United States\n"
    "Call or text 988\n"
    "For crisis support.\n"
    "Call 911\n"
    "For immediate physical danger.\n"
    "These are U.S. numbers. Outside the United States, contact your local "
    "emergency or crisis service."
)

# Warm paper, deep teal, soft sage. Amber is used only for the urgent-help panel.
BG = "#F4F1EA"
SURFACE = "#FFFDF9"
INK = "#1D2B2A"
MUTED = "#52635F"
TEAL = "#1F5B54"
TEAL_DARK = "#164540"
TEAL_HOVER = "#287168"
SAGE = "#DDE9E2"
SAGE_LIGHT = "#EEF4F0"
SAGE_SELECTED = "#D4E6DC"
BORDER = "#D7D2C7"
BORDER_STRONG = "#B8B2A5"
FOCUS = "#1565A8"
DISABLED_BG = "#E4E0D7"
DISABLED_FG = "#777E79"
URGENT_BG = "#FFF5E5"
URGENT_BORDER = "#E5C595"
AMBER_DARK = "#7A421A"
AMBER_BODY = "#4A3524"
RESULT_BG = "#EDF4EF"
RESULT_BORDER = "#C4D8CC"
RESULT_ACCENT = "#2C6E63"


def _pick_font(root: tk.Misc, candidates: Iterable[str], fallback: str) -> str:
    try:
        available = set(tkfont.families(root))
    except tk.TclError:
        return fallback
    for name in candidates:
        if name in available:
            return name
    return fallback


def _stringify_line(line: Any) -> str:
    if isinstance(line, (tuple, list)) and len(line) == 2:
        return f"{line[0]}: {line[1]}"
    return str(line)


def source_display_lines(instrument: Any) -> tuple[str, ...]:
    """Return readable source lines without touching the network.

    The scoring core owns the source metadata. This helper accepts its display
    helper when present and otherwise formats the documented fields.
    """

    source = getattr(instrument, "source", None)
    if source is None:
        return ("Source details are not available.",)

    if isinstance(source, str):
        return tuple(line.strip() for line in source.splitlines() if line.strip())

    if isinstance(source, dict):
        return tuple(f"{key}: {value}" for key, value in source.items() if value)

    for attribute in (
        "display_lines",
        "format_lines",
        "as_lines",
        "lines",
        "display_text",
        "text",
    ):
        value = getattr(source, attribute, None)
        if value is None:
            continue
        try:
            lines = value() if callable(value) else value
        except TypeError:
            continue
        if isinstance(lines, str):
            lines = lines.splitlines()
        if lines:
            cleaned = tuple(
                _stringify_line(line).strip()
                for line in lines
                if _stringify_line(line).strip()
            )
            if cleaned:
                return cleaned

    field_labels = (
        ("instrument", "Instrument"),
        ("version", "Version"),
        ("form_citation", "Source form"),
        ("form_url", "Form URL"),
        ("validation_citation", "Validation"),
        ("validation_url", "Validation URL"),
        ("attribution", "Attribution"),
        ("reuse_terms", "Reuse terms"),
        ("reuse_source", "Reuse source"),
        ("scoring_note", "Scoring"),
        ("wording_note", "Wording note"),
    )
    lines: list[str] = []
    for attribute, label in field_labels:
        value = getattr(source, attribute, None)
        if not value:
            continue
        if isinstance(value, (tuple, list)):
            for item in value:
                if item:
                    lines.append(_stringify_line(item))
        else:
            lines.append(f"{label}: {value}")
    if not lines:
        fallback = str(source).strip()
        return (fallback,) if fallback and fallback != "None" else (
            "Source details are not available.",
        )
    return tuple(lines)


class App:
    """The single-window desktop application."""

    def __init__(self, root: tk.Misc) -> None:
        self.root = root
        self.closed = False
        self.session = Session()
        self.screen = "home"

        self.buttons: dict[str, tk.Button] = {}
        self.question_vars: dict[int, tk.IntVar] = {}
        self.option_buttons: dict[int, list[tuple[tk.Radiobutton, Any]]] = {}

        self.result_text = tk.StringVar(master=self.root, value="")
        self.copy_preview_text = tk.StringVar(master=self.root, value="")
        self.urgent_help_text = tk.StringVar(master=self.root, value=URGENT_HELP_TEXT)
        self.question_hint_text = tk.StringVar(master=self.root, value="")
        self.copy_status_text = tk.StringVar(master=self.root, value="")

        self.source_lines: tuple[str, ...] = ()
        self.calculation_lines: tuple[str, ...] = ()
        self.result_label: tk.Label | None = None
        self.result_card: tk.Frame | None = None
        self.submit_button: tk.Button | None = None
        self.back_button: tk.Button | None = None
        self.home_button: tk.Button | None = None
        self.retake_button: tk.Button | None = None
        self.calculation_button: tk.Button | None = None
        self.source_button: tk.Button | None = None
        self.copy_preview_button: tk.Button | None = None
        self.copy_confirm_button: tk.Button | None = None
        self.copy_cancel_button: tk.Button | None = None
        self.copy_preview_label: tk.Label | None = None
        self.calculation_panel: tk.Frame | None = None
        self.source_panel: tk.Frame | None = None
        self.copy_panel: tk.Frame | None = None
        self.urgent_help_frame: tk.Frame | None = None
        self.urgent_help_labels: list[tk.Label] = []

        self._show_calculation = False
        self._show_source = False
        self._copy_preview_open = False
        self._pending_focus: str | None = "start_phq2"
        self._wheel_bound = False

        # ---------------------------------------------------- upgraded state
        self.palette = get_palette("light")
        self.theme_name = "light"
        self.font_scale_name = "normal"
        self.reduced_motion = False
        self.extra_buttons: dict[str, tk.Button] = {}
        self.nav_buttons: dict[str, tk.Button] = {}
        self._sidebar_collapsed = False
        self._closing_guard = False

        # Local-only storage. Ephemeral is the default and never writes.
        self.store: Any = storage.EphemeralStore()
        self.vault: storage.Vault | None = None
        self.vault_path = storage.default_vault_path()
        self.pdf_index_base = None
        self.pdf_index = dsm.load_pdf_index()

        # Stage 1 / functioning / context state
        self.cc_state: dict[str, int | None] = {
            item_id: None for _domain, item_id, _text in adaptive.cross_cutting_items()
        }
        self.cc_result: adaptive.CrossCuttingResult | None = None
        self.cc_show_result = False
        self.cross_vars: dict[str, tk.IntVar] = {}
        self.cross_buttons: dict[str, list[tuple[tk.Radiobutton, int]]] = {}
        self.cc_hint_text = tk.StringVar(master=self.root, value="")
        self.cc_submit_button: tk.Button | None = None
        self.whodas_state: dict[str, int | None] = {
            item_id: None for _domain, item_id, _text in adaptive.whodas_items()
        }
        self.whodas_result: adaptive.WhodasResult | None = None
        self.whodas_show_result = False
        self.whodas_vars: dict[str, tk.IntVar] = {}
        self.whodas_buttons: dict[str, list[tuple[tk.Radiobutton, int]]] = {}
        self.whodas_hint_text = tk.StringVar(master=self.root, value="")
        self.whodas_submit_button: tk.Button | None = None
        self.stressor_tags: list[str] = []
        self.stressor_vars: dict[str, tk.BooleanVar] = {}
        self.session_notes = ""
        self.med_note = ""
        self.cultural_responses: dict[str, str] = {}
        self.cultural_vars: dict[str, tk.StringVar] = {}
        self.context_status_text = tk.StringVar(master=self.root, value="")

        # DSM workbench state
        self.dsm_selected: str | None = None
        self.dsm_tab = "criteria"
        self.dsm_query = ""
        self.dsm_filter_flags: set[str] = set()
        self.dsm_age_filter: str | None = None
        self.dsm_age_text = ""
        self.dsm_work: dict[str, dict[str, Any]] = {}
        self.dsm_hints: dict[str, dict[str, Any]] = {}
        self.dsm_current_eval: Any = None
        self.dsm_entries_cache: list[dict[str, Any]] = []

        # Safety, crisis and export state
        self.safety_plan: dict[str, str] = {}
        self.safety_plan_entries: dict[str, tk.Text] = {}
        self.safety_flag = False
        self.safety_var: tk.BooleanVar | None = None
        self.crisis_reasons: tuple[str, ...] = ()
        self.crisis_acknowledged = False
        self.crisis_banner_frame: tk.Frame | None = None
        self.last_results: dict[str, Any] = {}
        self.focus_mode = False
        self.focus_index = 0
        self.export_status_text = tk.StringVar(master=self.root, value="")
        self.vault_status_text = tk.StringVar(master=self.root, value="")
        self.pdf_status_text = tk.StringVar(master=self.root, value="")
        self.safety_status_text = tk.StringVar(master=self.root, value="")
        self.privacy_badge_text = tk.StringVar(master=self.root, value="")
        self.overview_summary_text = tk.StringVar(master=self.root, value="")
        self.palette_window: tk.Toplevel | None = None

        self._setup_fonts()
        self._setup_root()
        self._setup_ttk()
        self._build_shell()
        self.render()

    # ------------------------------------------------------------------ setup
    def _setup_fonts(self) -> None:
        sans = _pick_font(
            self.root,
            ("Inter", "Noto Sans", "Ubuntu", "Cantarell", "DejaVu Sans", "Liberation Sans"),
            "TkDefaultFont",
        )
        serif = _pick_font(
            self.root,
            ("Noto Serif", "Source Serif 4", "DejaVu Serif", "Liberation Serif", "Times"),
            sans,
        )
        self.fonts: dict[str, Any] = {
            "brand": (sans, 9, "bold"),
            "brand_title": (serif, 21, "bold"),
            "overline": (sans, 9, "bold"),
            "display": (serif, 29, "bold"),
            "page_title": (serif, 26, "bold"),
            "card_title": (serif, 18, "bold"),
            "result": (serif, 21, "bold"),
            "question": (sans, 13, "bold"),
            "prompt": (sans, 14, "bold"),
            "h2": (sans, 15, "bold"),
            "h3": (sans, 12, "bold"),
            "body": (sans, 12),
            "body_bold": (sans, 12, "bold"),
            "small": (sans, 10),
            "small_bold": (sans, 10, "bold"),
            "button": (sans, 11, "bold"),
            "option": (sans, 12),
            "option_bold": (sans, 12, "bold"),
            "urgent_title": (serif, 20, "bold"),
            "urgent_big": (sans, 16, "bold"),
        }
        self.fonts = scaled_fonts(self.fonts, FONT_SCALES.get(self.font_scale_name, 1.0))

    def _setup_root(self) -> None:
        self.root.title(APP_NAME)
        self.root.configure(bg=BG)
        self.root.minsize(960, 680)
        width, height = 1120, 760
        try:
            screen_w = self.root.winfo_screenwidth()
            screen_h = self.root.winfo_screenheight()
        except tk.TclError:
            screen_w, screen_h = width, height
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2 - 24)
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.bind("<Control-k>", self._on_command_palette_key)
        self.root.bind("<Control-K>", self._on_command_palette_key)
        self.root.bind("<Control-Shift-W>", self._on_panic_key)
        self.root.bind("<Control-Shift-w>", self._on_panic_key)
        self.root.bind("<Control-Shift-w>", self._on_panic_key)

    def _setup_ttk(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Calm.Vertical.TScrollbar",
            background=BORDER_STRONG,
            troughcolor=BG,
            bordercolor=BG,
            darkcolor=BORDER_STRONG,
            lightcolor=BORDER_STRONG,
            arrowcolor=TEAL,
            relief="flat",
            gripcount=0,
            arrowsize=12,
            width=10,
        )
        style.map(
            "Calm.Vertical.TScrollbar",
            background=[("active", TEAL), ("pressed", TEAL_DARK)],
        )

    def _build_shell(self) -> None:
        self.shell = tk.Frame(self.root, bg=self.palette.bg)
        self.shell.pack(fill="both", expand=True)
        self.shell.grid_rowconfigure(0, weight=0)
        self.shell.grid_rowconfigure(1, weight=0)
        self.shell.grid_rowconfigure(2, weight=1)
        self.shell.grid_columnconfigure(0, weight=1)
        self._build_masthead()
        self.banner_slot = tk.Frame(self.shell, bg=self.palette.bg)
        self.banner_slot.grid(row=1, column=0, sticky="ew")
        self._build_body()
        self._update_crisis_banner()
        self._update_privacy_badge()

    def _build_masthead(self) -> None:
        wrapper = tk.Frame(self.shell, bg=BG)
        wrapper.grid(row=0, column=0, sticky="ew")
        rule = tk.Frame(wrapper, bg=BORDER, height=1)
        rule.pack(side="bottom", fill="x")
        header = tk.Frame(wrapper, bg=BG, padx=34, pady=13)
        header.pack(fill="x")

        brand = tk.Frame(header, bg=BG)
        brand.pack(side="left", anchor="w")
        tk.Label(
            brand,
            text=BRAND_OVERLINE,
            font=self.fonts["brand"],
            fg=TEAL,
            bg=BG,
            anchor="w",
        ).pack(anchor="w")
        tk.Label(
            brand,
            text=APP_NAME,
            font=self.fonts["brand_title"],
            fg=INK,
            bg=BG,
            anchor="w",
        ).pack(anchor="w", pady=(2, 0))

        self.reset_button = self._make_button(
            header, "Reset", self.reset, kind="secondary", key="reset", padx=16, pady=8
        )
        self.reset_button.pack(side="right", anchor="center")
        layout.add_status_controls(self, header)

    def _build_body(self) -> None:
        self.body = tk.Frame(self.shell, bg=BG)
        self.body.grid(row=2, column=0, sticky="nsew")
        self.body.grid_rowconfigure(0, weight=1)
        self.body.grid_columnconfigure(0, weight=0)
        self.body.grid_columnconfigure(1, weight=1)
        self.body.grid_columnconfigure(2, weight=0)

        layout.build_sidebar(self, self.body)

        self.main_wrap = tk.Frame(self.body, bg=BG)
        self.main_wrap.grid(row=0, column=1, sticky="nsew")
        self.main_wrap.grid_rowconfigure(0, weight=1)
        self.main_wrap.grid_columnconfigure(0, weight=1)
        # Reserve the scrollbar gutter so showing or hiding it does not reflow text.
        self.main_wrap.grid_columnconfigure(1, minsize=18)

        self.canvas = tk.Canvas(
            self.main_wrap, bg=BG, highlightthickness=0, borderwidth=0, takefocus=False
        )
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.scrollbar = ttk.Scrollbar(
            self.main_wrap,
            orient="vertical",
            command=self.canvas.yview,
            style="Calm.Vertical.TScrollbar",
        )
        self.scrollbar.grid(row=0, column=1, sticky="ns", padx=(2, 6), pady=(16, 16))
        self._scrollbar_visible = True
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.main = tk.Frame(self.canvas, bg=BG)
        self._canvas_window = self.canvas.create_window(
            (0, 0), window=self.main, anchor="nw"
        )
        self.main.bind("<Configure>", self._on_main_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind("<Enter>", self._bind_mousewheel)
        self.canvas.bind("<Leave>", self._unbind_mousewheel)

        self._build_urgent_panel()

    def _build_urgent_panel(self) -> None:
        panel = tk.Frame(
            self.body,
            bg=URGENT_BG,
            highlightthickness=1,
            highlightbackground=URGENT_BORDER,
            highlightcolor=URGENT_BORDER,
            padx=20,
            pady=18,
            width=296,
        )
        panel.grid(row=0, column=2, sticky="new", padx=(2, 24), pady=(28, 24))
        self.urgent_help_frame = panel
        labels: list[tk.Label] = []

        def add_label(text: str, pady: Any = 0, **kwargs: Any) -> tk.Label:
            label = tk.Label(panel, text=text, bg=URGENT_BG, justify="left", anchor="w", **kwargs)
            label.pack(fill="x", pady=pady)
            labels.append(label)
            return label

        accent = tk.Frame(panel, bg="#C98A4B", height=4, width=40)
        accent.pack(anchor="w", pady=(0, 10))
        accent.pack_propagate(False)
        add_label("Urgent help", font=self.fonts["urgent_title"], fg=AMBER_DARK)
        add_label(
            "Do not wait for a score.",
            font=self.fonts["body_bold"],
            fg=AMBER_DARK,
            pady=(10, 2),
        )
        add_label(
            "Neither questionnaire assesses immediate safety.",
            font=self.fonts["body"],
            fg=AMBER_BODY,
            wraplength=244,
        )
        divider = tk.Frame(panel, bg=URGENT_BORDER, height=1)
        divider.pack(fill="x", pady=12)
        add_label("United States", font=self.fonts["overline"], fg=AMBER_DARK)
        add_label(
            "Call or text 988",
            font=self.fonts["urgent_big"],
            fg=INK,
            pady=(8, 0),
        )
        add_label("For crisis support.", font=self.fonts["body"], fg=AMBER_BODY)
        add_label("Call 911", font=self.fonts["urgent_big"], fg=INK, pady=(12, 0))
        add_label(
            "For immediate physical danger.", font=self.fonts["body"], fg=AMBER_BODY
        )
        add_label(
            "These are U.S. numbers. Outside the United States, contact your local "
            "emergency or crisis service.",
            font=self.fonts["small"],
            fg=AMBER_BODY,
            wraplength=244,
            pady=(14, 0),
        )
        self.urgent_help_labels = labels

    # --------------------------------------------------------------- utilities
    def _make_button(
        self,
        parent: tk.Misc,
        text: str,
        command: Callable[[], Any],
        kind: str = "primary",
        key: str | None = None,
        padx: int = 18,
        pady: int = 10,
        anchor: str = "center",
    ) -> tk.Button:
        button = tk.Button(
            parent,
            text=text,
            command=command,
            font=self.fonts["button"],
            relief="flat",
            borderwidth=0,
            highlightthickness=2,
            takefocus=True,
            cursor="hand2",
            padx=padx,
            pady=pady,
            anchor=anchor,
            justify="left",
        )
        self._style_button(button, kind, enabled=True)
        if kind == "ghost":
            button.configure(anchor="w")
        button.bind("<Return>", lambda _event, b=button: self._activate_button(b))
        button.bind("<KP_Enter>", lambda _event, b=button: self._activate_button(b))
        setattr(button, "_calm_kind", kind)
        if key is not None:
            self.buttons[key] = button
        return button

    def _style_button(self, button: tk.Button, kind: str, enabled: bool) -> None:
        if not enabled:
            button.configure(
                state="disabled",
                cursor="arrow",
                takefocus=False,
                bg=DISABLED_BG,
                fg=DISABLED_FG,
                disabledforeground=DISABLED_FG,
                activebackground=DISABLED_BG,
                activeforeground=DISABLED_FG,
                highlightbackground=DISABLED_BG,
                highlightcolor=DISABLED_BG,
            )
            return
        if kind == "primary":
            button.configure(
                state="normal",
                cursor="hand2",
                takefocus=True,
                bg=TEAL,
                fg="#FFFFFF",
                activebackground=TEAL_HOVER,
                activeforeground="#FFFFFF",
                highlightbackground=TEAL,
                highlightcolor=FOCUS,
            )
        elif kind == "ghost":
            button.configure(
                state="normal",
                cursor="hand2",
                takefocus=True,
                bg=BG,
                fg=TEAL,
                activebackground=SAGE_LIGHT,
                activeforeground=TEAL_DARK,
                highlightbackground=BG,
                highlightcolor=FOCUS,
            )
        else:
            button.configure(
                state="normal",
                cursor="hand2",
                takefocus=True,
                bg=SURFACE,
                fg=INK,
                activebackground=SAGE_LIGHT,
                activeforeground=INK,
                highlightbackground=BORDER_STRONG,
                highlightcolor=FOCUS,
            )

    @staticmethod
    def _activate_button(button: tk.Button) -> str:
        try:
            if str(button.cget("state")) != "disabled":
                button.invoke()
        except tk.TclError:
            pass
        return "break"

    def _set_button_enabled(self, button: tk.Button, enabled: bool) -> None:
        kind = getattr(button, "_calm_kind", "primary")
        self._style_button(button, kind, enabled)

    def _make_page(self) -> tk.Frame:
        page = tk.Frame(self.main, bg=BG, padx=32, pady=18)
        page.pack(fill="both", expand=True)
        return page

    @staticmethod
    def _responsive_wrap(
        label: tk.Label,
        container: tk.Misc,
        margin: int = 0,
        width_fn: Callable[[int], int] | None = None,
    ) -> None:
        """Keep a label's wrap length in step with its stable page container.

        Bind this to the page, not to a parent whose width is sized by the
        label itself; that can oscillate during Tk's idle geometry pass.
        """

        last_width: list[int | None] = [None]

        def adjust(event: tk.Event) -> None:
            # An unmapped/withdrawn page has no stable constraint width; letting
            # wraplength drive its width would oscillate in Tk's geometry pass.
            if not container.winfo_viewable():
                return
            if width_fn is not None:
                new_width = width_fn(int(event.width))
            else:
                new_width = int(event.width) - margin
            new_width = max(160, new_width)
            if last_width[0] == new_width:
                return
            last_width[0] = new_width
            try:
                if label.winfo_exists():
                    label.configure(wraplength=new_width)
            except tk.TclError:
                pass

        container.bind("<Configure>", adjust, add="+")

    def _on_main_configure(self, _event: tk.Event) -> None:
        try:
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
            self._update_scrollbar_visibility()
        except tk.TclError:
            pass

    def _on_canvas_configure(self, event: tk.Event) -> None:
        try:
            self.canvas.itemconfigure(self._canvas_window, width=event.width)
            self._update_scrollbar_visibility()
        except tk.TclError:
            pass

    def _update_scrollbar_visibility(self) -> None:
        """Show the scrollbar only when the current page overflows."""

        try:
            height = self.canvas.winfo_height()
            needed = self.main.winfo_reqheight()
        except tk.TclError:
            return
        if height <= 1:
            return
        show = needed > height + 2
        if show == self._scrollbar_visible:
            return
        if show:
            self.scrollbar.grid()
        else:
            self.scrollbar.grid_remove()
        self._scrollbar_visible = show

    def _bind_mousewheel(self, _event: tk.Event) -> None:
        if self._wheel_bound:
            return
        self.root.bind_all("<MouseWheel>", self._on_mousewheel, add="+")
        self.root.bind_all("<Button-4>", self._on_mousewheel, add="+")
        self.root.bind_all("<Button-5>", self._on_mousewheel, add="+")
        self._wheel_bound = True

    def _unbind_mousewheel(self, _event: tk.Event) -> None:
        if not self._wheel_bound:
            return
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.root.unbind_all(sequence)
        self._wheel_bound = False

    def _on_mousewheel(self, event: tk.Event) -> None:
        try:
            if getattr(event, "num", None) == 4:
                delta = -1
            elif getattr(event, "num", None) == 5:
                delta = 1
            else:
                delta = -1 if int(getattr(event, "delta", 0)) > 0 else 1
            self.canvas.yview_scroll(delta * 3, "units")
        except (tk.TclError, ValueError):
            pass

    def _bind_focus_scroll(self, widget: tk.Misc) -> None:
        try:
            widget.bind("<FocusIn>", self._on_child_focus, add="+")
        except tk.TclError:
            pass
        for child in widget.winfo_children():
            self._bind_focus_scroll(child)

    def _on_child_focus(self, event: tk.Event) -> None:
        target = event.widget
        if not isinstance(target, tk.Misc):
            return
        try:
            self.root.after_idle(lambda w=target: self._ensure_visible(w))
        except tk.TclError:
            pass

    def _ensure_visible(self, widget: tk.Misc) -> None:
        try:
            if self.closed or not widget.winfo_exists():
                return
            self.root.update_idletasks()
            canvas_top = self.canvas.winfo_rooty()
            canvas_height = self.canvas.winfo_height()
            total = max(1, self.main.winfo_height())
            if total <= canvas_height or canvas_height <= 1:
                return
            top = widget.winfo_rooty()
            bottom = top + widget.winfo_height()
            current = self.canvas.yview()[0] * total
            margin = 16
            if top < canvas_top + margin:
                current -= canvas_top + margin - top
            elif bottom > canvas_top + canvas_height - margin:
                current += bottom - (canvas_top + canvas_height - margin)
            current = max(0, min(current, total - canvas_height))
            self.canvas.yview_moveto(current / total)
        except tk.TclError:
            pass

    # -------------------------------------------------------------- rendering
    def render(self) -> None:
        if self.closed:
            return
        for child in self.main.winfo_children():
            child.destroy()

        # Keep the persistent Reset button; all other buttons belong to a page.
        self.buttons = {"reset": self.reset_button}
        self.question_vars = {}
        self.option_buttons = {}
        self.question_hint_text.set("")
        self.source_lines = ()
        self.calculation_lines = ()
        self.result_label = None
        self.result_card = None
        self.submit_button = None
        self.back_button = None
        self.home_button = None
        self.retake_button = None
        self.calculation_button = None
        self.source_button = None
        self.copy_preview_button = None
        self.copy_confirm_button = None
        self.copy_cancel_button = None
        self.copy_preview_label = None
        self.calculation_panel = None
        self.source_panel = None
        self.copy_panel = None

        valid_screens = (
            "home", "question", "result", "screeners", "cross_cutting",
            "cross_cutting_result", "whodas", "whodas_result", "stressors",
            "cultural", "workbench", "trends", "export", "safety", "settings",
        )
        if self.screen not in valid_screens:
            self.screen = "home"
            self.result_text.set("")

        if self.screen == "question":
            self._render_question()
        elif self.screen == "result":
            self._render_result()
        elif self.screen == "screeners":
            screening_flow.render_screeners(self, self._make_page())
        elif self.screen == "cross_cutting":
            screening_flow.render_cross_cutting(self, self._make_page())
        elif self.screen == "cross_cutting_result":
            screening_flow.render_cross_cutting_result(self, self._make_page())
        elif self.screen == "whodas":
            screening_flow.render_whodas(self, self._make_page())
        elif self.screen == "whodas_result":
            screening_flow.render_whodas_result(self, self._make_page())
        elif self.screen == "stressors":
            screening_flow.render_stressors(self, self._make_page())
        elif self.screen == "cultural":
            screening_flow.render_cultural(self, self._make_page())
        elif self.screen == "workbench":
            dsm_workbench.render(self, self._make_page())
        elif self.screen == "trends":
            trends_view.render(self, self._make_page())
        elif self.screen == "export":
            export_view.render(self, self._make_page())
        elif self.screen == "safety":
            safety_view.render(self, self._make_page())
        elif self.screen == "settings":
            settings_view.render(self, self._make_page())
        else:
            self._render_home()

        self._update_crisis_banner()
        self._update_privacy_badge()
        self._refresh_nav_highlight()
        self._bind_focus_scroll(self.main)
        try:
            self.canvas.update_idletasks()
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
            self._update_scrollbar_visibility()
            self.canvas.yview_moveto(0)
        except tk.TclError:
            pass
        self._schedule_pending_focus()

    def _schedule_pending_focus(self) -> None:
        key = self._pending_focus
        self._pending_focus = None
        if key is None:
            return

        def move_focus() -> None:
            if self.closed:
                return
            target: tk.Misc | None = None
            if key == "__first_radio__":
                first = self.option_buttons.get(1, [])
                if first:
                    target = first[0][0]
                else:
                    target = self.buttons.get("submit")
            if target is None:
                target = self.buttons.get(key) or self.buttons.get("reset")
            if target is None:
                return
            try:
                if target.winfo_exists():
                    target.focus_set()
                    focused = target
                    self.root.after_idle(lambda w=focused: self._ensure_visible(w))
            except tk.TclError:
                pass

        try:
            self.root.after_idle(move_focus)
        except tk.TclError:
            pass

    def _render_home(self) -> None:
        page = self._make_page()

        tk.Label(
            page,
            text="TWO SHORT SCREENS  ·  NOT A DIAGNOSIS",
            font=self.fonts["overline"],
            fg=TEAL,
            bg=BG,
            anchor="w",
        ).pack(fill="x")

        title = tk.Label(
            page,
            text="A private check-in.",
            font=self.fonts["display"],
            fg=INK,
            bg=BG,
            anchor="w",
            justify="left",
        )
        title.pack(fill="x", pady=(8, 8))

        intro = tk.Label(
            page,
            text=HOME_INTRO,
            font=self.fonts["body"],
            fg=MUTED,
            bg=BG,
            anchor="w",
            justify="left",
            wraplength=620,
        )
        intro.pack(fill="x")
        self._responsive_wrap(intro, page, margin=66)

        privacy = tk.Frame(
            page,
            bg=SAGE_LIGHT,
            highlightthickness=1,
            highlightbackground="#C9DACF",
            highlightcolor="#C9DACF",
            padx=18,
            pady=12,
        )
        privacy.pack(fill="x", pady=(16, 18))
        head = tk.Label(
            privacy,
            text=PRIVACY_HEADING,
            font=self.fonts["h3"],
            fg=INK,
            bg=SAGE_LIGHT,
            anchor="w",
        )
        head.pack(fill="x")
        body = tk.Label(
            privacy,
            text=PRIVACY_BODY,
            font=self.fonts["body"],
            fg=MUTED,
            bg=SAGE_LIGHT,
            anchor="w",
            justify="left",
            wraplength=600,
        )
        body.pack(fill="x", pady=(3, 0))
        self._responsive_wrap(body, page, margin=72)

        cards = tk.Frame(page, bg=BG)
        cards.pack(fill="x")
        cards.grid_columnconfigure(0, weight=1, uniform="screen_card")
        cards.grid_columnconfigure(1, weight=1, uniform="screen_card")

        for index, instrument in enumerate(list_instruments()):
            card = tk.Frame(
                cards,
                bg=SURFACE,
                highlightthickness=1,
                highlightbackground=BORDER,
                highlightcolor=BORDER,
            )
            padx = (0, 8) if index == 0 else (8, 0)
            card.grid(row=0, column=index, sticky="nsew", padx=padx)
            inner = tk.Frame(card, bg=SURFACE, padx=20, pady=18)
            inner.pack(fill="both", expand=True)
            inner.grid_columnconfigure(0, weight=1)
            inner.grid_rowconfigure(3, weight=1)

            tag = tk.Label(
                inner,
                text=f"{instrument.short_name}  ·  2 QUESTIONS",
                font=self.fonts["overline"],
                fg=TEAL,
                bg=SURFACE,
                anchor="w",
            )
            tag.grid(row=0, column=0, sticky="ew")
            card_title = tk.Label(
                inner,
                text=instrument.title,
                font=self.fonts["card_title"],
                fg=INK,
                bg=SURFACE,
                anchor="w",
                justify="left",
                wraplength=240,
            )
            card_title.grid(row=1, column=0, sticky="ew", pady=(7, 8))
            def card_width(width: int) -> int:
                return (width - 80) // 2 - 44

            self._responsive_wrap(card_title, page, width_fn=card_width)
            description = tk.Label(
                inner,
                text=instrument.home_description,
                font=self.fonts["body"],
                fg=MUTED,
                bg=SURFACE,
                anchor="nw",
                justify="left",
                wraplength=240,
            )
            description.grid(row=2, column=0, sticky="new")
            self._responsive_wrap(description, page, width_fn=card_width)
            spacer = tk.Frame(inner, bg=SURFACE, height=10)
            spacer.grid(row=3, column=0, sticky="nsew")
            start = self._make_button(
                inner,
                f"Start {instrument.screen_name.lower()}",
                lambda instrument_id=instrument.id: self.start_screen(instrument_id),
                kind="primary",
                key=f"start_{instrument.id}",
                padx=14,
                pady=10,
            )
            start.grid(row=4, column=0, sticky="ew", pady=(14, 0))

        footer = tk.Frame(page, bg=BG)
        footer.pack(fill="x", pady=(18, 0))
        note = tk.Label(
            footer,
            text=FOOTER_NOTE,
            font=self.fonts["small"],
            fg=MUTED,
            bg=BG,
            anchor="w",
            justify="left",
            wraplength=620,
        )
        note.pack(fill="x")
        self._responsive_wrap(note, page, margin=66)
        release = tk.Label(
            footer,
            text=RELEASE_NOTE,
            font=self.fonts["small"],
            fg=MUTED,
            bg=BG,
            anchor="w",
            justify="left",
            wraplength=620,
        )
        release.pack(fill="x", pady=(4, 0))
        self._responsive_wrap(release, page, margin=66)

        self.overview_summary_text.set(dashboard.recent_summary_text(self))
        summary = tk.Label(
            footer,
            textvariable=self.overview_summary_text,
            font=self.fonts["small_bold"],
            fg=TEAL_DARK,
            bg=BG,
            anchor="w",
            justify="left",
            wraplength=620,
        )
        summary.pack(fill="x", pady=(10, 0))
        self._responsive_wrap(summary, page, margin=66)

    def _render_question(self) -> None:
        instrument = self.session.instrument
        if instrument is None:
            self.screen = "home"
            self._render_home()
            return
        if self.focus_mode:
            self._render_question_focus()
            return

        page = self._make_page()
        tk.Label(
            page,
            text=f"{instrument.screen_name.upper()}  ·  {instrument.short_name}",
            font=self.fonts["overline"],
            fg=TEAL,
            bg=BG,
            anchor="w",
        ).pack(fill="x")

        title = tk.Label(
            page,
            text=instrument.title,
            font=self.fonts["page_title"],
            fg=INK,
            bg=BG,
            anchor="w",
            justify="left",
        )
        title.pack(fill="x", pady=(6, 4))
        self._responsive_wrap(title, page, margin=66)

        tk.Label(
            page,
            text="2 questions  ·  about 1 minute  ·  answers stay in memory only",
            font=self.fonts["small"],
            fg=MUTED,
            bg=BG,
            anchor="w",
            justify="left",
        ).pack(fill="x")
        tk.Label(
            page,
            text="Section 1 of 1  ·  2 items  ·  about 1 minute remaining",
            font=self.fonts["small"],
            fg=MUTED,
            bg=BG,
            anchor="w",
            justify="left",
        ).pack(fill="x", pady=(2, 0))

        stem = tk.Label(
            page,
            text=instrument.question_stem,
            font=self.fonts["prompt"],
            fg=INK,
            bg=BG,
            anchor="w",
            justify="left",
            wraplength=620,
            pady=2,
        )
        stem.pack(fill="x", pady=(18, 0))
        self._responsive_wrap(stem, page, margin=66)

        answers = self.session.answers
        for index, question in enumerate(instrument.questions):
            card = tk.Frame(
                page,
                bg=SURFACE,
                highlightthickness=1,
                highlightbackground=BORDER,
                highlightcolor=BORDER,
            )
            card.pack(fill="x", pady=(16 if index == 0 else 12, 0))
            inner = tk.Frame(card, bg=SURFACE, padx=18, pady=13)
            inner.pack(fill="x")

            q_label = tk.Label(
                inner,
                text=f"{question.number}. {question.text}",
                font=self.fonts["question"],
                fg=INK,
                bg=SURFACE,
                anchor="w",
                justify="left",
                wraplength=560,
            )
            q_label.pack(fill="x", pady=(0, 10))
            self._responsive_wrap(q_label, page, margin=106)

            current = answers.get(question.number)
            var = tk.IntVar(
                master=self.root, value=-1 if current is None else int(current)
            )
            self.question_vars[question.number] = var
            options_frame = tk.Frame(inner, bg=SURFACE)
            options_frame.pack(fill="x")
            options_frame.grid_columnconfigure(0, weight=1, uniform="option_col")
            options_frame.grid_columnconfigure(1, weight=1, uniform="option_col")

            entries: list[tuple[tk.Radiobutton, Any]] = []
            for option_index, option in enumerate(instrument.options):
                selected = current == option.value
                radio = tk.Radiobutton(
                    options_frame,
                    text=f"{'●' if selected else '○'}  {option.label}",
                    variable=var,
                    value=option.value,
                    command=lambda number=question.number, value=option.value: self.select_answer(
                        number, value
                    ),
                    indicatoron=False,
                    anchor="w",
                    justify="left",
                    takefocus=True,
                    cursor="hand2",
                    font=self.fonts["option_bold" if selected else "option"],
                    fg=INK,
                    bg=SURFACE,
                    activebackground=SAGE_SELECTED,
                    activeforeground=INK,
                    selectcolor=SAGE_SELECTED,
                    offrelief="flat",
                    relief="flat",
                    overrelief="flat",
                    borderwidth=0,
                    highlightthickness=2,
                    highlightbackground=BORDER,
                    highlightcolor=FOCUS,
                    padx=12,
                    pady=8,
                )
                row, column = divmod(option_index, 2)
                radio.grid(
                    row=row,
                    column=column,
                    sticky="ew",
                    padx=(0, 5) if column == 0 else (5, 0),
                    pady=(0, 6) if row == 0 else 0,
                )
                # Tk's classic radiobutton does not move between choices with
                # arrow keys on every platform. Bind them explicitly so the
                # group works the same way on Linux and Android-bound logic.
                for key, delta in (("<Left>", -1), ("<Up>", -1), ("<Right>", 1), ("<Down>", 1)):
                    radio.bind(
                        key,
                        lambda _event, num=question.number, idx=option_index, step=delta: self._on_option_arrow(
                            num, idx, step
                        ),
                    )
                entries.append((radio, option))
            self.option_buttons[question.number] = entries

        hint = tk.Label(
            page,
            textvariable=self.question_hint_text,
            font=self.fonts["small_bold"],
            fg=MUTED,
            bg=BG,
            anchor="w",
            justify="left",
            wraplength=600,
        )
        hint.pack(fill="x", pady=(12, 8))
        self._responsive_wrap(hint, page, margin=66)

        actions = tk.Frame(page, bg=BG)
        actions.pack(fill="x")
        self.back_button = self._make_button(
            actions, "Back", self.show_home, kind="secondary", key="back"
        )
        self.back_button.pack(side="left")
        self.submit_button = self._make_button(
            actions, "Show result", self.show_result, kind="primary", key="submit"
        )
        self.submit_button.pack(side="right")
        self.focus_toggle_button = self._make_button(
            actions, "Focus mode", self.toggle_focus_mode, kind="ghost", padx=8, pady=8
        )
        self.focus_toggle_button.pack(side="right", padx=(0, 6))

        safety_row = tk.Frame(page, bg=BG)
        safety_row.pack(fill="x", pady=(10, 0))
        self.safety_var = tk.BooleanVar(master=self.root, value=self.safety_flag)
        tk.Checkbutton(
            safety_row,
            text="I have thoughts of harming myself or others right now",
            variable=self.safety_var,
            command=self.on_safety_flag_changed,
            font=self.fonts["body"],
            fg=INK,
            bg=BG,
            activebackground=BG,
            activeforeground=INK,
            selectcolor=SAGE_LIGHT,
            anchor="w",
            justify="left",
            highlightthickness=1,
            highlightbackground=BG,
            highlightcolor=FOCUS,
            padx=4,
            pady=2,
        ).pack(anchor="w")
        tk.Label(
            safety_row,
            text="Optional safety check. It is separate from the score and does not change your result.",
            font=self.fonts["small"],
            fg=MUTED,
            bg=BG,
            anchor="w",
            justify="left",
        ).pack(anchor="w")

        self._update_submit_state()

    def _render_result(self) -> None:
        result = self.session.result
        if result is None:
            self.screen = "home"
            self.result_text.set("")
            self._render_home()
            return

        instrument = result.instrument
        page = self._make_page()

        tk.Label(
            page,
            text=f"YOUR RESULT  ·  {instrument.short_name}",
            font=self.fonts["overline"],
            fg=TEAL,
            bg=BG,
            anchor="w",
        ).pack(fill="x")

        card = tk.Frame(
            page,
            bg=RESULT_BG,
            highlightthickness=1,
            highlightbackground=RESULT_BORDER,
            highlightcolor=RESULT_BORDER,
        )
        card.pack(fill="x", pady=(10, 0))
        self.result_card = card
        accent = tk.Frame(card, bg=RESULT_ACCENT, height=5)
        accent.pack(fill="x")
        inner = tk.Frame(card, bg=RESULT_BG, padx=24, pady=22)
        inner.pack(fill="x")

        self.result_text.set(result.result_text)
        self.result_label = tk.Label(
            inner,
            textvariable=self.result_text,
            font=self.fonts["result"],
            fg=INK,
            bg=RESULT_BG,
            anchor="w",
            justify="left",
            wraplength=560,
        )
        self.result_label.pack(fill="x")
        self._responsive_wrap(self.result_label, page, margin=114)
        tk.Label(
            inner,
            text=RESULT_NOTE,
            font=self.fonts["small"],
            fg=MUTED,
            bg=RESULT_BG,
            anchor="w",
            justify="left",
        ).pack(fill="x", pady=(14, 0))

        gauge = tk.Canvas(page, bg=BG, highlightthickness=0, height=96)
        gauge.pack(fill="x", pady=(10, 0))
        draw_severity_gauge(
            gauge,
            score=result.score,
            max_score=instrument.max_score,
            threshold=instrument.threshold,
            palette=self.palette,
        )
        self.result_gauge = gauge
        next_card = tk.Frame(
            page,
            bg=SURFACE,
            highlightthickness=1,
            highlightbackground=BORDER,
            padx=18,
            pady=12,
        )
        next_card.pack(fill="x", pady=(8, 0))
        tk.Label(
            next_card,
            text="What this means",
            font=self.fonts["h3"],
            fg=INK,
            bg=SURFACE,
            anchor="w",
        ).pack(fill="x")
        meaning = (
            "Your answers add up to a score at or above the follow-up threshold. "
            "This is a prompt to talk with a qualified healthcare professional."
            if result.at_or_above_threshold
            else "Your answers add up to a score below the follow-up threshold. "
            "This result doesn’t rule out a problem. If symptoms persist or worry you, "
            "talk with a qualified healthcare professional."
        )
        meaning_label = tk.Label(
            next_card,
            text=meaning,
            font=self.fonts["small"],
            fg=MUTED,
            bg=SURFACE,
            anchor="w",
            justify="left",
            wraplength=560,
        )
        meaning_label.pack(fill="x", pady=(2, 0))
        self._responsive_wrap(meaning_label, page, margin=110)
        tk.Label(
            next_card,
            text="Next steps: you can retake the screen, choose another screen, copy the exact "
            "result, or add it to the clinician prep summary from the sidebar.",
            font=self.fonts["small"],
            fg=MUTED,
            bg=SURFACE,
            anchor="w",
            justify="left",
            wraplength=560,
        ).pack(fill="x", pady=(4, 0))

        actions = tk.Frame(page, bg=BG)
        actions.pack(fill="x", pady=(20, 0))
        self.home_button = self._make_button(
            actions,
            "Choose another screen",
            self.show_home,
            kind="primary",
            key="home",
        )
        self.home_button.pack(side="left")
        self.retake_button = self._make_button(
            actions, "Retake", self.retake, kind="secondary", key="retake", padx=16
        )
        self.retake_button.pack(side="left", padx=(8, 0))
        self.copy_preview_button = self._make_button(
            actions,
            "Copy result",
            self.open_copy_preview,
            kind="secondary",
            key="copy_preview",
            padx=16,
        )
        self.copy_preview_button.pack(side="left", padx=(8, 0))

        tools = tk.Frame(page, bg=BG)
        tools.pack(fill="x", pady=(14, 0))
        self.calculation_button = self._make_button(
            tools,
            "How this score was calculated",
            self.toggle_calculation,
            kind="ghost",
            key="calculation",
            padx=8,
            pady=8,
        )
        self.calculation_button.pack(side="left")
        self.source_button = self._make_button(
            tools,
            "View source",
            self.toggle_source,
            kind="ghost",
            key="source",
            padx=8,
            pady=8,
        )
        self.source_button.pack(side="left", padx=(8, 0))

        if self._copy_preview_open:
            self.copy_preview_text.set(result.copy_text)
            self._build_copy_panel(page)
        if self._show_calculation:
            self._build_calculation_panel(page, result)
        if self._show_source:
            self._build_source_panel(page, instrument)

    def _build_copy_panel(self, page: tk.Frame) -> None:
        panel = tk.Frame(
            page,
            bg=SAGE_LIGHT,
            highlightthickness=1,
            highlightbackground="#BFD5C8",
            highlightcolor="#BFD5C8",
            padx=20,
            pady=18,
        )
        panel.pack(fill="x", pady=(16, 0))
        self.copy_panel = panel

        tk.Label(
            panel,
            text="Copy preview",
            font=self.fonts["h3"],
            fg=INK,
            bg=SAGE_LIGHT,
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            panel,
            text="This is exactly what will be copied:",
            font=self.fonts["small"],
            fg=MUTED,
            bg=SAGE_LIGHT,
            anchor="w",
            justify="left",
        ).pack(fill="x", pady=(4, 10))

        self.copy_preview_label = tk.Label(
            panel,
            textvariable=self.copy_preview_text,
            font=self.fonts["body"],
            fg=INK,
            bg=SURFACE,
            anchor="w",
            justify="left",
            wraplength=560,
            padx=14,
            pady=12,
            highlightthickness=1,
            highlightbackground=BORDER,
        )
        self.copy_preview_label.pack(fill="x")
        self._responsive_wrap(self.copy_preview_label, page, margin=138)

        row = tk.Frame(panel, bg=SAGE_LIGHT)
        row.pack(fill="x", pady=(12, 0))
        self.copy_confirm_button = self._make_button(
            row,
            "Copy to clipboard",
            self.copy_result,
            kind="primary",
            key="copy_confirm",
            padx=16,
            pady=8,
        )
        self.copy_confirm_button.pack(side="left")
        self.copy_cancel_button = self._make_button(
            row,
            "Cancel",
            self.close_copy_preview,
            kind="secondary",
            key="copy_cancel",
            padx=16,
            pady=8,
        )
        self.copy_cancel_button.pack(side="left", padx=(8, 0))
        tk.Label(
            row,
            textvariable=self.copy_status_text,
            font=self.fonts["small_bold"],
            fg=TEAL_DARK,
            bg=SAGE_LIGHT,
            anchor="w",
        ).pack(side="left", padx=(12, 0))

    def _build_calculation_panel(self, page: tk.Frame, result: Any) -> None:
        panel = tk.Frame(
            page,
            bg=SURFACE,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=BORDER,
            padx=20,
            pady=18,
        )
        panel.pack(fill="x", pady=(16, 0))
        self.calculation_panel = panel

        tk.Label(
            panel,
            text="How this score was calculated",
            font=self.fonts["h3"],
            fg=INK,
            bg=SURFACE,
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        lines = tuple(
            str(line) for line in (getattr(result, "calculation_lines", ()) or ()) if str(line)
        )
        self.calculation_lines = lines
        for line in lines:
            label = tk.Label(
                panel,
                text=line,
                font=self.fonts["body"],
                fg=INK,
                bg=SURFACE,
                anchor="w",
                justify="left",
                wraplength=560,
            )
            label.pack(fill="x", pady=(0, 4))
            self._responsive_wrap(label, page, margin=110)

        explanation = tk.Label(
            panel,
            text=CALCULATION_EXPLANATION,
            font=self.fonts["body"],
            fg=MUTED,
            bg=SURFACE,
            anchor="w",
            justify="left",
            wraplength=560,
        )
        explanation.pack(fill="x", pady=(8, 0))
        self._responsive_wrap(explanation, page, margin=110)

    def _build_source_panel(self, page: tk.Frame, instrument: Any) -> None:
        panel = tk.Frame(
            page,
            bg=SURFACE,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=BORDER,
            padx=20,
            pady=18,
        )
        panel.pack(fill="x", pady=(16, 0))
        self.source_panel = panel

        tk.Label(
            panel,
            text="Source",
            font=self.fonts["h3"],
            fg=INK,
            bg=SURFACE,
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        lines = source_display_lines(instrument)
        self.source_lines = lines
        for line in lines:
            label = tk.Label(
                panel,
                text=line,
                font=self.fonts["body"],
                fg=INK,
                bg=SURFACE,
                anchor="w",
                justify="left",
                wraplength=560,
            )
            label.pack(fill="x", pady=(0, 6))
            self._responsive_wrap(label, page, margin=110)

    # ------------------------------------------------------------- navigation
    def start_screen(self, instrument_id: str) -> None:
        if self.closed:
            return
        self.session.start(instrument_id)
        self.screen = "question"
        self.focus_mode = False
        self.focus_index = 0
        self.safety_flag = False
        self._clear_result_panels()
        self.result_text.set("")
        self._pending_focus = "__first_radio__"
        self.render()

    def show_home(self) -> None:
        if self.closed:
            return
        self.session.return_home()
        self.screen = "home"
        self.focus_mode = False
        self._clear_result_panels()
        self.result_text.set("")
        self._pending_focus = "start_phq2"
        self.render()

    def reset(self) -> None:
        if self.closed:
            return
        self.session.reset()
        self.focus_mode = False
        self.focus_index = 0
        self.safety_flag = False
        self.cc_show_result = False
        self.whodas_show_result = False
        self.screen = "home"
        self._clear_result_panels()
        self.result_text.set("")
        self._pending_focus = "start_phq2"
        self.render()

    def retake(self) -> None:
        if self.closed:
            return
        if self.session.current_instrument_id is None:
            self.show_home()
            return
        self.session.retake()
        self.screen = "question"
        self.focus_index = 0
        self.safety_flag = False
        self._clear_result_panels()
        self.result_text.set("")
        self._pending_focus = "__first_radio__"
        self.render()

    def select_answer(self, question_number: int, value: int | None) -> None:
        if self.closed:
            return
        if self.screen != "question":
            raise RuntimeError("Answers can only change on a questionnaire screen.")
        self.session.answer(question_number, value)
        var = self.question_vars.get(question_number)
        if var is not None:
            var.set(-1 if value is None else int(value))
        self._refresh_option_visuals()
        self._update_submit_state()

    def _on_option_arrow(
        self, question_number: int, option_index: int, delta: int
    ) -> str:
        """Move the selection within one question group and keep focus there."""

        entries = self.option_buttons.get(question_number, [])
        if not entries:
            return "break"
        next_index = (option_index + delta) % len(entries)
        radio, option = entries[next_index]
        self.select_answer(question_number, option.value)
        try:
            if radio.winfo_exists():
                radio.focus_set()
        except tk.TclError:
            pass
        return "break"

    def show_result(self) -> None:
        if self.closed or self.screen != "question":
            return
        try:
            result = self.session.submit()
        except IncompleteScreenError:
            self._update_submit_state()
            return
        self.last_results[result.instrument.id] = result
        self._record_screening_result(result)
        if self.safety_flag:
            self.trigger_crisis("An acute safety item was endorsed on the screening screen.")
        self.focus_mode = False
        self.screen = "result"
        self._clear_result_panels()
        self._pending_focus = "home"
        self.render()

    def _refresh_option_visuals(self) -> None:
        for number, entries in self.option_buttons.items():
            var = self.question_vars.get(number)
            if var is None:
                continue
            selected_value = var.get()
            for radio, option in entries:
                selected = selected_value == option.value
                try:
                    radio.configure(
                        text=f"{'●' if selected else '○'}  {option.label}",
                        font=self.fonts["option_bold" if selected else "option"],
                    )
                except tk.TclError:
                    pass

    def _update_submit_state(self) -> None:
        if self.screen != "question":
            return
        answers = self.session.answers
        complete = answers.get(1) is not None and answers.get(2) is not None
        if self.submit_button is not None:
            try:
                if self.submit_button.winfo_exists():
                    self._set_button_enabled(self.submit_button, complete)
            except tk.TclError:
                pass
        self.question_hint_text.set(
            QUESTION_HINT_COMPLETE if complete else QUESTION_HINT_INCOMPLETE
        )

    # -------------------------------------------------------- result panels
    def _clear_result_panels(self) -> None:
        self._show_calculation = False
        self._show_source = False
        self._copy_preview_open = False
        self.copy_preview_text.set("")
        self.copy_status_text.set("")

    def toggle_calculation(self) -> None:
        if self.closed or self.screen != "result" or self.session.result is None:
            return
        self._show_calculation = not self._show_calculation
        self._pending_focus = "calculation"
        self.render()

    def toggle_source(self) -> None:
        if self.closed or self.screen != "result" or self.session.result is None:
            return
        self._show_source = not self._show_source
        self._pending_focus = "source"
        self.render()

    def open_copy_preview(self) -> None:
        if self.closed or self.screen != "result" or self.session.result is None:
            return
        result = self.session.result
        self._copy_preview_open = True
        self.copy_preview_text.set(result.copy_text)
        self.copy_status_text.set("")
        self._pending_focus = "copy_confirm"
        self.render()

    def close_copy_preview(self) -> None:
        if self.closed or not self._copy_preview_open:
            return
        self._copy_preview_open = False
        self.copy_preview_text.set("")
        self.copy_status_text.set("")
        self._pending_focus = "copy_preview"
        self.render()

    def copy_result(self) -> None:
        if self.closed or self.screen != "result" or not self._copy_preview_open:
            return
        text = self.copy_preview_text.get()
        if not text:
            return
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.root.update_idletasks()
            self.copy_status_text.set("Copied to clipboard.")
        except tk.TclError:
            self.copy_status_text.set("Could not copy. Please try again.")

    # ------------------------------------------------------------------ close
    def close(self) -> None:
        if self.closed:
            return
        self._copy_preview_open = False
        self._show_calculation = False
        self._show_source = False
        try:
            self.copy_preview_text.set("")
            self.copy_status_text.set("")
            self.question_hint_text.set("")
            self.session.reset()
            self.result_text.set("")
            # Drop every UI object that can still hold an answer or breakdown.
            self.question_vars.clear()
            self.option_buttons.clear()
            self.source_lines = ()
            self.calculation_lines = ()
            self.result_label = None
            self.result_card = None
            self.calculation_panel = None
            self.source_panel = None
            self.copy_panel = None
            self._pending_focus = None
            # Drop upgraded-session UI objects and in-memory state.
            self.cross_vars.clear()
            self.cross_buttons.clear()
            self.whodas_vars.clear()
            self.whodas_buttons.clear()
            self.stressor_vars.clear()
            self.cultural_vars.clear()
            self.safety_plan_entries.clear()
            self.dsm_work.clear()
            self.dsm_hints.clear()
            self.cc_result = None
            self.whodas_result = None
            self.last_results.clear()
            self.cc_state = {
                item_id: None for _d, item_id, _t in adaptive.cross_cutting_items()
            }
            self.whodas_state = {
                item_id: None for _d, item_id, _t in adaptive.whodas_items()
            }
            self.cultural_responses = {}
            self.stressor_tags = []
            self.session_notes = ""
            self.med_note = ""
            self.crisis_reasons = ()
            if self.store.mode == "ephemeral":
                self.store.clear()
            elif hasattr(self.store, "lock"):
                self.store.lock()
            self.safety_plan = {}
            for variable in (
                self.cc_hint_text,
                self.whodas_hint_text,
                self.context_status_text,
            ):
                variable.set("")
        except tk.TclError:
            pass
        self.closed = True
        self.screen = "home"
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    # ===================================================== upgraded features
    def _on_command_palette_key(self, _event: Any = None) -> str:
        self.open_command_palette()
        return "break"

    def _on_panic_key(self, _event: Any = None) -> str:
        self.panic_wipe()
        return "break"

    def open_command_palette(self) -> None:
        if self.closed:
            return
        layout.open_command_palette(self)

    def toggle_sidebar(self) -> None:
        if self.closed:
            return
        self._sidebar_collapsed = not self._sidebar_collapsed
        for key, button in self.nav_buttons.items():
            try:
                button.configure(
                    text=layout.nav_button_text(key, self._sidebar_collapsed),
                    width=6 if self._sidebar_collapsed else 0,
                )
            except tk.TclError:
                pass
        try:
            self.sidebar_toggle.configure(
                text="›" if self._sidebar_collapsed else "‹  Collapse"
            )
        except (AttributeError, tk.TclError):
            pass

    def _refresh_nav_highlight(self) -> None:
        if not getattr(self, "nav_buttons", None):
            return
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
        }
        active = screen_to_nav.get(self.screen, "overview")
        palette = self.palette
        for key, button in self.nav_buttons.items():
            try:
                button.configure(
                    bg=palette.accent_soft if key == active else palette.surface_alt,
                    fg=palette.accent_dark if key == active else palette.ink,
                )
            except tk.TclError:
                pass

    def navigate(self, view: str) -> None:
        if self.closed:
            return
        if view in ("overview", "home"):
            self.show_home()
            return
        allowed = {
            "screeners", "workbench", "trends", "export", "safety", "settings",
            "cross_cutting", "cross_cutting_result", "whodas", "whodas_result",
            "stressors", "cultural",
        }
        if view not in allowed:
            return
        self.focus_mode = False
        self.screen = view
        self._clear_result_panels()
        self._pending_focus = None
        self.render()

    def open_screeners(self) -> None:
        self.navigate("screeners")

    def open_trends(self) -> None:
        self.navigate("trends")

    def open_settings(self) -> None:
        self.navigate("settings")

    def open_export_view(self) -> None:
        self.navigate("export")

    def open_stressors(self) -> None:
        self.navigate("stressors")

    def open_cultural(self) -> None:
        self.navigate("cultural")

    def open_safety_plan(self) -> None:
        self.navigate("safety")

    def _update_privacy_badge(self) -> None:
        if not hasattr(self, "privacy_badge_text"):
            return
        if self.store.mode == "ephemeral":
            text = "Ephemeral session · nothing saved"
        elif self.store.unlocked:
            text = "Encrypted vault · unlocked"
        else:
            text = "Encrypted vault · locked"
        try:
            self.privacy_badge_text.set(text)
        except tk.TclError:
            pass

    def privacy_mode_summary(self) -> str:
        if self.store.mode == "ephemeral":
            return "Current mode: Ephemeral Session Mode (default, zero disk writes)."
        if self.store.unlocked:
            return f"Current mode: Encrypted Vault unlocked at {self.vault_path}."
        return f"Current mode: Encrypted Vault locked at {self.vault_path}. No vault data is loaded."

    # ----------------------------------------------------------- crisis flow
    def trigger_crisis(self, reason: str) -> None:
        text = str(reason or "").strip()
        if not text:
            return
        reasons = list(self.crisis_reasons)
        if text not in reasons:
            reasons.append(text)
        self.crisis_reasons = tuple(reasons)
        self.crisis_acknowledged = False
        self._update_crisis_banner()

    def acknowledge_crisis(self) -> None:
        if self.closed:
            return
        self.crisis_acknowledged = True
        self._update_crisis_banner()
        if self.screen == "safety":
            self.render()

    def _update_crisis_banner(self) -> None:
        if self.closed or not hasattr(self, "banner_slot"):
            return
        try:
            if self.crisis_reasons and not self.crisis_acknowledged:
                crisis_widget.build_crisis_banner(self, self.banner_slot)
            else:
                crisis_widget.clear_crisis_banner(self)
                self.extra_buttons.pop("acknowledge_crisis", None)
                self.extra_buttons.pop("banner_safety_plan", None)
                try:
                    self.banner_slot.configure(bg=self.palette.bg)
                except tk.TclError:
                    pass
        except tk.TclError:
            pass

    def on_safety_flag_changed(self) -> None:
        if self.closed:
            return
        flag = bool(self.safety_var.get()) if self.safety_var is not None else False
        self.safety_flag = flag
        reason = "An acute safety item was endorsed on the screening screen."
        reasons = [item for item in self.crisis_reasons if item != reason]
        if flag:
            reasons.append(reason)
        self.crisis_reasons = tuple(reasons)
        if not self.crisis_reasons:
            self.crisis_acknowledged = False
        else:
            self.crisis_acknowledged = False
        self._update_crisis_banner()

    def panic_wipe(self) -> None:
        """Clear in-memory session state, lock the vault and return home."""

        if self.closed:
            return
        self.session.reset()
        self.last_results.clear()
        self.cc_result = None
        self.cc_show_result = False
        self.whodas_result = None
        self.whodas_show_result = False
        self.cc_state = {
            item_id: None for _d, item_id, _t in adaptive.cross_cutting_items()
        }
        self.whodas_state = {
            item_id: None for _d, item_id, _t in adaptive.whodas_items()
        }
        self.dsm_work.clear()
        self.dsm_hints.clear()
        self.dsm_selected = None
        self.dsm_entries_cache.clear()
        self.stressor_tags = []
        self.session_notes = ""
        self.med_note = ""
        self.cultural_responses = {}
        self.safety_plan = {}
        self.safety_flag = False
        self.crisis_reasons = ()
        self.crisis_acknowledged = False
        self.focus_mode = False
        self.focus_index = 0
        if self.store.mode == "ephemeral":
            self.store.clear()
        elif hasattr(self.store, "lock"):
            try:
                self.store.lock()
            except Exception:
                pass
        try:
            self.result_text.set("")
            self.copy_preview_text.set("")
            self.copy_status_text.set("")
            self.question_hint_text.set("")
            self.cc_hint_text.set("")
            self.whodas_hint_text.set("")
            self.context_status_text.set("")
            self.export_status_text.set("")
            self.overview_summary_text.set("")
        except tk.TclError:
            pass
        self.screen = "home"
        self._clear_result_panels()
        self._pending_focus = "start_phq2"
        self._update_crisis_banner()
        self._refresh_nav_highlight()
        self.render()
        self.render()

    # ------------------------------------------------------- storage helpers
    def all_records(self) -> list[dict[str, Any]]:
        if self.store.mode == "vault" and not self.store.unlocked:
            return []
        try:
            return list(self.store.records())
        except storage.VaultError:
            return []

    def all_dsm_entries(self) -> list[dict[str, Any]]:
        if self.dsm_entries_cache:
            return list(self.dsm_entries_cache)
        if not (self.store.mode == "vault" and not self.store.unlocked):
            try:
                return list(self.store.dsm_entries())
            except storage.VaultError:
                pass
        return []

    def all_safety_plan(self) -> dict[str, str]:
        plan = dict(self.safety_plan)
        if not (self.store.mode == "vault" and not self.store.unlocked):
            try:
                stored = self.store.safety_plan()
                if stored:
                    plan.update({str(k): str(v) for k, v in stored.items()})
            except storage.VaultError:
                pass
        return plan

    def _store_add_record(self, record: dict[str, Any]) -> None:
        if self.store.mode == "vault" and not self.store.unlocked:
            return
        try:
            self.store.add_record(record)
        except storage.VaultError:
            pass

    def _record_screening_result(self, result: Any) -> None:
        record = storage.make_record(
            kind="screener",
            instrument_id=result.instrument.id,
            score=result.score,
            max_score=result.instrument.max_score,
            threshold=result.instrument.threshold,
            at_or_above_threshold=result.at_or_above_threshold,
            answers=result.answers,
            item_endorsements=result.calculation_lines,
            stressors=self.stressor_tags,
            notes=self.session_notes,
            medication_or_routine_note=self.med_note,
            cross_cutting=self.cc_result.as_dict() if self.cc_result else None,
            whodas=self.whodas_result.as_dict() if self.whodas_result else None,
            dsm_entries=self.all_dsm_entries(),
        )
        self._store_add_record(record)

    def _record_cross_cutting(self, result: adaptive.CrossCuttingResult) -> None:
        record = storage.make_record(
            kind="cross_cutting",
            cross_cutting=result.as_dict(),
            stressors=self.stressor_tags,
            notes=self.session_notes,
            medication_or_routine_note=self.med_note,
            whodas=self.whodas_result.as_dict() if self.whodas_result else None,
        )
        self._store_add_record(record)

    def _record_whodas(self, result: adaptive.WhodasResult) -> None:
        record = storage.make_record(
            kind="whodas",
            whodas=result.as_dict(),
            stressors=self.stressor_tags,
            notes=self.session_notes,
            medication_or_routine_note=self.med_note,
        )
        self._store_add_record(record)

    def has_partial_session(self) -> bool:
        if self.session.current_instrument_id is None:
            return False
        if self.screen == "result":
            return False
        return any(value is not None for value in self.session.answers.values())

    def resume_current_screen(self) -> None:
        if self.closed or self.session.current_instrument_id is None:
            return
        self.focus_mode = False
        self.screen = "question"
        self._clear_result_panels()
        self._pending_focus = "__first_radio__"
        self.render()

    def latest_screener_answers(self, instrument_id: str) -> list[int] | None:
        result = self.last_results.get(instrument_id)
        if result is not None:
            return list(result.answers)
        rows = [
            record
            for record in self.all_records()
            if record.get("instrument_id") == instrument_id
            and isinstance(record.get("answers"), (list, tuple))
        ]
        if rows:
            rows.sort(key=lambda item: str(item.get("timestamp") or ""))
            return [int(value) for value in rows[-1]["answers"]]
        return None

    # --------------------------------------------------- Stage 1 / functioning
    def set_cross_answer(self, item_id: str, value: int) -> None:
        if self.closed:
            return
        if item_id not in self.cc_state:
            raise KeyError(item_id)
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 4:
            raise ValueError("Answer must be from 0 to 4.")
        self.cc_state[item_id] = value
        self.update_cc_submit_state()

    def update_cc_submit_state(self) -> None:
        complete = all(value is not None for value in self.cc_state.values())
        answered = sum(1 for value in self.cc_state.values() if value is not None)
        try:
            self.cc_hint_text.set(
                f"All {len(self.cc_state)} items answered. Select Show Stage 1 result."
                if complete
                else f"{answered} of {len(self.cc_state)} items answered. A skipped item is not counted as zero."
            )
            if self.cc_submit_button is not None and self.cc_submit_button.winfo_exists():
                self._set_button_enabled(self.cc_submit_button, complete)
        except tk.TclError:
            pass

    def start_cross_cutting(self) -> None:
        if self.closed:
            return
        self.cc_state = {
            item_id: None for _d, item_id, _t in adaptive.cross_cutting_items()
        }
        self.cc_show_result = False
        self.focus_mode = False
        self.screen = "cross_cutting"
        self._pending_focus = None
        self.render()

    def submit_cross_cutting(self) -> None:
        if self.closed or self.screen != "cross_cutting":
            return
        try:
            result = adaptive.score_cross_cutting(self.cc_state)
        except adaptive.IncompleteAssessmentError:
            self.update_cc_submit_state()
            return
        self.cc_result = result
        self.cc_show_result = True
        self._record_cross_cutting(result)
        if result.acute_risk:
            self.trigger_crisis("Suicidal ideation or an acute safety item was endorsed on Stage 1.")
        self.screen = "cross_cutting_result"
        self._pending_focus = None
        self.render()

    def show_cc_result(self) -> None:
        if self.closed or self.cc_result is None:
            return
        self.screen = "cross_cutting_result"
        self.render()

    def set_whodas_answer(self, item_id: str, value: int) -> None:
        if self.closed:
            return
        if item_id not in self.whodas_state:
            raise KeyError(item_id)
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 4:
            raise ValueError("Answer must be from 0 to 4.")
        self.whodas_state[item_id] = value
        self.update_whodas_submit_state()

    def update_whodas_submit_state(self) -> None:
        complete = all(value is not None for value in self.whodas_state.values())
        answered = sum(1 for value in self.whodas_state.values() if value is not None)
        try:
            self.whodas_hint_text.set(
                f"All {len(self.whodas_state)} items answered. Select Show functioning result."
                if complete
                else f"{answered} of {len(self.whodas_state)} items answered."
            )
            if self.whodas_submit_button is not None and self.whodas_submit_button.winfo_exists():
                self._set_button_enabled(self.whodas_submit_button, complete)
        except tk.TclError:
            pass

    def start_whodas(self) -> None:
        if self.closed:
            return
        self.whodas_state = {
            item_id: None for _d, item_id, _t in adaptive.whodas_items()
        }
        self.whodas_show_result = False
        self.focus_mode = False
        self.screen = "whodas"
        self._pending_focus = None
        self.render()

    def submit_whodas(self) -> None:
        if self.closed or self.screen != "whodas":
            return
        try:
            result = adaptive.score_whodas(self.whodas_state)
        except adaptive.IncompleteAssessmentError:
            self.update_whodas_submit_state()
            return
        self.whodas_result = result
        self.whodas_show_result = True
        self._record_whodas(result)
        self.screen = "whodas_result"
        self.render()

    def save_context(self) -> None:
        if self.closed:
            return
        tags = [
            tag for tag, var in self.stressor_vars.items() if bool(var.get())
        ]
        try:
            self.stressor_tags = list(adaptive.validate_stressors(tags))
        except adaptive.AssessmentError as exc:
            self.context_status_text.set(str(exc))
            return
        self.session_notes = self.session_notes_var.get().strip() if hasattr(self, "session_notes_var") else self.session_notes
        self.med_note = self.med_note_var.get().strip() if hasattr(self, "med_note_var") else self.med_note
        message = "Context saved for this session (memory only)."
        if self.store.mode == "vault" and self.store.unlocked:
            try:
                self.store.set_notes((self.session_notes + "\n" + self.med_note).strip())
                message = "Context saved to the local encrypted vault with this session's notes."
            except storage.VaultError as exc:
                message = str(exc)
        elif self.store.mode == "vault":
            message = "Context saved in memory only. The encrypted vault is locked."
        self.context_status_text.set(message)

    def save_cultural(self) -> None:
        if self.closed:
            return
        responses = {
            key: var.get().strip()
            for key, var in self.cultural_vars.items()
            if var.get().strip()
        }
        try:
            self.cultural_responses = adaptive.validate_cultural_context(responses)
        except adaptive.AssessmentError as exc:
            self.context_status_text.set(str(exc))
            return
        message = "Cultural context saved for this session (memory only)."
        if self.store.mode == "vault" and self.store.unlocked:
            try:
                self.store.set_cultural_context(self.cultural_responses)
                message = "Cultural context saved to the local encrypted vault."
            except storage.VaultError as exc:
                message = str(exc)
        elif self.store.mode == "vault":
            message = "Cultural context saved in memory only. The encrypted vault is locked."
        self.context_status_text.set(message)

    # ------------------------------------------------------------ focus mode
    def toggle_focus_mode(self) -> None:
        if self.closed or self.screen != "question":
            return
        self.focus_mode = not self.focus_mode
        self.focus_index = min(self.focus_index, 1)
        self._pending_focus = "__first_radio__"
        self.render()

    def set_focus_mode(self, enabled: bool) -> None:
        if self.closed or self.screen != "question":
            return
        self.focus_mode = bool(enabled)
        self._pending_focus = "__first_radio__"
        self.render()

    def focus_select(self, value: int) -> None:
        if self.closed or self.screen != "question" or not self.focus_mode:
            return
        instrument = self.session.instrument
        if instrument is None:
            return
        question = instrument.questions[self.focus_index]
        self.select_answer(question.number, value)
        self._refresh_focus_visuals()

    def focus_next(self) -> None:
        if self.closed or self.screen != "question" or not self.focus_mode:
            return
        instrument = self.session.instrument
        if instrument is None:
            return
        if self.focus_index >= len(instrument.questions) - 1:
            self.show_result()
            return
        current = instrument.questions[self.focus_index].number
        if self.session.answers.get(current) is None:
            return
        self.focus_index += 1
        self._pending_focus = "__first_radio__"
        self.render()

    def focus_prev(self) -> None:
        if self.closed or self.screen != "question" or not self.focus_mode:
            return
        if self.focus_index <= 0:
            self.show_home()
            return
        self.focus_index -= 1
        self._pending_focus = "__first_radio__"
        self.render()

    def pause_focus(self) -> None:
        if self.closed or self.screen != "question":
            return
        self.focus_mode = False
        self.screen = "screeners"
        self._pending_focus = None
        self.render()

    def _on_focus_key(self, event: Any) -> str:
        if self.screen != "question" or not self.focus_mode:
            return ""
        char = str(getattr(event, "char", "") or "")
        key = str(getattr(event, "keysym", "") or "")
        if char and char in "1234":
            self.focus_select(int(char) - 1)
            return "break"
        if key in ("Return", "KP_Enter", "Right"):
            self.focus_next()
            return "break"
        if key in ("BackSpace", "Left"):
            self.focus_prev()
            return "break"
        if key == "Escape":
            self.pause_focus()
            return "break"
        return ""

    def _render_question_focus(self) -> None:
        instrument = self.session.instrument
        if instrument is None:
            return
        palette = self.palette
        page = self._make_page()
        index = max(0, min(self.focus_index, len(instrument.questions) - 1))
        self.focus_index = index
        question = instrument.questions[index]
        remaining = len(instrument.questions) - index
        tk.Label(page, text=f"{instrument.screen_name.upper()}  ·  FOCUS MODE", font=self.fonts["overline"], fg=TEAL, bg=BG, anchor="w").pack(fill="x")
        title = tk.Label(page, text=instrument.title, font=self.fonts["page_title"], fg=INK, bg=BG, anchor="w", justify="left")
        title.pack(fill="x", pady=(6, 2))
        self._responsive_wrap(title, page, margin=66)
        tk.Label(
            page,
            text=f"Question {index + 1} of {len(instrument.questions)}  ·  about {remaining} minute(s) remaining  ·  1-4 to select, Enter for next, Backspace for previous, Esc to pause",
            font=self.fonts["small"],
            fg=MUTED,
            bg=BG,
            anchor="w",
            justify="left",
        ).pack(fill="x")
        progress = tk.Frame(page, bg=SAGE, height=8)
        progress.pack(fill="x", pady=(8, 12))
        filled = tk.Frame(progress, bg=TEAL, height=8)
        filled.place(relwidth=(index + 1) / len(instrument.questions), relheight=1.0)

        stem = tk.Label(page, text=instrument.question_stem, font=self.fonts["prompt"], fg=INK, bg=BG, anchor="w", justify="left", wraplength=620)
        stem.pack(fill="x", pady=(0, 8))
        self._responsive_wrap(stem, page, margin=66)

        card = tk.Frame(page, bg=SURFACE, highlightthickness=1, highlightbackground=BORDER, highlightcolor=BORDER)
        card.pack(fill="x", pady=(4, 0))
        inner = tk.Frame(card, bg=SURFACE, padx=22, pady=18)
        inner.pack(fill="x")
        q_label = tk.Label(inner, text=f"{question.number}. {question.text}", font=self.fonts["question"], fg=INK, bg=SURFACE, anchor="w", justify="left", wraplength=560)
        q_label.pack(fill="x", pady=(0, 12))
        self._responsive_wrap(q_label, page, margin=110)

        current = self.session.answers.get(question.number)
        var = tk.IntVar(master=self.root, value=-1 if current is None else int(current))
        self.question_vars[question.number] = var
        options_frame = tk.Frame(inner, bg=SURFACE)
        options_frame.pack(fill="x")
        options_frame.grid_columnconfigure(0, weight=1, uniform="option_col")
        entries: list[tuple[tk.Radiobutton, Any]] = []
        for option_index, option in enumerate(instrument.options):
            selected = current == option.value
            radio = tk.Radiobutton(
                options_frame,
                text=f"{'●' if selected else '○'}  {option_index + 1}. {option.label}",
                variable=var,
                value=option.value,
                command=lambda number=question.number, value=option.value: self.select_answer(number, value),
                indicatoron=False,
                anchor="w",
                justify="left",
                takefocus=True,
                cursor="hand2",
                font=self.fonts["option_bold" if selected else "option"],
                fg=INK,
                bg=SURFACE,
                activebackground=SAGE_SELECTED,
                activeforeground=INK,
                selectcolor=SAGE_SELECTED,
                offrelief="flat",
                relief="flat",
                overrelief="flat",
                borderwidth=0,
                highlightthickness=2,
                highlightbackground=BORDER,
                highlightcolor=FOCUS,
                padx=14,
                pady=10,
            )
            radio.grid(row=option_index, column=0, sticky="ew", pady=(0, 6))
            radio.bind("<Key>", self._on_focus_key, add="+")
            for key in ("1", "2", "3", "4", "Return", "KP_Enter", "Right", "BackSpace", "Left", "Escape"):
                radio.bind(f"<Key-{key}>", self._on_focus_key)
            entries.append((radio, option))
        self.option_buttons[question.number] = entries

        hint = tk.Label(page, textvariable=self.question_hint_text, font=self.fonts["small_bold"], fg=MUTED, bg=BG, anchor="w", justify="left", wraplength=600)
        hint.pack(fill="x", pady=(12, 8))
        self._responsive_wrap(hint, page, margin=66)
        actions = tk.Frame(page, bg=BG)
        actions.pack(fill="x")
        self._make_button(actions, "Pause", self.pause_focus, kind="secondary", key="focus_pause").pack(side="left")
        if index > 0:
            self._make_button(actions, "Previous", self.focus_prev, kind="secondary", key="focus_prev").pack(side="left", padx=(8, 0))
        self.submit_button = None
        self.focus_next_button = None
        if index < len(instrument.questions) - 1:
            self.focus_next_button = self._make_button(actions, "Next", self.focus_next, kind="primary", key="focus_next")
            self.focus_next_button.pack(side="right")
        else:
            self.submit_button = self._make_button(actions, "Show result", self.show_result, kind="primary", key="submit")
            self.submit_button.pack(side="right")
        self._update_submit_state()
        self._refresh_focus_visuals()

    def _refresh_focus_visuals(self) -> None:
        if not self.focus_mode or self.screen != "question":
            return
        instrument = self.session.instrument
        if instrument is None:
            return
        entries = self.option_buttons.get(instrument.questions[self.focus_index].number, [])
        number = instrument.questions[self.focus_index].number
        var = self.question_vars.get(number)
        if var is None:
            return
        selected_value = var.get()
        for radio, option in entries:
            selected = selected_value == option.value
            try:
                radio.configure(
                    text=f"{'●' if selected else '○'}  {option.value + 1}. {option.label}",
                    font=self.fonts["option_bold" if selected else "option"],
                )
            except tk.TclError:
                pass

    # ------------------------------------------------------------ DSM methods
    def _dsm_work(self, disorder_id: str) -> dict[str, Any]:
        work = self.dsm_work.get(disorder_id)
        if work is None:
            work = {
                "answers": {},
                "subtype": None,
                "specifiers": {},
                "modifier": "none",
                "reason": "",
            }
            self.dsm_work[disorder_id] = work
        return work

    def filtered_dsm_disorders(self) -> tuple[dict[str, Any], ...]:
        query = self.dsm_query.strip()
        results = dsm.search_disorders(
            query,
            age_group=self.dsm_age_filter,
        )
        flags = self.dsm_filter_flags
        filtered: list[dict[str, Any]] = []
        for disorder in results:
            if "has_screener" in flags and not disorder.get("screener_matches"):
                continue
            if "flagged" in flags and not disorder.get("flag"):
                continue
            if "z_codes" in flags and not disorder.get("z_code"):
                continue
            if "section_iii" in flags and not disorder.get("section_iii"):
                continue
            filtered.append(disorder)
        return tuple(filtered)

    def open_disorder(self, disorder_id: str) -> None:
        if self.closed:
            return
        bundle = dsm.load_schema_bundle()
        if not bundle.has_disorder(disorder_id):
            return
        self.dsm_selected = disorder_id
        self.dsm_tab = "criteria"
        self._dsm_work(disorder_id)
        disorder = bundle.disorder(disorder_id)
        self.dsm_hints[disorder_id] = {}
        for screener_id in dsm.screeners_for_disorder(disorder):
            answers = self.latest_screener_answers(screener_id)
            if answers:
                hints = dsm.screener_hints(disorder, screener_id, answers)
                if hints:
                    self.dsm_hints[disorder_id].update(hints)
        self.screen = "workbench"
        self.focus_mode = False
        self._pending_focus = None
        self.render()

    def set_dsm_query(self, text: str) -> None:
        self.dsm_query = str(text or "").strip()
        if self.screen == "workbench":
            self.render()

    def toggle_dsm_filter(self, name: str, enabled: bool) -> None:
        if name not in {chip for chip, _label in dsm_workbench.FLAG_CHIPS}:
            return
        if enabled:
            self.dsm_filter_flags.add(name)
        else:
            self.dsm_filter_flags.discard(name)
        if self.screen == "workbench":
            self.render()

    def set_dsm_age_filter(self, value: str) -> None:
        if value == "All ages":
            self.dsm_age_filter = None
        elif value in dsm.AGE_GROUPS:
            self.dsm_age_filter = value
        else:
            return
        if self.screen == "workbench":
            self.render()

    def set_dsm_tab(self, name: str) -> None:
        if name not in {tab for tab, _label in dsm_workbench.TABS}:
            return
        self.dsm_tab = name
        if self.screen == "workbench":
            self.render()

    def set_dsm_age(self, text: str) -> None:
        value = str(text or "").strip()
        if not value:
            self.dsm_age_text = ""
        else:
            try:
                age = int(value)
            except ValueError:
                return
            if age < 0 or age > 130:
                return
            self.dsm_age_text = str(age)
        self._refresh_dsm_live()

    def _dsm_age_value(self) -> int | None:
        if not self.dsm_age_text:
            return None
        try:
            return int(self.dsm_age_text)
        except ValueError:
            return None

    def evaluate_current_dsm(self) -> Any:
        if not self.dsm_selected:
            self.dsm_current_eval = None
            return None
        disorder = dsm.load_schema_bundle().disorder(self.dsm_selected)
        work = self._dsm_work(self.dsm_selected)
        specifiers = {
            group: sorted(values)
            for group, values in work.get("specifiers", {}).items()
            if values
        }
        evaluation = dsm.evaluate_disorder(
            disorder,
            work.get("answers", {}),
            age=self._dsm_age_value(),
            subtype_id=work.get("subtype"),
            specifiers=specifiers,
            modifier=work.get("modifier", "none"),
            reason=work.get("reason") or None,
        )
        self.dsm_current_eval = evaluation
        return evaluation

    def _refresh_dsm_live(self) -> None:
        """Update header, status chips and criterion chips in place (no reflow)."""

        if self.closed or self.screen != "workbench" or not self.dsm_selected:
            return
        evaluation = self.evaluate_current_dsm()
        if evaluation is None:
            return
        palette = self.palette
        from .widgets.chips import criterion_chip_colors, status_label

        try:
            code_label = getattr(self, "dsm_code_label", None)
            if code_label is not None and code_label.winfo_exists():
                code_label.configure(text=f"ICD-10-CM {evaluation.icd10_code or 'no code'}")
            badge = getattr(self, "dsm_status_badge", None)
            if badge is not None and badge.winfo_exists():
                status_text = status_label(evaluation.status)
                if evaluation.provisional and evaluation.status != "meets_threshold":
                    status_text += " · Provisional"
                badge.configure(
                    text=status_text,
                    fg=palette.alert if evaluation.status == "excluded" else palette.accent_dark,
                    bg=palette.alert_bg if evaluation.status == "excluded" else palette.chip_bg,
                )
            header_label = getattr(self, "dsm_header_label", None)
            if header_label is not None and header_label.winfo_exists():
                header_label.configure(text=evaluation.label)
            for criterion in evaluation.criteria:
                chip = getattr(self, "dsm_status_chips", {}).get(criterion.id)
                if chip is not None and chip.winfo_exists():
                    bg, fg = criterion_chip_colors(criterion.status, palette)
                    chip.configure(
                        text=f"{criterion.id}: {status_label(criterion.status)}",
                        bg=bg,
                        fg=fg,
                    )
                refs = getattr(self, "dsm_criterion_chips", {}).get(criterion.id)
                if refs is not None:
                    c_chip, detail = refs
                    if c_chip.winfo_exists():
                        bg, fg = criterion_chip_colors(criterion.status, palette)
                        c_chip.configure(text=status_label(criterion.status), bg=bg, fg=fg)
                    if detail.winfo_exists():
                        detail.configure(text=criterion.detail)
        except tk.TclError:
            pass

    def toggle_dsm_item(self, criterion_id: str, item_id: str, selected: bool) -> None:
        if not self.dsm_selected:
            return
        answers = self._dsm_work(self.dsm_selected)["answers"]
        current = set(answers.get(criterion_id) or [])
        if selected:
            current.add(str(item_id))
        else:
            current.discard(str(item_id))
        answers[criterion_id] = sorted(current)
        self._refresh_dsm_live()

    def set_dsm_value(self, criterion_id: str, value: bool) -> None:
        if not self.dsm_selected:
            return
        self._dsm_work(self.dsm_selected)["answers"][criterion_id] = bool(value)
        self._refresh_dsm_live()

    def set_dsm_gate(self, criterion_id: str, gate: str, value: bool, gates: list[str]) -> None:
        if not self.dsm_selected:
            return
        answers = self._dsm_work(self.dsm_selected)["answers"]
        existing = answers.get(criterion_id)
        mapping = dict(existing) if isinstance(existing, dict) else {name: False for name in gates}
        for name in gates:
            mapping.setdefault(name, False)
        mapping[gate] = bool(value)
        answers[criterion_id] = mapping
        self._refresh_dsm_live()

    def set_dsm_duration(self, criterion_id: str, text: str) -> None:
        if not self.dsm_selected:
            return
        answers = self._dsm_work(self.dsm_selected)["answers"]
        raw = str(text or "").strip()
        if not raw:
            answers.pop(criterion_id, None)
        else:
            try:
                months = float(raw)
            except ValueError:
                return
            if months < 0:
                return
            answers[criterion_id] = months
        self._refresh_dsm_live()

    def set_dsm_subtype(self, subtype_id: str | None) -> None:
        if not self.dsm_selected:
            return
        work = self._dsm_work(self.dsm_selected)
        if subtype_id in (None, ""):
            work["subtype"] = None
        else:
            try:
                work["subtype"] = dsm.resolve_subtype(
                    dsm.load_schema_bundle().disorder(self.dsm_selected), subtype_id
                )
            except dsm.CodeResolutionError:
                return
        self._refresh_dsm_live()

    def set_dsm_specifier(self, group_id: str, option_id: str, selected: bool) -> None:
        if not self.dsm_selected:
            return
        disorder = dsm.load_schema_bundle().disorder(self.dsm_selected)
        group = next((g for g in disorder.get("specifiers", []) if g.get("id") == group_id), None)
        if group is None:
            return
        if option_id not in {opt.get("id") for opt in group.get("options", [])}:
            return
        work = self._dsm_work(self.dsm_selected)
        values = set(work.setdefault("specifiers", {}).get(group_id, set()))
        if group.get("multiple", True):
            if selected:
                values.add(option_id)
            else:
                values.discard(option_id)
        else:
            if selected:
                values = {option_id}
            else:
                values.discard(option_id)
        if values:
            work["specifiers"][group_id] = values
        else:
            work["specifiers"].pop(group_id, None)
        self._refresh_dsm_live()

    def clear_dsm_specifier_group(self, group_id: str) -> None:
        if not self.dsm_selected:
            return
        self._dsm_work(self.dsm_selected).setdefault("specifiers", {}).pop(group_id, None)
        self._refresh_dsm_live()

    def set_dsm_modifier(self, modifier: str) -> None:
        if not self.dsm_selected or modifier not in dsm.VALID_MODIFIERS:
            return
        self._dsm_work(self.dsm_selected)["modifier"] = modifier
        self._refresh_dsm_live()

    def set_dsm_reason(self, text: str) -> None:
        if not self.dsm_selected:
            return
        self._dsm_work(self.dsm_selected)["reason"] = str(text or "").strip()
        self._refresh_dsm_live()

    def apply_dsm_hints(self) -> None:
        if not self.dsm_selected:
            return
        hints = self.dsm_hints.get(self.dsm_selected, {})
        if not hints:
            return
        answers = self._dsm_work(self.dsm_selected)["answers"]
        for criterion_id, hint in hints.items():
            current = set(answers.get(criterion_id) or [])
            current.update(str(item) for item in hint.get("items", []))
            answers[criterion_id] = sorted(current)
        self.dsm_hints.pop(self.dsm_selected, None)
        if self.screen == "workbench":
            self.render()

    def _endorsed_risk_reasons(self, disorder: dict[str, Any], answers: dict[str, Any]) -> list[str]:
        reasons: list[str] = []
        if disorder.get("id") in ("t_self_harm", "r_suicidal_ideation"):
            first = next(iter(disorder.get("criteria", [])), None)
            if first and answers.get(str(first.get("id"))) is True:
                reasons.append(f"A self-harm or suicide-related entry was endorsed: {disorder['name']}.")
        tokens = ("suicid", "self-harm", "self harm", "harming myself", "thoughts of death", "ending my life")
        for criterion in disorder.get("criteria", []) or []:
            if criterion.get("kind") != "symptom_count":
                continue
            checked = set(answers.get(str(criterion.get("id"))) or [])
            for item in criterion.get("items", []) or []:
                text = str(item.get("text") or "").lower()
                if str(item.get("id")) in checked and any(token in text for token in tokens):
                    reasons.append(f"A self-harm or acute safety item was endorsed in {disorder['name']}.")
                    break
        if disorder.get("risk_signal") and not reasons:
            if any(bool(value) for value in answers.values()):
                reasons.append(f"An acute safety entry was marked in {disorder['name']}.")
        return reasons

    def add_dsm_to_summary(self) -> None:
        if self.closed or not self.dsm_selected:
            return
        disorder = dsm.load_schema_bundle().disorder(self.dsm_selected)
        evaluation = self.evaluate_current_dsm()
        work = self._dsm_work(self.dsm_selected)
        risk_reasons = self._endorsed_risk_reasons(disorder, work.get("answers", {}))
        subtype_name = None
        if evaluation.subtype_id:
            subtype_name = next(
                (s.get("name") for s in disorder.get("subtypes", []) if s.get("id") == evaluation.subtype_id),
                evaluation.subtype_id,
            )
        specifier_names: list[str] = []
        for group in disorder.get("specifiers", []) or []:
            selected = evaluation.specifiers.get(str(group["id"]), ())
            for option in group.get("options", []) or []:
                if option.get("id") in selected:
                    specifier_names.append(str(option.get("name")))
        questions = [
            f"Compare {disorder['name']} with {row.get('name', row.get('disorder_id'))}: {row.get('distinguish', '')}"
            for row in disorder.get("differential", []) or []
        ]
        entry = {
            "disorder_id": disorder["id"],
            "disorder_name": disorder["name"],
            "chapter": disorder["chapter"],
            "icd10_code": evaluation.icd10_code,
            "icd10_base_code": evaluation.icd10_base_code,
            "icd10_notes": evaluation.icd10_notes,
            "status": evaluation.status,
            "provisional": evaluation.provisional,
            "modifier": evaluation.modifier,
            "subtype_id": evaluation.subtype_id,
            "subtype_name": subtype_name,
            "specifiers": {k: list(v) for k, v in evaluation.specifiers.items()},
            "active_specifiers": specifier_names,
            "reason": evaluation.reason,
            "label": evaluation.label,
            "criteria": evaluation.as_dict()["criteria"],
            "flagged_criteria": [
                item for item in evaluation.as_dict()["criteria"] if item["status"] != "unchecked"
            ],
            "differential_questions": questions,
            "risk_note": disorder.get("risk", ""),
            "age_at_evaluation": self._dsm_age_value(),
        }
        if self.store.mode == "ephemeral" or self.store.unlocked:
            try:
                self.store.add_dsm_entry(entry)
                self.dsm_entries_cache = list(self.store.dsm_entries())
            except storage.VaultError as exc:
                self.export_status_text.set(str(exc))
                self.dsm_entries_cache.append(entry)
        else:
            self.dsm_entries_cache.append(entry)
        self.export_status_text.set(
            f"Added {disorder['name']} to the clinician summary (current code {evaluation.icd10_code or 'none'}). "
            "It remains a reference checkpoint, not a diagnosis."
        )
        if risk_reasons:
            self.trigger_crisis(risk_reasons[0])
        if self.screen == "workbench":
            self.render()

    # --------------------------------------------------------- local PDF link
    def _pdf_index_override(self) -> Any:
        import os

        raw = os.environ.get("MHC_PDF_INDEX_PATH")
        return raw if raw else None

    def save_pdf_link_from_entry(self) -> None:
        if self.closed:
            return
        path_text = self.pdf_path_var.get().strip() if hasattr(self, "pdf_path_var") else ""
        try:
            resolved = dsm.validate_pdf_path(path_text)
            pages = dict(self.pdf_index.get("pages") or {})
            override = self._pdf_index_override()
            target = dsm.save_pdf_index(str(resolved), pages, path=override)
        except (dsm.PDFIndexError, OSError) as exc:
            self.pdf_status_text.set(str(exc))
            return
        self.pdf_index = {"pdf_path": str(resolved), "pages": pages}
        self.pdf_path_var.set(str(resolved))
        self.pdf_status_text.set(
            f"Local PDF link saved to {target}. The PDF was not copied, uploaded or bundled."
        )
        self.render()

    def clear_pdf_link(self) -> None:
        if self.closed:
            return
        try:
            override = self._pdf_index_override()
            target = dsm.save_pdf_index("", {}, path=override)
        except (dsm.PDFIndexError, OSError) as exc:
            self.pdf_status_text.set(str(exc))
            return
        self.pdf_index = {"pdf_path": "", "pages": {}}
        if hasattr(self, "pdf_path_var"):
            self.pdf_path_var.set("")
        self.pdf_status_text.set(f"Local PDF link cleared in {target}. No PDF file was touched.")
        self.render()

    def save_disorder_pdf_page(self, disorder_id: str, text: str) -> None:
        raw = str(text or "").strip()
        try:
            page = int(raw)
        except ValueError:
            self.pdf_status_text.set("Enter a whole page number of 1 or more.")
            self.render()
            return
        if page < 1:
            self.pdf_status_text.set("Enter a whole page number of 1 or more.")
            self.render()
            return
        pages = dict(self.pdf_index.get("pages") or {})
        pages[disorder_id] = page
        try:
            target = dsm.save_pdf_index(
                str(self.pdf_index.get("pdf_path") or ""), pages, path=self._pdf_index_override()
            )
        except (dsm.PDFIndexError, OSError) as exc:
            self.pdf_status_text.set(str(exc))
            self.render()
            return
        self.pdf_index = {"pdf_path": str(self.pdf_index.get("pdf_path") or ""), "pages": pages}
        self.pdf_status_text.set(f"Saved page {page} for {disorder_id} in the local index ({target}).")
        if self.screen == "workbench":
            self.render()

    # ------------------------------------------------------------ trends/export
    def build_report(self) -> dict[str, Any]:
        records = self.all_records()
        screeners: list[dict[str, Any]] = []
        for record in records:
            if record.get("kind") != "screener":
                continue
            instrument_id = record.get("instrument_id")
            try:
                name = list_instruments()[0].title if False else next(
                    (item.title for item in list_instruments() if item.id == instrument_id),
                    str(instrument_id),
                )
            except Exception:
                name = str(instrument_id)
            screeners.append(
                {
                    "instrument_id": instrument_id,
                    "name": name,
                    "completed_at": record.get("timestamp"),
                    "score": record.get("score"),
                    "max_score": record.get("max_score", 6),
                    "threshold": record.get("threshold"),
                    "at_or_above_threshold": record.get("at_or_above_threshold"),
                    "answers": record.get("answers"),
                    "item_endorsements": record.get("item_endorsements") or [],
                    "calculation_lines": record.get("item_endorsements") or [],
                }
            )
        cross = None
        if self.cc_result is not None:
            cross = self.cc_result.as_dict()
        else:
            latest = storage.latest_cross_cutting(records)
            if latest:
                cross = latest.get("cross_cutting")
        whodas = None
        if self.whodas_result is not None:
            whodas = self.whodas_result.as_dict()
        else:
            latest_w = storage.latest_whodas(records)
            if latest_w:
                whodas = latest_w.get("whodas")
        return reports.build_report_data(
            {
                "privacy_mode": "ephemeral" if self.store.mode == "ephemeral" else ("encrypted_vault_unlocked" if self.store.unlocked else "encrypted_vault_locked"),
                "screeners": screeners,
                "cross_cutting": cross,
                "whodas": whodas,
                "stressors": self.stressor_tags,
                "cultural_context": self.cultural_responses,
                "notes": self.session_notes,
                "medication_or_routine_note": self.med_note,
                "dsm_entries": self.all_dsm_entries(),
                "safety_plan": self.all_safety_plan(),
                "crisis_flags": list(self.crisis_reasons),
            }
        )

    def render_report_preview(self, fmt: str = "md") -> str | bytes:
        return reports.render_report(self.build_report(), fmt)

    def refresh_report_preview(self) -> None:
        if self.closed:
            return
        self.report_data = self.build_report()
        try:
            text = str(reports.render_report(self.report_data, "md"))
            if getattr(self, "export_preview", None) is not None and self.export_preview.winfo_exists():
                self.export_preview.configure(state="normal")
                self.export_preview.delete("1.0", "end")
                self.export_preview.insert("1.0", text)
                self.export_preview.configure(state="disabled")
            self.export_status_text.set("Preview refreshed from current session data.")
        except tk.TclError:
            pass

    def export_report_to(self, fmt: str, path: Any) -> Any:
        data = self.build_report()
        try:
            target = reports.write_report(path, fmt, data)
        except reports.ReportError as exc:
            self.export_status_text.set(str(exc))
            return None
        self.report_data = data
        self.export_status_text.set(
            f"Saved {fmt.upper()} summary to {target}. This file is outside the app's memory; store it carefully."
        )
        return target

    def export_report(self, fmt: str, path: Any = None) -> Any:
        if self.closed:
            return None
        normalized = fmt.lower().lstrip(".")
        if path is None:
            try:
                from tkinter import filedialog

                extension = {"md": ".md", "markdown": ".md", "json": ".json", "pdf": ".pdf"}.get(normalized)
                if extension is None:
                    self.export_status_text.set(f"Unsupported export format: {fmt!r}")
                    return None
                chosen = filedialog.asksaveasfilename(
                    parent=self.root,
                    title="Export clinician prep summary",
                    defaultextension=extension,
                    initialfile=f"mental-health-check-summary{extension}",
                    filetypes=[("Summary", f"*{extension}")],
                )
            except tk.TclError:
                self.export_status_text.set("Could not open the save dialog.")
                return None
            if not chosen:
                self.export_status_text.set("Export canceled. No file was written.")
                return None
            path = chosen
        return self.export_report_to(normalized, path)

    # ---------------------------------------------------------- safety plan
    def safety_plan_current(self) -> dict[str, str]:
        return self.all_safety_plan()

    def save_safety_plan(self) -> None:
        if self.closed:
            return
        plan: dict[str, str] = {}
        for field_id, widget in self.safety_plan_entries.items():
            try:
                value = widget.get("1.0", "end").strip()
            except tk.TclError:
                value = ""
            if value:
                plan[field_id] = value
        self.safety_plan = dict(plan)
        if self.store.mode == "ephemeral":
            try:
                self.store.set_safety_plan(plan)
                self.safety_status_text.set("Safety plan saved in memory for this session only.")
            except storage.VaultError as exc:
                self.safety_status_text.set(str(exc))
        elif self.store.unlocked:
            try:
                self.store.set_safety_plan(plan)
                self.safety_status_text.set("Safety plan saved to the local encrypted vault.")
            except storage.VaultError as exc:
                self.safety_status_text.set(str(exc))
        else:
            self.safety_status_text.set(
                "Safety plan kept in memory only. The encrypted vault is locked; unlock it to save."
            )

    def clear_safety_plan_fields(self) -> None:
        if self.closed:
            return
        for widget in self.safety_plan_entries.values():
            try:
                widget.delete("1.0", "end")
            except tk.TclError:
                pass
        self.safety_status_text.set("Fields cleared. Press Save safety plan to store an empty plan.")

    # ------------------------------------------------------------ theme/vault
    def apply_theme(self, name: str) -> None:
        if self.closed:
            return
        new_palette = get_palette(name)
        if new_palette.name != name:
            return
        old = self.palette
        self.palette = new_palette
        self.theme_name = name
        mapping: dict[str, str] = {}
        for field in (
            "bg", "surface", "surface_alt", "ink", "muted", "accent",
            "accent_dark", "accent_hover", "accent_soft", "accent_soft_light",
            "accent_soft_selected", "border", "border_strong", "focus",
            "disabled_bg", "disabled_fg", "urgent_bg", "urgent_border",
            "urgent_title", "urgent_body", "result_bg", "result_border",
            "result_accent", "chip_bg", "alert_bg", "alert_border",
        ):
            old_value = getattr(old, field)
            if old_value != getattr(new_palette, field):
                mapping[old_value.lower()] = getattr(new_palette, field)
        self._retint_widget(self.shell, mapping)
        try:
            self.root.configure(bg=new_palette.bg)
        except tk.TclError:
            pass
        self.render()
        self._save_session_preferences()

    def _retint_widget(self, widget: tk.Misc, mapping: dict[str, str]) -> None:
        for option in ("bg", "fg", "activebackground", "activeforeground", "highlightbackground", "highlightcolor"):
            try:
                current = str(widget.cget(option)).lower()
            except tk.TclError:
                continue
            replacement = mapping.get(current)
            if replacement:
                try:
                    widget.configure(**{option: replacement})
                except tk.TclError:
                    pass
        for child in widget.winfo_children():
            self._retint_widget(child, mapping)

    def apply_font_scale(self, name: str) -> None:
        if self.closed or name not in FONT_SCALES:
            return
        self.font_scale_name = name
        self._setup_fonts()
        self.render()
        self._save_session_preferences()

    def set_reduced_motion(self, value: bool) -> None:
        self.reduced_motion = bool(value)
        self._save_session_preferences()

    def toggle_dark_mode(self) -> None:
        self.apply_theme("light" if self.theme_name == "dark" else "dark")

    def _save_session_preferences(self) -> None:
        if self.store.mode == "vault" and self.store.unlocked:
            try:
                self.store.set_settings(
                    {
                        "theme": self.theme_name,
                        "font_scale": self.font_scale_name,
                        "reduced_motion": self.reduced_motion,
                    },
                    save=False,
                )
            except storage.VaultError:
                pass

    def _sync_status_messages(self) -> None:
        try:
            self.vault_status_text.set(self.privacy_mode_summary())
            self._update_privacy_badge()
        except tk.TclError:
            pass

    def switch_to_ephemeral(self) -> None:
        if self.closed:
            return
        if self.store.mode == "vault":
            try:
                self.store.lock()
            except Exception:
                pass
        self.store = storage.EphemeralStore()
        self.vault = None
        self.dsm_entries_cache = self.all_dsm_entries()
        self.vault_status_text.set(
            "Switched to Ephemeral Session Mode. Zero disk writes from now on. The previous vault file, if any, was left untouched."
        )
        self._sync_status_messages()
        if self.screen == "settings":
            self.render()

    def create_vault(self, passphrase: str) -> bool:
        if self.closed:
            return False
        try:
            vault = storage.Vault(self.vault_path)
            vault.create(passphrase)
        except storage.VaultError as exc:
            self.vault_status_text.set(str(exc))
            return False
        self.vault = vault
        self.store = vault
        self.dsm_entries_cache = []
        self.vault_status_text.set(
            f"Encrypted vault created at {self.vault_path}. It is unlocked for this session. Keep your passphrase safe; it cannot be recovered."
        )
        self._sync_status_messages()
        if self.screen == "settings":
            self.render()
        return True

    def create_vault_from_entry(self) -> None:
        passphrase = self.vault_passphrase_var.get() if hasattr(self, "vault_passphrase_var") else ""
        if self.create_vault(passphrase):
            try:
                self.vault_passphrase_var.set("")
            except tk.TclError:
                pass

    def unlock_vault(self, passphrase: str) -> bool:
        if self.closed:
            return False
        try:
            vault = self.vault or storage.Vault(self.vault_path)
            vault.unlock(passphrase)
        except storage.VaultError as exc:
            self.vault_status_text.set(str(exc))
            return False
        self.vault = vault
        self.store = vault
        self.dsm_entries_cache = vault.dsm_entries()
        self.safety_plan = vault.safety_plan()
        self.cultural_responses = {str(k): str(v) for k, v in vault.cultural_context().items()}
        settings = vault.settings()
        if settings.get("theme") in ("light", "dark", "high_contrast"):
            self.theme_name = str(settings["theme"])
            self.palette = get_palette(self.theme_name)
        if settings.get("font_scale") in FONT_SCALES:
            self.font_scale_name = str(settings["font_scale"])
            self._setup_fonts()
        if isinstance(settings.get("reduced_motion"), bool):
            self.reduced_motion = settings["reduced_motion"]
        self.vault_status_text.set(
            f"Encrypted vault unlocked. {len(vault.records())} record(s) loaded from {self.vault_path}."
        )
        self._sync_status_messages()
        if self.screen == "settings":
            self.render()
        return True

    def unlock_vault_from_entry(self) -> None:
        passphrase = self.vault_passphrase_var.get() if hasattr(self, "vault_passphrase_var") else ""
        if self.unlock_vault(passphrase):
            try:
                self.vault_passphrase_var.set("")
            except tk.TclError:
                pass

    def lock_vault(self) -> None:
        if self.closed:
            return
        if self.store.mode == "vault":
            self.store.lock()
            self.vault_status_text.set(
                "Vault locked. No vault data is loaded in memory. The encrypted file stays on disk."
            )
        else:
            self.vault_status_text.set("No vault is active. The app is in Ephemeral Session Mode.")
        self._sync_status_messages()
        if self.screen == "settings":
            self.render()

    def wipe_vault(self) -> None:
        if self.closed:
            return
        try:
            vault = self.vault or storage.Vault(self.vault_path)
            vault.wipe()
        except storage.VaultError as exc:
            self.vault_status_text.set(str(exc))
            return
        self.vault = None
        self.store = storage.EphemeralStore()
        self.dsm_entries_cache = []
        self.safety_plan = {}
        self.cultural_responses = {}
        self.vault_status_text.set(
            "Vault wiped. The local encrypted file was deleted. The app is back in Ephemeral Session Mode."
        )
        self._sync_status_messages()
        if self.screen == "settings":
            self.render()


def create_app(root: tk.Misc | None = None) -> App:
    """Create the Tk root when needed and return the ready application."""

    if root is None:
        root = tk.Tk()
    return App(root)
