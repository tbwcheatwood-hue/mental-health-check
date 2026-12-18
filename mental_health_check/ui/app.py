"""Calm, keyboard-accessible Tk interface for Mental Health Check.

This module contains no scoring logic. All scores and result text come from
``screening.Session``. In the default Ephemeral Session Mode, answers live only
in memory. Nothing here opens network connections, logs answers, or sends data.
"""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from types import SimpleNamespace
from tkinter import font as tkfont
from tkinter import ttk
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Callable, Iterable

from .. import adaptive, ai_summary, dsm, reports, storage
from ..instruments import get_instrument, list_instruments
from ..scales import active_question_numbers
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

try:  # Shared tactile widgets are supplied by the widgets package.
    from .widgets import controls as control_widgets
except ImportError:  # pragma: no cover - fallback for isolated module use
    control_widgets = None  # type: ignore[assignment]

try:
    from . import icons as icon_lib
except ImportError:  # pragma: no cover - fallback for isolated module use
    icon_lib = None  # type: ignore[assignment]


def _token(palette: Any, name: str, fallback: str | None = None) -> str:
    """Read a design token with compatibility for older palette objects."""

    value = getattr(palette, name, None)
    if isinstance(value, str) and value:
        return value
    if fallback is not None:
        return fallback
    legacy = {
        "canvas": "bg",
        "rail": "surface_alt",
        "surface_hover": "accent_soft_light",
        "modal": "surface",
        "text_primary": "ink",
        "text_secondary": "muted",
        "text_muted": "muted",
        "accent_tint": "accent_soft",
        "crisis": "alert",
        "specular_top": "border",
    }
    return str(getattr(palette, legacy.get(name, name), palette.bg))


def _draw_icon(
    canvas: tk.Canvas, app: Any, name: str, x: int, y: int, *, size: int = 18,
    color: str | None = None, tags: Any = None,
) -> None:
    color = color or _token(app.palette, "text_secondary")
    drawer = getattr(icon_lib, "draw_icon", None) if icon_lib is not None else None
    if callable(drawer):
        try:
            drawer(canvas, name, x, y, size=size, color=color, tags=tags)
            return
        except (tk.TclError, TypeError, ValueError):
            pass
    glyph = {
        "home": "⌂", "screeners": "≡", "trends": "↗", "export": "⇩",
        "safety": "✚", "settings": "⚙", "workbench": "§", "search": "⌕",
        "shield": "◇", "lock": "▣", "copy": "⧉", "check": "✓", "info": "i",
        "warning": "!", "close": "×", "sparkle": "✦", "moon": "◐", "sun": "○",
    }.get(name, "·")
    try:
        canvas.create_text(x, y, text=glyph, fill=color, font=("TkDefaultFont", max(9, size - 4), "bold"), tags=tags)
    except tk.TclError:
        pass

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


def _apply_legacy_palette(palette: Any) -> None:
    """Sync the legacy module-level tokens with the active theme palette."""

    global BG, SURFACE, INK, MUTED, TEAL, TEAL_DARK, TEAL_HOVER
    global SAGE, SAGE_LIGHT, SAGE_SELECTED, BORDER, BORDER_STRONG, FOCUS
    global DISABLED_BG, DISABLED_FG, URGENT_BG, URGENT_BORDER, AMBER_DARK
    global AMBER_BODY, RESULT_BG, RESULT_BORDER, RESULT_ACCENT

    BG = palette.bg
    SURFACE = palette.surface
    INK = palette.ink
    MUTED = palette.muted
    TEAL = palette.accent
    TEAL_DARK = palette.accent_dark
    TEAL_HOVER = palette.accent_hover
    SAGE = palette.accent_soft
    SAGE_LIGHT = palette.surface_alt
    SAGE_SELECTED = palette.accent_soft_selected
    BORDER = palette.border
    BORDER_STRONG = palette.border_strong
    FOCUS = palette.focus
    DISABLED_BG = palette.disabled_bg
    DISABLED_FG = palette.disabled_fg
    URGENT_BG = palette.urgent_bg
    URGENT_BORDER = palette.urgent_border
    AMBER_DARK = palette.urgent_title
    AMBER_BODY = palette.urgent_body
    RESULT_BG = palette.result_bg
    RESULT_BORDER = palette.result_border
    RESULT_ACCENT = palette.result_accent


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
        self.question_focus_widgets: dict[int, tk.Widget] = {}
        self.first_question_focus_widget: tk.Widget | None = None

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
        self._wheel_bindings: list[tuple[str, str]] = []
        self._focus_after_id: str | None = None
        self._ensure_visible_after_id: str | None = None
        self._screener_refresh_after_id: str | None = None
        self._atmosphere_key: tuple[int, int, str, bool] | None = None
        self._syncing_screener_var = False
        self._screener_keyboard_input = False

        # ---------------------------------------------------- upgraded state
        self.palette = get_palette("dark")
        _apply_legacy_palette(self.palette)
        self.theme_name = "dark"
        self.font_scale_name = "normal"
        self.density_name = "default"
        self.reduced_motion = False
        self.toast_widgets: list[tk.Frame] = []
        self._toast_after_ids: list[str] = []
        self.extra_buttons: dict[str, tk.Button] = {}
        self.nav_buttons: dict[str, tk.Button] = {}
        self._sidebar_collapsed = False
        self._closing_guard = False
        self._bg_queue: queue.Queue[Any] = queue.Queue()
        self._bg_polling = False
        self._bg_active = 0
        self._bg_after_id: str | None = None
        self._wrap_bind_id: str | None = None
        self._state_generation = 0
        self._palette_prev_focus: tk.Misc | None = None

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
        self.dsm_hints_applied: set[str] = set()
        self.dsm_item_vars: dict[tuple[str, str], tk.BooleanVar] = {}
        self.dsm_gate_vars: dict[tuple[str, str], tk.BooleanVar] = {}
        self.dsm_value_vars: dict[str, tk.BooleanVar] = {}
        self.dsm_specifier_vars: dict[Any, Any] = {}
        self.dsm_modifier_var: tk.StringVar | None = None

        # Safety, crisis and export state
        self.safety_plan: dict[str, str] = {}
        self.safety_plan_entries: dict[str, tk.Text] = {}
        self.safety_flag = False
        self.safety_var: tk.BooleanVar | None = None
        self.crisis_reasons: tuple[str, ...] = ()
        self.crisis_acknowledged = False
        self.crisis_banner_frame: tk.Frame | None = None
        self.last_results: dict[str, Any] = {}
        self.prefilled_questions: set[int] = set()
        self.screener_category = "Quick Triage"
        self.screener_query = ""
        self.screener_search_var = tk.StringVar(master=self.root, value="")
        try:
            self._screener_trace_id: str | None = self.screener_search_var.trace_add(
                "write", self._on_screener_search_changed
            )
        except (AttributeError, tk.TclError):
            self._screener_trace_id = None
        self.focus_mode = False
        self.focus_index = 0
        self.export_status_text = tk.StringVar(master=self.root, value="")
        # Opt-in local-only AI Clinician Summary state (default OFF, no network).
        self.ai_settings: dict[str, Any] = ai_summary.default_ai_settings()
        self.export_mode = "deterministic"
        self.ai_draft: dict[str, Any] | None = None
        self.ai_payload: dict[str, Any] | None = None
        self.ai_payload_visible = False
        self.ai_loading = False
        self._ai_request_id = 0
        self._ai_cancel_event: threading.Event | None = None
        self.ai_enabled_var = tk.BooleanVar(master=self.root, value=False)
        self.ai_allow_lan_var = tk.BooleanVar(master=self.root, value=False)
        self.ai_include_trends_var = tk.BooleanVar(master=self.root, value=False)
        self.ai_base_url_var = tk.StringVar(master=self.root, value=ai_summary.DEFAULT_BASE_URLS["lm_studio"])
        self.ai_model_var = tk.StringVar(master=self.root, value="")
        self._syncing_ai_vars = False
        self._ai_base_url_trace_id = self.ai_base_url_var.trace_add("write", self._on_ai_var_changed)
        self._ai_model_trace_id = self.ai_model_var.trace_add("write", self._on_ai_var_changed)
        self.ai_temperature_var = tk.StringVar(master=self.root, value="0.1")
        self.ai_timeout_var = tk.StringVar(master=self.root, value="60")
        self.ai_progress_text = tk.StringVar(master=self.root, value="")
        self.ai_error_text = tk.StringVar(master=self.root, value="")
        self.ai_status_text = tk.StringVar(master=self.root, value="")
        self.ai_endpoint_status_text = tk.StringVar(master=self.root, value="Local endpoint allowed.")
        self.ai_connection_status_text = tk.StringVar(master=self.root, value="")
        self.ai_summary_hint_text = tk.StringVar(master=self.root, value="")
        self.ai_payload_widget: tk.Text | None = None
        self.vault_status_text = tk.StringVar(master=self.root, value="")
        self.pdf_status_text = tk.StringVar(master=self.root, value="")
        self.safety_status_text = tk.StringVar(master=self.root, value="")
        self.privacy_badge_text = tk.StringVar(master=self.root, value="")
        self.overview_summary_text = tk.StringVar(master=self.root, value="")
        self.palette_window: tk.Toplevel | None = None
        self.trend_charts: dict[str, tk.Canvas] = {}
        self.result_gauge: tk.Canvas | None = None
        self.focus_next_button: tk.Button | None = None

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
        mono = _pick_font(
            self.root,
            ("JetBrains Mono", "DejaVu Sans Mono", "Liberation Mono", "Noto Sans Mono"),
            "TkFixedFont",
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
            "eyebrow": (sans, 9, "bold"),
            "metric": (sans, 13, "bold"),
            "score": (sans, 22, "bold"),
            "kbd": (mono, 9, "bold"),
            "mono": (mono, 11),
            "mono_small": (mono, 10),
            "mono_bold": (mono, 11, "bold"),
        }
        self.fonts = scaled_fonts(self.fonts, FONT_SCALES.get(self.font_scale_name, 1.0))

    def _setup_root(self) -> None:
        self.root.title(APP_NAME)
        self.root.configure(bg=BG)
        self.root.minsize(1080, 680)
        width, height = 1280, 800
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
        self.root.bind("<Escape>", self._on_escape_key)
        self.root.bind("<Key>", self._on_focus_key, add="+")

    def _setup_ttk(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        palette = self.palette
        style.configure(
            "Calm.Vertical.TScrollbar",
            background=palette.border_strong,
            troughcolor=palette.bg,
            bordercolor=palette.bg,
            darkcolor=palette.border_strong,
            lightcolor=palette.border_strong,
            arrowcolor=palette.accent,
            relief="flat",
            gripcount=0,
            arrowsize=0,
            width=8,
        )
        style.map(
            "Calm.Vertical.TScrollbar",
            background=[("active", palette.accent), ("pressed", palette.accent_dark)],
        )
        style.configure(
            "Treeview",
            background=palette.surface,
            fieldbackground=palette.surface,
            foreground=palette.ink,
            bordercolor=palette.border,
        )
        style.map(
            "Treeview",
            background=[("selected", palette.accent_soft_selected)],
            foreground=[("selected", palette.ink)],
        )
        style.configure(
            "TCombobox",
            fieldbackground=palette.surface,
            background=palette.surface_alt,
            foreground=palette.ink,
            arrowcolor=palette.ink,
        )

    def _build_shell(self) -> None:
        canvas_bg = _token(self.palette, "canvas", self.palette.bg)
        self.shell = tk.Frame(self.root, bg=canvas_bg)
        self.shell.pack(fill="both", expand=True)
        self.shell.grid_rowconfigure(0, weight=0)
        self.shell.grid_rowconfigure(1, weight=0)
        self.shell.grid_rowconfigure(2, weight=1)
        self.shell.grid_columnconfigure(0, weight=1)
        self._build_masthead()
        self.banner_slot = tk.Frame(self.shell, bg=canvas_bg)
        self.banner_slot.grid(row=1, column=0, sticky="ew")
        self._build_body()
        self.toast_layer = tk.Frame(self.shell, bg=canvas_bg)
        self.toast_layer.place(relx=1.0, rely=1.0, anchor="se", x=-22, y=-20)
        try:
            self.toast_layer.lift()
        except tk.TclError:
            pass
        self._update_crisis_banner()
        self._update_privacy_badge()

    def _build_masthead(self) -> None:
        canvas_bg = _token(self.palette, "canvas", BG)
        wrapper = tk.Frame(self.shell, bg=canvas_bg)
        wrapper.grid(row=0, column=0, sticky="ew")
        # 1px top specular hairline and lower hairline frame the command bar.
        tk.Frame(
            wrapper, bg=_token(self.palette, "specular_top", BORDER), height=1
        ).pack(side="top", fill="x")
        rule = tk.Frame(wrapper, bg=BORDER, height=1)
        rule.pack(side="bottom", fill="x")
        header = tk.Frame(wrapper, bg=canvas_bg, padx=24, pady=12)
        header.pack(fill="x")

        brand = tk.Frame(header, bg=canvas_bg)
        brand.pack(side="left", anchor="w")
        mark = tk.Canvas(
            brand, width=34, height=34, bg=canvas_bg, highlightthickness=0, bd=0
        )
        mark.pack(side="left", padx=(0, 10))
        mark.create_oval(2, 2, 32, 32, fill=_token(self.palette, "accent_tint", SAGE), outline="")
        _draw_icon(mark, self, "shield", 17, 17, size=17, color=TEAL)
        brand_text = tk.Frame(brand, bg=canvas_bg)
        brand_text.pack(side="left", anchor="w")
        tk.Label(
            brand_text,
            text=BRAND_OVERLINE,
            font=self.fonts["brand"],
            fg=TEAL,
            bg=canvas_bg,
            anchor="w",
        ).pack(anchor="w")
        tk.Label(
            brand_text,
            text=APP_NAME,
            font=self.fonts["brand_title"],
            fg=INK,
            bg=canvas_bg,
            anchor="w",
        ).pack(anchor="w", pady=(1, 0))

        self.reset_button = self._make_button(
            header, "Reset", self.reset, kind="secondary", key="reset", padx=16, pady=8
        )
        self.reset_button.pack(side="right", anchor="center")
        layout.add_status_controls(self, header)

    def _build_body(self) -> None:
        canvas_bg = _token(self.palette, "canvas", BG)
        self.body = tk.Frame(self.shell, bg=canvas_bg)
        self.body.grid(row=2, column=0, sticky="nsew")
        self.body.grid_rowconfigure(0, weight=1)
        self.body.grid_columnconfigure(0, weight=0)
        self.body.grid_columnconfigure(1, weight=1)
        self.body.grid_columnconfigure(2, weight=0)

        layout.build_sidebar(self, self.body)

        self.main_wrap = tk.Frame(self.body, bg=canvas_bg)
        self.main_wrap.grid(row=0, column=1, sticky="nsew")
        self.main_wrap.grid_rowconfigure(0, weight=1)
        self.main_wrap.grid_columnconfigure(0, weight=1)
        # Reserve the scrollbar gutter so showing or hiding it does not reflow text.
        self.main_wrap.grid_columnconfigure(1, minsize=14)

        self.canvas = tk.Canvas(
            self.main_wrap, bg=canvas_bg, highlightthickness=0, borderwidth=0, takefocus=False
        )
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.scrollbar = ttk.Scrollbar(
            self.main_wrap,
            orient="vertical",
            command=self.canvas.yview,
            style="Calm.Vertical.TScrollbar",
        )
        self.scrollbar.grid(row=0, column=1, sticky="ns", padx=(0, 4), pady=(16, 16))
        self._scrollbar_visible = True
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.main = tk.Frame(self.canvas, bg=canvas_bg)
        self._wrap_bind_id = None
        self._canvas_window = self.canvas.create_window(
            (0, 0), window=self.main, anchor="n", width=860
        )
        self.main.bind("<Configure>", self._on_main_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind("<Enter>", self._bind_mousewheel)
        self.canvas.bind("<Leave>", self._unbind_mousewheel)

        self._build_urgent_panel()

    def _build_urgent_panel(self) -> None:
        palette = self.palette
        panel = tk.Frame(
            self.body,
            bg=palette.urgent_bg,
            highlightthickness=1,
            highlightbackground=palette.urgent_border,
            highlightcolor=palette.urgent_border,
            padx=18,
            pady=16,
            width=288,
        )
        panel.grid(row=0, column=2, sticky="new", padx=(2, 22), pady=(24, 24))
        self.urgent_help_frame = panel
        labels: list[tk.Label] = []

        def add_label(text: str, pady: Any = 0, **kwargs: Any) -> tk.Label:
            label = tk.Label(panel, text=text, bg=palette.urgent_bg, justify="left", anchor="w", **kwargs)
            label.pack(fill="x", pady=pady)
            labels.append(label)
            return label

        accent = tk.Frame(panel, bg=palette.urgent_title, height=3, width=36)
        accent.pack(anchor="w", pady=(0, 10))
        accent.pack_propagate(False)
        add_label("Urgent help", font=self.fonts["urgent_title"], fg=palette.urgent_title)
        add_label(
            "Do not wait for a score.",
            font=self.fonts["body_bold"],
            fg=palette.urgent_title,
            pady=(10, 2),
        )
        add_label(
            "Neither questionnaire assesses immediate safety.",
            font=self.fonts["body"],
            fg=palette.urgent_body,
            wraplength=244,
        )
        divider = tk.Frame(panel, bg=palette.urgent_border, height=1)
        divider.pack(fill="x", pady=12)
        add_label("United States", font=self.fonts["overline"], fg=palette.urgent_title)
        add_label(
            "Call or text 988",
            font=self.fonts["urgent_big"],
            fg=INK,
            pady=(8, 0),
        )
        add_label("For crisis support.", font=self.fonts["body"], fg=palette.urgent_body)
        add_label("Call 911", font=self.fonts["urgent_big"], fg=INK, pady=(12, 0))
        add_label(
            "For immediate physical danger.", font=self.fonts["body"], fg=palette.urgent_body
        )
        add_label(
            "These are U.S. numbers. Outside the United States, contact your local "
            "emergency or crisis service.",
            font=self.fonts["small"],
            fg=palette.urgent_body,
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
        shared = getattr(control_widgets, "make_button", None) if control_widgets is not None else None
        if callable(shared):
            try:
                button = shared(
                    parent,
                    self,
                    text,
                    command,
                    kind=kind,
                    key=key,
                    compact=False,
                    icon=None,
                    padx=padx,
                    pady=pady,
                    anchor=anchor,
                )
                setattr(button, "_calm_kind", kind)
                if not button.bind("<Return>"):
                    button.bind("<Return>", lambda _event, b=button: self._activate_button(b))
                if key is not None and self.buttons.get(key) is not button:
                    self.buttons[key] = button
                return button  # type: ignore[return-value]
            except (TypeError, AttributeError, tk.TclError):
                pass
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
        palette = self.palette
        if not enabled:
            button.configure(
                state="disabled",
                cursor="arrow",
                takefocus=False,
                bg=palette.disabled_bg,
                fg=palette.disabled_fg,
                disabledforeground=palette.disabled_fg,
                activebackground=palette.disabled_bg,
                activeforeground=palette.disabled_fg,
                highlightbackground=palette.disabled_bg,
                highlightcolor=palette.disabled_bg,
            )
            return
        if kind == "primary":
            button.configure(
                state="normal",
                cursor="hand2",
                takefocus=True,
                bg=palette.accent,
                fg=palette.on_accent,
                activebackground=palette.accent_hover,
                activeforeground=palette.on_accent,
                highlightbackground=palette.accent,
                highlightcolor=palette.focus,
            )
        elif kind == "ghost":
            button.configure(
                state="normal",
                cursor="hand2",
                takefocus=True,
                bg=palette.bg,
                fg=palette.accent,
                activebackground=palette.surface_alt,
                activeforeground=palette.accent_dark,
                highlightbackground=palette.bg,
                highlightcolor=palette.focus,
            )
        else:
            button.configure(
                state="normal",
                cursor="hand2",
                takefocus=True,
                bg=palette.surface,
                fg=palette.ink,
                activebackground=palette.surface_alt,
                activeforeground=palette.ink,
                highlightbackground=palette.border_strong,
                highlightcolor=palette.focus,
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
        page = tk.Frame(self.main, bg=BG, padx=30, pady=22)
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
            new_width = max(160, min(820, new_width))
            if last_width[0] == new_width:
                return
            last_width[0] = new_width
            try:
                if label.winfo_exists():
                    label.configure(wraplength=new_width)
            except tk.TclError:
                pass

        container.bind("<Configure>", adjust, add="+")
        try:
            setattr(label, "_mh_wrap_bound", True)
        except (AttributeError, tk.TclError):
            pass

    def _on_main_configure(self, _event: tk.Event) -> None:
        try:
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
            self._update_scrollbar_visibility()
        except tk.TclError:
            pass

    def _on_canvas_configure(self, event: tk.Event) -> None:
        try:
            width = max(320, int(event.width))
            measure = min(width, 860)
            x = max(0, (width - measure) // 2)
            self.canvas.coords(self._canvas_window, x, 0)
            self.canvas.itemconfigure(self._canvas_window, width=measure)
            self._draw_canvas_atmosphere(width, max(1, int(event.height)))
            self._update_scrollbar_visibility()
        except (tk.TclError, ValueError):
            pass

    def _draw_canvas_atmosphere(self, width: int, height: int) -> None:
        """Draw a barely visible dot grid in the canvas gutters."""

        key = (int(width), int(height), self.palette.name, bool(self.reduced_motion))
        if self._atmosphere_key == key:
            return
        self._atmosphere_key = key
        try:
            self.canvas.delete("atmosphere")
            if self.reduced_motion:
                return
            dot = _token(self.palette, "border", BORDER)
            step = 56
            for y in range(28, height, step):
                for x in range(28, width, step):
                    self.canvas.create_oval(
                        x, y, x + 1, y + 1, fill=dot, outline="", tags="atmosphere"
                    )
            self.canvas.tag_lower("atmosphere")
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

    def _bind_mousewheel(self, _event: tk.Event | None = None) -> None:
        if self._wheel_bound:
            return
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            try:
                func_id = self.root.bind(sequence, self._on_mousewheel, add="+")
            except tk.TclError:
                continue
            if func_id:
                self._wheel_bindings.append((sequence, func_id))
        self._wheel_bound = True

    def _unbind_mousewheel(self, _event: tk.Event | None = None) -> None:
        if not self._wheel_bound:
            return
        for sequence, func_id in list(self._wheel_bindings):
            try:
                self.root.unbind(sequence, func_id)
            except tk.TclError:
                pass
        self._wheel_bindings.clear()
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

    def _schedule_ensure_visible(self, widget: tk.Misc) -> None:
        if self.closed:
            return
        if self._ensure_visible_after_id is not None:
            try:
                self.root.after_cancel(self._ensure_visible_after_id)
            except tk.TclError:
                pass
        try:
            self._ensure_visible_after_id = self.root.after_idle(
                lambda w=widget: self._flush_ensure_visible(w)
            )
        except tk.TclError:
            self._ensure_visible_after_id = None

    def _flush_ensure_visible(self, widget: tk.Misc) -> None:
        self._ensure_visible_after_id = None
        if self.closed:
            return
        self._ensure_visible(widget)

    def _on_child_focus(self, event: tk.Event) -> None:
        target = event.widget
        if not isinstance(target, tk.Misc):
            return
        self._schedule_ensure_visible(target)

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
        self.question_focus_widgets = {}
        self.first_question_focus_widget = None
        self.screener_search_entry = None
        self.question_hint_text.set("")
        self.source_lines = ()
        self.calculation_lines = ()
        self.result_label = None
        self.result_card = None
        self.result_gauge = None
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
        # Drop references to widgets from the previous screen so they can be
        # collected and cannot leak stale answers or results.
        self.cc_submit_button = None
        self.whodas_submit_button = None
        self.focus_toggle_button = None
        self.focus_next_button = None
        self.cross_vars = {}
        self.cross_buttons = {}
        self.whodas_vars = {}
        self.whodas_buttons = {}
        self.stressor_vars = {}
        self.cultural_vars = {}
        self.safety_plan_entries = {}
        self.dsm_tree = None
        self.dsm_code_label = None
        self.dsm_status_badge = None
        self.dsm_header_label = None
        self.dsm_error_label = None
        self.dsm_search_entry = None
        self.dsm_tree_rows = {}
        self.dsm_left_pane = None
        self.dsm_pane_sash = None
        self._dsm_drag_start = None
        self.dsm_status_chips = {}
        self.dsm_criterion_chips = {}
        self.dsm_spec_code_label = None
        self.dsm_spec_code_notes = None
        self.dsm_query_var = None
        self.dsm_item_vars = {}
        self.dsm_gate_vars = {}
        self.dsm_value_vars = {}
        self.dsm_specifier_vars = {}
        self.dsm_modifier_var = None
        self.dsm_age_filter_var = None
        self.dsm_age_var = None
        self.dsm_duration_var = None
        self.dsm_reason_var = None
        self.dsm_subtype_var = None
        self.dsm_pdf_page_var = None
        self.dsm_filter_vars = {}
        self.export_preview = None
        self.export_chart = None
        self.export_status_label = None
        self.trend_charts = {}
        self.cc_chart = None
        self.whodas_chart = None
        self.whodas_gauge = None
        self.workbench_left = None
        self.workbench_right = None
        self.workbench_body = None
        self.settings_mode_label = None
        self.reduced_motion_var = None
        self.vault_pass_entry = None
        self.safety_var = None
        self.safety_resource_labels = []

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
            self._suppress_option_events = True
            try:
                self.canvas.update_idletasks()
            finally:
                self._suppress_option_events = False
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
            self._update_scrollbar_visibility()
            self.canvas.yview_moveto(0)
        except tk.TclError:
            pass
        self._normalize_page_wraps()
        try:
            width = max(1, int(self.canvas.winfo_width()))
            height = max(1, int(self.canvas.winfo_height()))
            if width > 1:
                self._on_canvas_configure(SimpleNamespace(width=width, height=height))
        except (tk.TclError, ValueError):
            pass
        self._schedule_pending_focus()

    def _normalize_page_wraps(self) -> None:
        """Make legacy static-wraplength labels fit the current page width."""

        labels: list[tk.Label] = []

        def collect(widget: tk.Misc) -> None:
            for child in widget.winfo_children():
                if isinstance(child, tk.Label) and not isinstance(child, (tk.Button, tk.Checkbutton, tk.Radiobutton)):
                    try:
                        wrap = int(float(child.cget("wraplength") or 0))
                    except (tk.TclError, ValueError):
                        wrap = 0
                    if wrap > 0 and not getattr(child, "_mh_wrap_bound", False):
                        labels.append(child)
                collect(child)

        collect(self.main)
        if not labels:
            return

        def adjust(event: tk.Event) -> None:
            try:
                page_width = int(event.width)
            except (TypeError, ValueError):
                return
            default_width = max(160, min(820, page_width - 110))
            for label in labels:
                try:
                    if not label.winfo_exists():
                        continue
                    parent_width = 0
                    try:
                        parent_width = int(label.master.winfo_width())
                    except (tk.TclError, TypeError, ValueError):
                        parent_width = 0
                    # Fit each label to its own container so split panes and
                    # cards do not inherit the full page width.
                    if parent_width > 40:
                        width = max(160, min(820, parent_width - 28))
                    else:
                        width = default_width
                    label.configure(wraplength=width)
                except tk.TclError:
                    pass

        try:
            if self._wrap_bind_id is not None:
                try:
                    self.main.unbind("<Configure>", self._wrap_bind_id)
                except tk.TclError:
                    pass
                self._wrap_bind_id = None
            self._wrap_bind_id = self.main.bind("<Configure>", adjust, add="+")
            width = self.main.winfo_width()
            if width > 1:
                adjust(SimpleNamespace(width=width))
        except tk.TclError:
            pass

    def _on_screener_search_changed(self, *_args: Any) -> None:
        if self.closed or self._syncing_screener_var:
            return
        try:
            query = self.screener_search_var.get()
        except (tk.TclError, AttributeError):
            return
        self.screener_query = query
        self.screener_category = self.screener_category or "All"
        if self.screen != "screeners":
            return
        self._pending_focus = "screener_search"
        delay_ms = 160 if self._screener_keyboard_input else 0
        self._screener_keyboard_input = False
        self._schedule_screener_refresh(delay_ms)

    def note_screener_keypress(self, _event: tk.Event | None = None) -> None:
        """Mark the next search-variable change as live keyboard typing."""

        self._screener_keyboard_input = True

    def _schedule_screener_refresh(self, delay_ms: int = 0) -> None:
        if self.closed:
            return
        if self._screener_refresh_after_id is not None:
            try:
                self.root.after_cancel(self._screener_refresh_after_id)
            except tk.TclError:
                pass
            self._screener_refresh_after_id = None
        try:
            if delay_ms > 0:
                self._screener_refresh_after_id = self.root.after(
                    int(delay_ms), self._flush_screener_refresh
                )
            else:
                self._screener_refresh_after_id = self.root.after_idle(
                    self._flush_screener_refresh
                )
        except tk.TclError:
            self._screener_refresh_after_id = None

    def _flush_screener_refresh(self) -> None:
        self._screener_refresh_after_id = None
        if self.closed or self.screen != "screeners":
            return
        self.render()

    def _cancel_scheduled_ui(self) -> None:
        for attr in (
            "_focus_after_id",
            "_ensure_visible_after_id",
            "_screener_refresh_after_id",
        ):
            after_id = getattr(self, attr, None)
            if after_id is None:
                continue
            try:
                self.root.after_cancel(after_id)
            except tk.TclError:
                pass
            setattr(self, attr, None)

    def _sync_screener_var(self, query: str | None = None) -> None:
        if query is not None:
            self.screener_query = query
        try:
            if self.screener_search_var is not None and self.screener_search_var.get() != self.screener_query:
                self._syncing_screener_var = True
                try:
                    self.screener_search_var.set(self.screener_query)
                finally:
                    self._syncing_screener_var = False
        except (tk.TclError, AttributeError):
            self._syncing_screener_var = False

    def _schedule_pending_focus(self) -> None:
        if self._focus_after_id is not None:
            try:
                self.root.after_cancel(self._focus_after_id)
            except tk.TclError:
                pass
            self._focus_after_id = None
        key = self._pending_focus
        self._pending_focus = None
        if key is None:
            return

        def move_focus() -> None:
            self._focus_after_id = None
            if self.closed:
                return
            target: tk.Misc | None = None
            if key == "__first_radio__" or key.startswith("radio_"):
                number = 1 if key == "__first_radio__" else int(key.removeprefix("radio_"))
                if key == "__first_radio__" and self.first_question_focus_widget is not None:
                    candidate = self.first_question_focus_widget
                    if candidate.winfo_exists():
                        target = candidate
                if target is None:
                    entries = self.option_buttons.get(number, [])
                    if entries:
                        target = entries[0][0]
                    else:
                        target = self.question_focus_widgets.get(number)
                if target is None:
                    target = self.buttons.get("submit")
            elif key == "screener_search":
                target = getattr(self, "screener_search_entry", None)
            elif key == "dsm_search":
                target = getattr(self, "dsm_search_entry", None)
            elif key.startswith("dsm_row_"):
                rows = getattr(self, "dsm_tree_rows", {})
                if isinstance(rows, dict):
                    target = rows.get(key.removeprefix("dsm_row_"))
            if target is None:
                target = self.buttons.get(key) or self.buttons.get("reset")
            if target is None:
                return
            try:
                if target.winfo_exists():
                    target.focus_set()
                    if key in ("screener_search", "dsm_search") and isinstance(target, (tk.Entry, ttk.Entry)):
                        target.icursor("end")
                    self._schedule_ensure_visible(target)
            except tk.TclError:
                pass

        try:
            self._focus_after_id = self.root.after_idle(move_focus)
        except tk.TclError:
            self._focus_after_id = None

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
            highlightbackground=self.palette.border,
            highlightcolor=self.palette.border,
            padx=18,
            pady=12,
        )
        privacy.pack(fill="x", pady=(16, 18))
        tk.Frame(privacy, bg=TEAL, height=2).pack(fill="x", pady=(0, 10))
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

        screen_cards: list[tk.Frame] = []
        for index, instrument in enumerate(
            (get_instrument("phq2"), get_instrument("gad2"))
        ):
            card = tk.Frame(
                cards,
                bg=SURFACE,
                highlightthickness=1,
                highlightbackground=BORDER,
                highlightcolor=BORDER,
            )
            screen_cards.append(card)
            padx = (0, 8) if index == 0 else (8, 0)
            card.grid(row=0, column=index, sticky="nsew", padx=padx)
            tk.Frame(card, bg=TEAL, height=2).pack(fill="x")
            inner = tk.Frame(card, bg=SURFACE, padx=20, pady=18)
            inner.pack(fill="both", expand=True)
            inner.grid_columnconfigure(0, weight=1)
            inner.grid_rowconfigure(3, weight=1)

            tag = tk.Label(
                inner,
                text=f"{instrument.short_name}  ·  {instrument.item_count} QUESTIONS",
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

        def arrange_cards(event: tk.Event) -> None:
            try:
                narrow = int(event.width) < 560
            except (TypeError, ValueError):
                return
            for position, card in enumerate(screen_cards):
                try:
                    if not card.winfo_exists():
                        continue
                    if narrow:
                        card.grid_configure(row=position, column=0, padx=0, pady=(0, 10) if position else 0)
                    else:
                        card.grid_configure(row=0, column=position, padx=(0, 8) if position == 0 else (8, 0), pady=0)
                except tk.TclError:
                    pass

        cards.bind("<Configure>", arrange_cards, add="+")
        width = cards.winfo_width()
        if width > 1:
            arrange_cards(SimpleNamespace(width=width))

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

    def _on_escape_key(self, _event: Any = None) -> str:
        """Dismiss transient UI or pause the active screen."""

        if self.closed:
            return ""
        if self.screen == "result" and self._copy_preview_open:
            self.close_copy_preview()
            return "break"
        if self.screen == "question":
            if self.focus_mode:
                self.pause_focus()
            else:
                self.show_home()
            return "break"
        if self.screen in ("stressors", "cultural"):
            self.open_screeners()
            return "break"
        return ""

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

        minutes = instrument.estimated_minutes
        minutes_text = (
            str(int(minutes)) if float(minutes).is_integer() else f"{minutes:g}"
        )
        if instrument.id in ("phq2", "gad2"):
            meta_line = "2 questions  ·  about 1 minute  ·  answers stay in memory only"
            section_line = "Section 1 of 1  ·  2 items  ·  about 1 minute remaining"
        else:
            meta_line = (
                f"{instrument.item_count} questions  ·  about {minutes_text} min  ·  "
                "answers stay in memory only"
            )
            section_line = (
                f"Section 1 of 1  ·  {instrument.item_count} items  ·  "
                f"about {minutes_text} min remaining"
            )
        tk.Label(
            page,
            text=meta_line,
            font=self.fonts["small"],
            fg=MUTED,
            bg=BG,
            anchor="w",
            justify="left",
        ).pack(fill="x")
        tk.Label(
            page,
            text=section_line,
            font=self.fonts["small"],
            fg=MUTED,
            bg=BG,
            anchor="w",
            justify="left",
        ).pack(fill="x", pady=(2, 0))

        answers = self.session.answers
        active = active_question_numbers(instrument, answers)
        answered_count = sum(1 for value in answers.values() if value is not None)
        visible_questions = [
            q for q in instrument.questions if q.number in active
        ]
        progress = tk.Canvas(
            page, height=6, bg=BG, highlightthickness=0, bd=0
        )
        progress.pack(fill="x", pady=(12, 0))
        try:
            progress.create_line(
                3, 3, 600, 3, fill=SAGE, width=4, capstyle="round"
            )
            fraction = (answered_count / max(1, len(visible_questions)))
            if fraction > 0:
                progress.create_line(
                    3, 3, 3 + (597 * fraction), 3, fill=TEAL, width=4, capstyle="round"
                )
        except tk.TclError:
            pass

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

        for index, question in enumerate(
            q for q in instrument.questions if q.number in active
        ):
            current = answers.get(question.number)
            card = tk.Frame(
                page,
                bg=SURFACE,
                highlightthickness=1,
                highlightbackground=BORDER,
                highlightcolor=BORDER,
            )
            card.pack(fill="x", pady=(16 if index == 0 else 12, 0))
            tk.Frame(card, bg=TEAL if current is not None else BORDER, height=2).pack(fill="x")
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
            if question.number in self.prefilled_questions:
                tk.Label(
                    inner,
                    text="Pre-filled from your brief screen. You can change this answer.",
                    font=self.fonts["small_bold"],
                    fg=TEAL_DARK,
                    bg=SAGE_LIGHT,
                    anchor="w",
                    justify="left",
                    padx=8,
                    pady=4,
                ).pack(fill="x", pady=(0, 8))
            if question.hint:
                tk.Label(
                    inner,
                    text=question.hint,
                    font=self.fonts["small"],
                    fg=MUTED,
                    bg=SURFACE,
                    anchor="w",
                    justify="left",
                ).pack(fill="x", pady=(0, 6))

            current = answers.get(question.number)
            var = tk.IntVar(
                master=self.root, value=-1 if current is None else int(current)
            )
            self.question_vars[question.number] = var
            if instrument.id == "des2":
                scale_row = tk.Frame(inner, bg=SURFACE)
                scale_row.pack(fill="x")
                value_text = tk.StringVar(
                    master=self.root,
                    value=f"{0 if current is None else int(current)}% of the time",
                )
                tk.Label(
                    scale_row,
                    textvariable=value_text,
                    font=self.fonts["option_bold"],
                    fg=INK,
                    bg=SURFACE,
                    width=16,
                    anchor="w",
                ).pack(side="right")
                scale = tk.Scale(
                    scale_row,
                    from_=0,
                    to=100,
                    resolution=10,
                    orient="horizontal",
                    variable=var,
                    showvalue=False,
                    takefocus=True,
                    highlightthickness=2,
                    highlightbackground=BORDER,
                    highlightcolor=FOCUS,
                    bg=SURFACE,
                    fg=INK,
                    troughcolor=SAGE,
                    activebackground=TEAL,
                    font=self.fonts["option"],
                    length=420,
                    command=lambda value, num=question.number, textvar=value_text: (
                        textvar.set(f"{int(float(value))}% of the time"),
                        self.select_answer(num, int(float(value))),
                    ),
                )
                scale.pack(side="left", fill="x", expand=True)
                self.option_buttons[question.number] = []
                self.question_focus_widgets[question.number] = scale
                if self.first_question_focus_widget is None:
                    self.first_question_focus_widget = scale
            else:
                options = instrument.question_options(question)
                options_frame = tk.Frame(inner, bg=SURFACE)
                options_frame.pack(fill="x")
                options_frame.grid_columnconfigure(0, weight=1, uniform="option_col")
                options_frame.grid_columnconfigure(1, weight=1, uniform="option_col")

                entries: list[tuple[tk.Radiobutton, Any]] = []
                for option_index, option in enumerate(options):
                    selected = current == option.value
                    radio = tk.Radiobutton(
                        options_frame,
                        text=f"{'●' if selected else '○'}  {option.label}",
                        variable=var,
                        value=option.value,
                        command=lambda number=question.number, value=option.value: (
                            None
                            if getattr(self, "_suppress_option_events", False)
                            else self.select_answer(number, value)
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
                    radio.bind(
                        "<Enter>",
                        lambda _e=None, w=radio: self._set_option_hover_bg(w, True, question.number, option.value),
                    )
                    radio.bind(
                        "<Leave>",
                        lambda _e=None, w=radio: self._set_option_hover_bg(w, False, question.number, option.value),
                    )
                    row, column = divmod(option_index, 2)
                    radio.grid(
                        row=row,
                        column=column,
                        sticky="ew",
                        padx=(0, 5) if column == 0 else (5, 0),
                        pady=(0, 6) if row < len(options) // 2 else 0,
                    )
                    for key, delta in (("<Left>", -1), ("<Up>", -1), ("<Right>", 1), ("<Down>", 1)):
                        def arrow_handler(
                            _event: tk.Event | None = None,
                            num: int = question.number,
                            idx: int = option_index,
                            step: int = delta,
                            widget: tk.Radiobutton = radio,
                        ) -> str:
                            if _event is None:
                                return "break"
                            try:
                                if self.root.focus_get() is not widget:
                                    return "break"
                            except (tk.TclError, KeyError):
                                pass
                            return self._on_option_arrow(num, idx, step)

                        radio.bind(key, arrow_handler)
                    if option_index < 9:
                        def choose_digit(
                            _event: tk.Event,
                            num: int = question.number,
                            choice: int = option.value,
                            widget: tk.Radiobutton = radio,
                        ) -> str:
                            if _event is None:
                                return "break"
                            try:
                                if self.root.focus_get() is not widget:
                                    return "break"
                            except (tk.TclError, KeyError):
                                pass
                            self.select_answer(num, choice)
                            try:
                                widget.focus_set()
                            except tk.TclError:
                                pass
                            return "break"

                        radio.bind(f"<Key-{option_index + 1}>", choose_digit)
                        radio.bind(f"<KP_{option_index + 1}>", choose_digit)
                    entries.append((radio, option))
                self.option_buttons[question.number] = entries
                if entries:
                    self.question_focus_widgets[question.number] = entries[0][0]
                    if self.first_question_focus_widget is None:
                        self.first_question_focus_widget = entries[0][0]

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
        accent = tk.Frame(card, bg=RESULT_ACCENT, height=4)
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
        if result.severity_label:
            tk.Label(
                page,
                text=f"Score range: {result.severity_label}",
                font=self.fonts["small_bold"],
                fg=TEAL_DARK,
                bg=BG,
                anchor="w",
            ).pack(fill="x", pady=(2, 0))
        if result.flags:
            tk.Label(
                page,
                text="  ·  ".join(result.flags),
                font=self.fonts["small"],
                fg=MUTED,
                bg=BG,
                anchor="w",
                justify="left",
                wraplength=560,
            ).pack(fill="x", pady=(2, 0))
        breakdown = tuple(result.subscale_scores) + tuple(result.domain_scores)
        if breakdown:
            breakdown_card = tk.Frame(
                page,
                bg=SURFACE,
                highlightthickness=1,
                highlightbackground=BORDER,
                highlightcolor=BORDER,
                padx=18,
                pady=12,
            )
            breakdown_card.pack(fill="x", pady=(8, 0))
            heading = "Subscales" if result.subscale_scores else "Domain scores"
            tk.Label(
                breakdown_card,
                text=heading,
                font=self.fonts["h3"],
                fg=INK,
                bg=SURFACE,
                anchor="w",
            ).pack(fill="x", pady=(0, 4))
            for item in breakdown:
                row = tk.Frame(breakdown_card, bg=SURFACE)
                row.pack(fill="x", pady=1)
                tk.Label(
                    row,
                    text=item.name,
                    font=self.fonts["body_bold"],
                    fg=INK,
                    bg=SURFACE,
                    anchor="w",
                ).pack(side="left")
                detail = f"{item.score} / {item.max_score}"
                if item.band:
                    detail += f"  ·  {item.band}"
                if item.positive:
                    detail += "  ·  at or above threshold"
                tk.Label(
                    row,
                    text=detail,
                    font=self.fonts["small"],
                    fg=MUTED,
                    bg=SURFACE,
                    anchor="e",
                ).pack(side="right")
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
        below_direction = instrument.scoring.threshold_direction == "below"
        if result.at_or_above_threshold:
            meaning = (
                "Your answers fall at or below the follow-up threshold. "
                "This is a prompt to talk with a qualified healthcare professional."
                if below_direction
                else "Your answers add up to a score at or above the follow-up threshold. "
                "This is a prompt to talk with a qualified healthcare professional."
            )
        else:
            meaning = (
                "Your answers fall above the follow-up threshold. "
                "This result doesn’t rule out a problem. If symptoms persist or worry you, "
                "talk with a qualified healthcare professional."
                if below_direction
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

        if result.escalations:
            escalation_card = tk.Frame(
                page,
                bg=SAGE_LIGHT,
                highlightthickness=1,
                highlightbackground=BORDER,
                highlightcolor=BORDER,
                padx=18,
                pady=12,
            )
            escalation_card.pack(fill="x", pady=(10, 0))
            tk.Label(
                escalation_card,
                text="Continue to a longer screen",
                font=self.fonts["h3"],
                fg=INK,
                bg=SAGE_LIGHT,
                anchor="w",
            ).pack(fill="x")
            tk.Label(
                escalation_card,
                text=(
                    "This brief screen is at or above its follow-up threshold. "
                    "You can continue to a longer screen now. Overlapping answers "
                    "are pre-filled and can be edited."
                ),
                font=self.fonts["small"],
                fg=MUTED,
                bg=SAGE_LIGHT,
                anchor="w",
                justify="left",
                wraplength=540,
            ).pack(fill="x", pady=(2, 8))
            esc_row = tk.Frame(escalation_card, bg=SAGE_LIGHT)
            esc_row.pack(fill="x")
            for link in result.escalations:
                self._make_button(
                    esc_row,
                    link.label,
                    lambda chosen=link, current=result: self.start_escalation(
                        chosen, current
                    ),
                    kind="primary",
                    key=f"escalate_{link.target_id}",
                    padx=14,
                    pady=8,
                ).pack(side="left", padx=(0, 8))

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
            highlightbackground=self.palette.border,
            highlightcolor=self.palette.border,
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

        instrument = self.session.instrument
        explanation_text = (
            CALCULATION_EXPLANATION
            if instrument is None or instrument.id in ("phq2", "gad2")
            else instrument.threshold_explainer
        )
        explanation = tk.Label(
            panel,
            text=explanation_text,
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
    def start_screen(
        self,
        instrument_id: str,
        prefill: Mapping[int, int] | None = None,
    ) -> None:
        if self.closed:
            return
        self.session.start(instrument_id, prefill=prefill or None)
        self.prefilled_questions = set((prefill or {}).keys())
        self.screen = "question"
        self.focus_mode = False
        self.focus_index = 0
        self.safety_flag = False
        self._clear_result_panels()
        self.result_text.set("")
        self._pending_focus = "__first_radio__"
        self.render()

    def start_escalation(self, link: Any, result: Any) -> None:
        """Continue to a recommended full screen, carrying overlapping answers."""

        if self.closed:
            return
        prefill: dict[int, int] = {}
        for source_item, target_item in getattr(link, "prefill", ()):
            index = source_item - 1
            if 0 <= index < len(result.answers):
                value = result.answers[index]
                if value is not None:
                    prefill[int(target_item)] = int(value)
        self.start_screen(link.target_id, prefill=prefill)

    def show_home(self) -> None:
        if self.closed:
            return
        self.session.return_home()
        self.prefilled_questions = set()
        self.screen = "home"
        self.focus_mode = False
        self._clear_result_panels()
        self.result_text.set("")
        self._pending_focus = "start_phq2"
        self.render()

    def reset(self) -> None:
        if self.closed:
            return
        self._state_generation += 1
        self._drain_background_queue()
        self._clear_ai_state()
        self.session.reset()
        self.focus_mode = False
        self.focus_index = 0
        self.safety_flag = False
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
        self.cross_vars.clear()
        self.cross_buttons.clear()
        self.whodas_vars.clear()
        self.whodas_buttons.clear()
        self.stressor_tags = []
        self.stressor_vars.clear()
        self.cultural_responses = {}
        self.cultural_vars.clear()
        self.safety_plan = {}
        self.safety_plan_entries.clear()
        self.session_notes = ""
        self.med_note = ""
        self._sync_screener_var("")
        self.screener_category = "Quick Triage"
        self.prefilled_questions = set()
        self.dsm_work.clear()
        self.dsm_hints.clear()
        self.dsm_hints_applied.clear()
        self.dsm_selected = None
        self.dsm_current_eval = None
        self.dsm_tab = "criteria"
        self.dsm_query = ""
        self.dsm_filter_flags.clear()
        self.dsm_age_filter = None
        self.dsm_age_text = ""
        if self.store.mode == "ephemeral":
            self.store.clear()
            self.dsm_entries_cache = []
        self.last_results.clear()
        if getattr(self, "report_data", None) is not None:
            self.report_data = None
        for name in ("vault_passphrase_var", "pdf_path_var", "session_notes_var", "med_note_var"):
            variable = getattr(self, name, None)
            if variable is not None:
                try:
                    variable.set("")
                except tk.TclError:
                    pass
        # Crisis reasons stay active so Reset cannot bypass the safety banner.
        self.screen = "home"
        self._clear_result_panels()
        self.result_text.set("")
        self.cc_hint_text.set("")
        self.whodas_hint_text.set("")
        self.context_status_text.set("")
        self._pending_focus = "start_phq2"
        self.render()

    def retake(self) -> None:
        if self.closed:
            return
        if self.session.current_instrument_id is None:
            self.show_home()
            return
        self.session.retake()
        self.prefilled_questions = set()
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
        self.result_text.set("")
        instrument = self.session.instrument
        if instrument is not None and instrument.scoring.branch is not None:
            active = set(active_question_numbers(instrument, self.session.answers))
            for question in instrument.questions:
                if question.number not in active and self.session.answers.get(question.number) is not None:
                    self.session.answer(question.number, None)
            if not self.focus_mode:
                self._pending_focus = f"radio_{question_number}"
                self.render()
                return
        var = self.question_vars.get(question_number)
        if var is not None:
            var.set(-1 if value is None else int(value))
        if self.focus_mode:
            self._refresh_focus_visuals()
        else:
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
        self.dsm_hints.clear()
        self.dsm_hints_applied.clear()
        self._record_screening_result(result)
        if self.safety_flag:
            self.trigger_crisis("An acute safety item was endorsed on the screening screen.")
        if getattr(result, "crisis_triggers", ()):
            item_list = ", ".join(f"item {number}" for number in result.crisis_triggers)
            self.trigger_crisis(
                f"A safety answer was endorsed ({item_list}) on {result.instrument.short_name}. "
                "Use the crisis banner and safety plan now. Do not wait for a score."
            )
        self.focus_mode = False
        self.screen = "result"
        self._clear_result_panels()
        self._pending_focus = "home"
        self.render()

    def _set_option_hover_bg(
        self, radio: tk.Radiobutton, hovering: bool, number: int, value: int
    ) -> None:
        try:
            if hovering:
                if str(radio.cget("state")) != "disabled":
                    radio.configure(bg=SAGE_LIGHT)
                return
            selected = self.session.answers.get(number) == value
            radio.configure(bg=SAGE_SELECTED if selected else SURFACE)
        except tk.TclError:
            pass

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
                        bg=SAGE_SELECTED if selected else SURFACE,
                        activebackground=SAGE_SELECTED,
                        selectcolor=SAGE_SELECTED,
                    )
                except tk.TclError:
                    pass

    def _update_submit_state(self) -> None:
        if self.screen != "question":
            return
        instrument = self.session.instrument
        if instrument is None:
            return
        answers = self.session.answers
        active = active_question_numbers(instrument, answers)
        complete = all(
            answers.get(question.number) is not None
            for question in instrument.questions
            if question.number in active and question.required
        )
        if self.submit_button is not None:
            try:
                if self.submit_button.winfo_exists():
                    self._set_button_enabled(self.submit_button, complete)
            except tk.TclError:
                pass
        if instrument.id in ("phq2", "gad2"):
            self.question_hint_text.set(
                QUESTION_HINT_COMPLETE if complete else QUESTION_HINT_INCOMPLETE
            )
        elif complete:
            self.question_hint_text.set(
                "All required questions answered. Select Show result to see your score."
            )
        else:
            self.question_hint_text.set(
                "Answer every required question to see your result. "
                "A skipped answer is not counted as zero."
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
    def _close_palette_window(self) -> None:
        window = getattr(self, "palette_window", None)
        previous_focus = getattr(self, "_palette_prev_focus", None)
        self.palette_window = None
        self.palette_entry = None
        self.palette_listbox = None
        self.palette_query_var = None
        self.palette_visible_items = []
        self._palette_prev_focus = None
        if window is not None:
            try:
                if window.winfo_exists():
                    window.destroy()
            except tk.TclError:
                pass
        if not self.closed and not getattr(self, "_closing_guard", False):
            try:
                if previous_focus is not None and previous_focus.winfo_exists():
                    previous_focus.focus_set()
            except (tk.TclError, AttributeError):
                pass

    def close(self) -> None:
        if self.closed:
            return
        self._closing_guard = True
        self._copy_preview_open = False
        self._show_calculation = False
        self._show_source = False
        self._state_generation += 1
        self._clear_ai_state()
        self.clear_toasts()
        self._cancel_scheduled_ui()
        trace_id = getattr(self, "_screener_trace_id", None)
        if trace_id and getattr(self, "screener_search_var", None) is not None:
            try:
                self.screener_search_var.trace_remove("write", trace_id)
            except (tk.TclError, ValueError):
                pass
            self._screener_trace_id = None
        for attr, variable_name in (
            ("_ai_base_url_trace_id", "ai_base_url_var"),
            ("_ai_model_trace_id", "ai_model_var"),
        ):
            trace_id = getattr(self, attr, None)
            variable = getattr(self, variable_name, None)
            if trace_id and variable is not None:
                try:
                    variable.trace_remove("write", trace_id)
                except (tk.TclError, ValueError):
                    pass
                setattr(self, attr, None)
        self._close_palette_window()
        if self._bg_after_id is not None:
            try:
                self.root.after_cancel(self._bg_after_id)
            except tk.TclError:
                pass
            self._bg_after_id = None
        self._bg_polling = False
        self._bg_active = 0
        try:
            self._unbind_mousewheel()
        except tk.TclError:
            pass
        try:
            if self.safety_var is not None:
                self.safety_var.set(False)
        except tk.TclError:
            pass
        try:
            self.copy_preview_text.set("")
            self.copy_status_text.set("")
            self.question_hint_text.set("")
            self.session.reset()
            self.result_text.set("")
            # Drop every UI object that can still hold an answer or breakdown.
            self.question_vars.clear()
            self.option_buttons.clear()
            self.question_focus_widgets.clear()
            self.first_question_focus_widget = None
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
            self.dsm_hints_applied.clear()
            self.dsm_filter_vars.clear()
            self.dsm_selected = None
            self.dsm_current_eval = None
            self.dsm_query = ""
            self.dsm_filter_flags.clear()
            self.dsm_age_filter = None
            self.dsm_age_text = ""
            self.dsm_entries_cache.clear()
            self.cc_result = None
            self.whodas_result = None
            self.cc_show_result = False
            self.whodas_show_result = False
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
            self.crisis_acknowledged = False
            self.safety_flag = False
            self.focus_mode = False
            self.focus_index = 0
            self.prefilled_questions = set()
            self.screener_query = ""
            self.screener_category = "Quick Triage"
            self.crisis_banner_frame = None
            if self.store.mode == "ephemeral":
                self.store.clear()
            elif hasattr(self.store, "lock"):
                self.store.lock()
            self.safety_plan = {}
            for name in ("vault_passphrase_var", "pdf_path_var", "session_notes_var", "med_note_var"):
                variable = getattr(self, name, None)
                if variable is not None:
                    try:
                        variable.set("")
                    except tk.TclError:
                        pass
            if getattr(self, "report_data", None) is not None:
                self.report_data = None
            self._drain_background_queue()
            for variable in (
                self.cc_hint_text,
                self.whodas_hint_text,
                self.context_status_text,
                self.export_status_text,
                self.vault_status_text,
                self.pdf_status_text,
                self.safety_status_text,
                self.overview_summary_text,
                self.privacy_badge_text,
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
        refresh = getattr(layout, "refresh_sidebar", None)
        if callable(refresh):
            refresh(self)
            return
        screen_to_nav = {
            "home": "overview", "question": "screeners", "result": "screeners",
            "screeners": "screeners", "workbench": "workbench", "trends": "trends",
            "export": "export", "safety": "safety", "settings": "settings",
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
            text = "Ephemeral • Zero Disk"
        elif self.store.unlocked:
            text = "Encrypted Vault • Unlocked"
        else:
            text = "Encrypted Vault • Locked"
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
        try:
            reset = self.buttons.get("reset")
            if reset is not None and reset.winfo_exists():
                def focus_reset() -> None:
                    if self.closed:
                        return
                    try:
                        if reset.winfo_exists():
                            reset.focus_set()
                    except tk.TclError:
                        pass

                self.root.after_idle(focus_reset)
        except (tk.TclError, AttributeError):
            pass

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
        if flag:
            self.trigger_crisis(reason)
            return
        reasons = tuple(item for item in self.crisis_reasons if item != reason)
        self.crisis_reasons = reasons
        if not reasons:
            self.crisis_acknowledged = False
        self._update_crisis_banner()

    def panic_wipe(self) -> None:
        """Clear in-memory session state, lock the vault and return home."""

        if self.closed:
            return
        self._state_generation += 1
        self.clear_toasts()
        self._close_palette_window()
        self._clear_ai_state()
        try:
            self._unbind_mousewheel()
        except tk.TclError:
            pass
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
        self.cross_vars.clear()
        self.cross_buttons.clear()
        self.whodas_vars.clear()
        self.whodas_buttons.clear()
        self.dsm_work.clear()
        self.dsm_hints.clear()
        self.dsm_filter_vars.clear()
        self.dsm_selected = None
        self.dsm_current_eval = None
        self.dsm_query = ""
        self.dsm_filter_flags.clear()
        self.dsm_age_filter = None
        self.dsm_age_text = ""
        self.dsm_tab = "criteria"
        self.dsm_entries_cache.clear()
        self.dsm_hints_applied.clear()
        self.pdf_index = {"pdf_path": "", "pages": {}}
        self.stressor_tags = []
        self.stressor_vars.clear()
        self.cultural_vars.clear()
        self.session_notes = ""
        self.med_note = ""
        if hasattr(self, "session_notes_var"):
            try:
                self.session_notes_var.set("")
            except tk.TclError:
                pass
        if hasattr(self, "med_note_var"):
            try:
                self.med_note_var.set("")
            except tk.TclError:
                pass
        self.cultural_responses = {}
        self.safety_plan = {}
        self.safety_plan_entries.clear()
        for name in ("vault_passphrase_var", "pdf_path_var", "session_notes_var", "med_note_var"):
            variable = getattr(self, name, None)
            if variable is not None:
                try:
                    variable.set("")
                except tk.TclError:
                    pass
        self._drain_background_queue()
        if self.safety_var is not None:
            try:
                self.safety_var.set(False)
            except tk.TclError:
                pass
        self.safety_flag = False
        self.crisis_reasons = ()
        self.crisis_acknowledged = False
        self.focus_mode = False
        self.focus_index = 0
        if getattr(self, "report_data", None) is not None:
            self.report_data = None
        if self.store.mode == "ephemeral":
            self.store.clear()
        elif hasattr(self, "lock"):
            self.store.lock()
        self._sync_screener_var("")
        self.screener_category = "Quick Triage"
        self.prefilled_questions = set()
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append("")
        except tk.TclError:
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
            self.pdf_status_text.set("")
            self.safety_status_text.set("")
            self.vault_status_text.set("")
        except tk.TclError:
            pass
        self.screen = "home"
        self._clear_result_panels()
        self._pending_focus = "start_phq2"
        self._refresh_nav_highlight()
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
        def _subscale_dict(item: Any) -> dict[str, Any]:
            return {
                "id": item.id,
                "name": item.name,
                "raw_score": item.raw_score,
                "score": item.score,
                "max_score": item.max_score,
                "band": item.band,
                "positive": item.positive,
            }

        record = storage.make_record(
            kind="screener",
            instrument_id=result.instrument.id,
            screen_name=result.instrument.screen_name,
            score=result.score,
            max_score=result.instrument.max_score,
            threshold=result.instrument.threshold,
            at_or_above_threshold=result.at_or_above_threshold,
            answers=result.answers,
            item_endorsements=result.calculation_lines,
            calculation_lines=result.calculation_lines,
            severity_label=result.severity_label,
            subscales=[_subscale_dict(item) for item in result.subscale_scores],
            domains=[_subscale_dict(item) for item in result.domain_scores],
            flags=result.flags,
            crisis_triggers=result.crisis_triggers,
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
        self.focus_index = 0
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
            return [
                int(value) if value is not None else None
                for value in rows[-1]["answers"]
            ]
        return None

    # --------------------------------------------------- Stage 1 / functioning
    def set_cross_answer(self, item_id: str, value: int) -> None:
        if self.closed:
            return
        if item_id not in self.cc_state:
            raise KeyError(item_id)
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 4:
            raise ValueError("Answer must be from 0 to 4.")
        changed = self.cc_state.get(item_id) != value
        self.cc_state[item_id] = value
        var = self.cross_vars.get(item_id)
        if var is not None:
            try:
                var.set(value)
            except tk.TclError:
                pass
        if changed and self.cc_result is not None:
            self.cc_result = None
            self.cc_show_result = False
            if self.screen == "cross_cutting_result":
                self.screen = "cross_cutting"
                self.update_cc_submit_state()
                self.render()
                return
        self.update_cc_submit_state()
        self._check_cross_cutting_risk(item_id, value)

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

    def _check_cross_cutting_risk(self, item_id: str, value: int) -> None:
        if value <= 0:
            return
        for domain in adaptive.cross_cutting_domains():
            domain_risk = bool(domain.get("risk", False))
            for item in domain.get("items", []) or []:
                if str(item.get("id")) != item_id:
                    continue
                if domain_risk or bool(item.get("risk")):
                    self.trigger_crisis(
                        "Suicidal ideation or an acute safety item was endorsed on Stage 1."
                    )
                return

    def set_whodas_answer(self, item_id: str, value: int) -> None:
        if self.closed:
            return
        if item_id not in self.whodas_state:
            raise KeyError(item_id)
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 4:
            raise ValueError("Answer must be from 0 to 4.")
        changed = self.whodas_state.get(item_id) != value
        self.whodas_state[item_id] = value
        var = self.whodas_vars.get(item_id)
        if var is not None:
            try:
                var.set(value)
            except tk.TclError:
                pass
        if changed and self.whodas_result is not None:
            self.whodas_result = None
            self.whodas_show_result = False
            if self.screen == "whodas_result":
                self.screen = "whodas"
                self.update_whodas_submit_state()
                self.render()
                return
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
    def _focus_questions(self) -> list[Any]:
        """Return only the currently answerable questions for focus mode."""

        instrument = self.session.instrument
        if instrument is None:
            return []
        active = set(active_question_numbers(instrument, self.session.answers))
        return [question for question in instrument.questions if question.number in active]

    def _first_unanswered_focus_index(self) -> int:
        questions = self._focus_questions()
        for index, question in enumerate(questions):
            if self.session.answers.get(question.number) is None:
                return index
        return 0

    def toggle_focus_mode(self) -> None:
        if self.closed or self.screen != "question":
            return
        self.focus_mode = not self.focus_mode
        self.focus_index = self._first_unanswered_focus_index() if self.focus_mode else 0
        self._pending_focus = "__first_radio__"
        self.render()

    def set_focus_mode(self, enabled: bool) -> None:
        if self.closed or self.screen != "question":
            return
        self.focus_mode = bool(enabled)
        self.focus_index = self._first_unanswered_focus_index() if self.focus_mode else 0
        self._pending_focus = "__first_radio__"
        self.render()

    def focus_select(self, value: int) -> None:
        if self.closed or self.screen != "question" or not self.focus_mode:
            return
        questions = self._focus_questions()
        if not questions:
            return
        index = max(0, min(self.focus_index, len(questions) - 1))
        self.focus_index = index
        question = questions[index]
        self.select_answer(question.number, value)
        self._refresh_focus_visuals()

    def focus_select_index(self, option_index: int) -> bool:
        """Select an option by its displayed position (0-based)."""

        questions = self._focus_questions()
        if not questions:
            return False
        index = max(0, min(self.focus_index, len(questions) - 1))
        number = questions[index].number
        entries = self.option_buttons.get(number, [])
        if not 0 <= option_index < len(entries):
            return False
        self.focus_select(entries[option_index][1].value)
        return True

    def focus_cycle_option(self, delta: int) -> bool:
        """Move selection within the current focus-mode question's options."""

        questions = self._focus_questions()
        if not questions:
            return False
        index = max(0, min(self.focus_index, len(questions) - 1))
        number = questions[index].number
        entries = self.option_buttons.get(number, [])
        if not entries:
            return False
        current = self.session.answers.get(number)
        current_index = next(
            (i for i, (_radio, option) in enumerate(entries) if option.value == current),
            0,
        )
        target_index = (current_index + delta) % len(entries)
        self.focus_select(entries[target_index][1].value)
        return True

    def focus_next(self) -> None:
        if self.closed or self.screen != "question" or not self.focus_mode:
            return
        questions = self._focus_questions()
        if not questions:
            return
        index = max(0, min(self.focus_index, len(questions) - 1))
        self.focus_index = index
        if index >= len(questions) - 1:
            self.show_result()
            return
        current = questions[index].number
        if self.session.answers.get(current) is None:
            return
        self.focus_index += 1
        self._pending_focus = "__first_radio__"
        self.render()

    def focus_prev(self) -> None:
        if self.closed or self.screen != "question" or not self.focus_mode:
            return
        if self.focus_index <= 0:
            # Pause to Screeners so a partly answered screen can be resumed.
            self.pause_focus()
            return
        questions = self._focus_questions()
        self.focus_index = min(self.focus_index - 1, max(0, len(questions) - 1))
        self._pending_focus = "__first_radio__"
        self.render()

    def pause_focus(self) -> None:
        if self.closed or self.screen != "question":
            return
        self.focus_mode = False
        self.screen = "screeners"
        self._pending_focus = "resume_screen" if self.has_partial_session() else None
        self.render()

    def _on_focus_key(self, event: Any) -> str:
        if self.screen != "question" or not self.focus_mode:
            return ""
        char = str(getattr(event, "char", "") or "")
        key = str(getattr(event, "keysym", "") or "")
        if char and char in "0123456789":
            option_index = 9 if char == "0" else int(char) - 1
            if self.focus_select_index(option_index):
                return "break"
            return ""
        if key in ("Up", "Down"):
            if self.focus_cycle_option(-1 if key == "Up" else 1):
                return "break"
            return ""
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
        questions = self._focus_questions()
        if not questions:
            self.show_result()
            return
        palette = self.palette
        page = self._make_page()
        index = max(0, min(self.focus_index, len(questions) - 1))
        self.focus_index = index
        question = questions[index]
        remaining = len(questions) - index
        estimated = max(1, round(instrument.estimated_minutes * remaining / len(questions)))
        tk.Label(page, text=f"{instrument.screen_name.upper()}  ·  FOCUS MODE", font=self.fonts["overline"], fg=TEAL, bg=BG, anchor="w").pack(fill="x")
        title = tk.Label(page, text=instrument.title, font=self.fonts["page_title"], fg=INK, bg=BG, anchor="w", justify="left")
        title.pack(fill="x", pady=(6, 2))
        self._responsive_wrap(title, page, margin=66)
        tk.Label(
            page,
            text=f"Question {index + 1} of {len(questions)}  ·  about {estimated} min remaining  ·  1-9 or Up/Down to select, Enter for next, Backspace for previous, Esc to pause",
            font=self.fonts["small"],
            fg=MUTED,
            bg=BG,
            anchor="w",
            justify="left",
            wraplength=620,
        ).pack(fill="x")
        progress = tk.Canvas(page, height=8, bg=BG, highlightthickness=0, bd=0)
        progress.pack(fill="x", pady=(8, 12))
        try:
            progress.create_line(3, 4, 600, 4, fill=SAGE, width=4, capstyle="round")
            progress.create_line(
                3, 4, 3 + (597 * (index + 1) / max(1, len(questions))), 4,
                fill=TEAL, width=4, capstyle="round",
            )
        except tk.TclError:
            pass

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
        if question.number in self.prefilled_questions:
            tk.Label(
                inner,
                text="Pre-filled from your brief screen. You can change this answer.",
                font=self.fonts["small_bold"],
                fg=TEAL_DARK,
                bg=SAGE_LIGHT,
                anchor="w",
                justify="left",
                padx=8,
                pady=4,
            ).pack(fill="x", pady=(0, 8))

        current = self.session.answers.get(question.number)
        var = tk.IntVar(master=self.root, value=-1 if current is None else int(current))
        self.question_vars[question.number] = var
        options_frame = tk.Frame(inner, bg=SURFACE)
        options_frame.pack(fill="x")
        options_frame.grid_columnconfigure(0, weight=1, uniform="option_col")
        entries: list[tuple[tk.Radiobutton, Any]] = []
        for option_index, option in enumerate(instrument.question_options(question)):
            selected = current == option.value
            option_key = "0" if option_index == 9 else str(option_index + 1)
            radio = tk.Radiobutton(
                options_frame,
                text=f"{'●' if selected else '○'}  {option_key}. {option.label}",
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
            for key in (
                "0", "1", "2", "3", "4", "5", "6", "7", "8", "9",
                "Up", "Down", "Return", "KP_Enter", "Right", "BackSpace", "Left", "Escape",
            ):
                radio.bind(f"<Key-{key}>", self._on_focus_key)
            entries.append((radio, option))
        self.option_buttons[question.number] = entries
        if entries:
            self.question_focus_widgets[question.number] = entries[0][0]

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
        if index < len(questions) - 1:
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
        questions = self._focus_questions()
        if not questions:
            return
        index = max(0, min(self.focus_index, len(questions) - 1))
        self.focus_index = index
        number = questions[index].number
        entries = self.option_buttons.get(number, [])
        var = self.question_vars.get(number)
        if var is None:
            return
        selected_value = var.get()
        for option_index, (radio, option) in enumerate(entries):
            selected = selected_value == option.value
            option_key = "0" if option_index == 9 else str(option_index + 1)
            try:
                radio.configure(
                    text=f"{'●' if selected else '○'}  {option_key}. {option.label}",
                    font=self.fonts["option_bold" if selected else "option"],
                    bg=SAGE_SELECTED if selected else SURFACE,
                    activebackground=SAGE_SELECTED,
                    selectcolor=SAGE_SELECTED,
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
        self._pending_focus = f"dsm_row_{disorder_id}"
        work = self._dsm_work(disorder_id)
        disorder = bundle.disorder(disorder_id)
        if disorder_id not in self.dsm_hints_applied:
            hints: dict[str, Any] = {}
            for screener_id in dsm.screeners_for_disorder(disorder):
                answers = self.latest_screener_answers(screener_id)
                if answers:
                    found = dsm.screener_hints(disorder, screener_id, answers)
                    if found:
                        hints.update(found)
            self.dsm_hints[disorder_id] = hints
        self.screen = "workbench"
        self.focus_mode = False
        self._pending_focus = None
        self._check_dsm_risk(disorder, work.get("answers", {}))
        self.render()

    def set_dsm_query(self, text: str) -> None:
        self.dsm_query = str(text or "").strip()
        if self.screen == "workbench":
            self._pending_focus = "dsm_search"
            self.render()

    def capture_dsm_query(self) -> None:
        if getattr(self, "dsm_query_var", None) is None:
            return
        try:
            self.dsm_query = str(self.dsm_query_var.get() or "").strip()
        except tk.TclError:
            pass

    def toggle_dsm_filter(self, name: str, enabled: bool) -> None:
        if name not in {chip for chip, _label in dsm_workbench.FLAG_CHIPS}:
            return
        self.capture_dsm_query()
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
        self.capture_dsm_query()
        if self.screen == "workbench":
            self.render()

    def set_dsm_tab(self, name: str) -> None:
        if name not in {tab for tab, _label in dsm_workbench.TABS}:
            return
        self.capture_dsm_query()
        self.dsm_tab = name
        if self.screen == "workbench":
            self._pending_focus = f"dsm_tab_{name}"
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
        if getattr(self, "dsm_age_var", None) is not None:
            try:
                self.dsm_age_var.set(self.dsm_age_text)
            except tk.TclError:
                pass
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
            error_label = getattr(self, "dsm_error_label", None)
            if error_label is not None and error_label.winfo_exists():
                error_label.configure(text=evaluation.code_error or "")
            spec_code = getattr(self, "dsm_spec_code_label", None)
            if spec_code is not None and spec_code.winfo_exists():
                spec_code.configure(
                    text=(
                        f"Current ICD-10-CM code: {evaluation.icd10_code or 'none'} · "
                        f"{evaluation.icd10_notes}"
                    )
                )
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
        var = self.dsm_item_vars.get((criterion_id, str(item_id)))
        if var is not None:
            try:
                var.set(bool(selected))
            except tk.TclError:
                pass
        self._refresh_dsm_live()
        self._check_dsm_risk()

    def set_dsm_value(self, criterion_id: str, value: bool) -> None:
        if not self.dsm_selected:
            return
        self._dsm_work(self.dsm_selected)["answers"][criterion_id] = bool(value)
        var = self.dsm_value_vars.get(criterion_id)
        if var is not None:
            try:
                var.set(bool(value))
            except tk.TclError:
                pass
        self._refresh_dsm_live()
        self._check_dsm_risk()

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
        var = self.dsm_gate_vars.get((criterion_id, gate))
        if var is not None:
            try:
                var.set(bool(value))
            except tk.TclError:
                pass
        self._refresh_dsm_live()
        self._check_dsm_risk()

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
        if getattr(self, "dsm_subtype_var", None) is not None:
            try:
                self.dsm_subtype_var.set(work["subtype"] or "")
            except tk.TclError:
                pass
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
        if group.get("multiple", True):
            var = self.dsm_specifier_vars.get((group_id, option_id))
            if var is not None:
                try:
                    var.set(bool(selected))
                except tk.TclError:
                    pass
        else:
            var = self.dsm_specifier_vars.get(group_id)
            if var is not None:
                try:
                    var.set(option_id if selected else "")
                except tk.TclError:
                    pass
        self._refresh_dsm_live()

    def clear_dsm_specifier_group(self, group_id: str) -> None:
        if not self.dsm_selected:
            return
        self._dsm_work(self.dsm_selected).setdefault("specifiers", {}).pop(group_id, None)
        for key, var in list(self.dsm_specifier_vars.items()):
            try:
                if isinstance(key, tuple) and key[0] == group_id:
                    var.set(False)
                elif key == group_id:
                    var.set("")
            except tk.TclError:
                pass
        self._refresh_dsm_live()

    def set_dsm_modifier(self, modifier: str) -> None:
        if not self.dsm_selected or modifier not in dsm.VALID_MODIFIERS:
            return
        self._dsm_work(self.dsm_selected)["modifier"] = modifier
        if self.dsm_modifier_var is not None:
            try:
                self.dsm_modifier_var.set(modifier)
            except tk.TclError:
                pass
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
        self.dsm_hints_applied.add(self.dsm_selected)
        self._check_dsm_risk()
        if self.screen == "workbench":
            self.render()

    @staticmethod
    def _answer_has_endorsement(value: Any) -> bool:
        if isinstance(value, bool):
            return value
        if isinstance(value, Mapping):
            return any(App._answer_has_endorsement(item) for item in value.values())
        if isinstance(value, (list, tuple, set)):
            return len(value) > 0
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return value > 0
        return bool(value)

    def _endorsed_risk_reasons(self, disorder: dict[str, Any], answers: dict[str, Any]) -> list[str]:
        reasons: list[str] = []
        if disorder.get("id") in ("t_self_harm", "r_suicidal_ideation"):
            first = next(iter(disorder.get("criteria", [])), None)
            if first and self._answer_has_endorsement(answers.get(str(first.get("id")))):
                reasons.append(f"A self-harm or suicide-related entry was endorsed: {disorder['name']}.")
        tokens = (
            "suicid", "self-harm", "self harm", "harming myself", "harm myself",
            "thoughts of death", "ending my life", "kill myself", "better off dead",
            "not want to be alive", "wish i were dead",
        )
        for criterion in disorder.get("criteria", []) or []:
            kind = criterion.get("kind")
            cid = str(criterion.get("id"))
            if kind == "symptom_count":
                checked = set(answers.get(cid) or [])
                for item in criterion.get("items", []) or []:
                    text = str(item.get("text") or "").lower()
                    if str(item.get("id")) in checked and any(token in text for token in tokens):
                        reasons.append(f"A self-harm or acute safety item was endorsed in {disorder['name']}.")
                        break
            elif kind in ("required", "gate", "exclusion") and isinstance(answers.get(cid), Mapping):
                gate_map = answers.get(cid)
                if isinstance(gate_map, Mapping) and any(
                    self._answer_has_endorsement(item) for item in gate_map.values()
                ):
                    if "suicid" in str(criterion.get("label") or "").lower() or "self-harm" in str(criterion.get("label") or "").lower():
                        reasons.append(f"A self-harm or acute safety gate was endorsed in {disorder['name']}.")
            elif kind == "required" and not reasons and self._answer_has_endorsement(answers.get(cid)):
                if disorder.get("risk_signal") or any(token in str(criterion.get("text") or "").lower() for token in tokens):
                    reasons.append(f"An acute safety entry was marked in {disorder['name']}.")
        if disorder.get("risk_signal") and not reasons:
            if any(self._answer_has_endorsement(value) for value in answers.values()):
                reasons.append(f"An acute safety entry was marked in {disorder['name']}.")
        return reasons

    def _check_dsm_risk(self, disorder: dict[str, Any] | None = None, answers: Any = None) -> None:
        if self.closed or not self.dsm_selected:
            return
        if disorder is None or answers is None:
            try:
                disorder = dsm.load_schema_bundle().disorder(self.dsm_selected)
            except (dsm.SchemaError, KeyError):
                return
            answers = self._dsm_work(self.dsm_selected).get("answers", {})
        for reason in self._endorsed_risk_reasons(disorder, answers or {}):
            self.trigger_crisis(reason)

    def copy_dsm_icd_code(self) -> str:
        """Copy the active disorder's ICD-10-CM code and confirm with a toast."""
        evaluation = self.evaluate_current_dsm()
        code = str(getattr(evaluation, "icd10_code", "") or "") if evaluation is not None else ""
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(code)
        except tk.TclError:
            pass
        self.show_toast(f"Copied ICD-10-CM code {code}".strip() if code else "No ICD-10-CM code available")
        return code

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
        return Path(raw) if raw else None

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

    # ------------------------------------------------- local AI summary
    def _sync_ai_vars_from_settings(self) -> None:
        settings = ai_summary.normalize_settings(self.ai_settings)
        self.ai_settings = settings
        self._syncing_ai_vars = True
        try:
            for name, value in (
                ("ai_enabled_var", bool(settings["enabled"])),
                ("ai_allow_lan_var", bool(settings["allow_private_lan"])),
                ("ai_include_trends_var", bool(settings["include_trends"])),
                ("ai_base_url_var", str(settings["base_url"])),
                ("ai_model_var", str(settings["model"])),
                ("ai_temperature_var", str(settings["temperature"])),
                ("ai_timeout_var", str(settings["timeout"])),
            ):
                variable = getattr(self, name, None)
                if variable is not None:
                    try:
                        variable.set(value)
                    except tk.TclError:
                        pass
        finally:
            self._syncing_ai_vars = False
        self._update_ai_endpoint_status()

    def _on_ai_var_changed(self, *_args: Any) -> None:
        if getattr(self, "_syncing_ai_vars", False) or getattr(self, "closed", False):
            return
        try:
            self._read_ai_settings_from_vars()
        except Exception:  # noqa: BLE001 - keep live validation non-blocking
            pass

    def _read_ai_settings_from_vars(self) -> dict[str, Any]:
        def get(name: str, fallback: Any) -> Any:
            variable = getattr(self, name, None)
            if variable is None:
                return fallback
            try:
                return variable.get()
            except tk.TclError:
                return fallback

        raw = dict(self.ai_settings)
        raw.update(
            {
                "enabled": bool(get("ai_enabled_var", raw.get("enabled", False))),
                "base_url": get("ai_base_url_var", raw.get("base_url", "")),
                "allow_private_lan": bool(get("ai_allow_lan_var", raw.get("allow_private_lan", False))),
                "include_trends": bool(get("ai_include_trends_var", raw.get("include_trends", False))),
                "model": get("ai_model_var", raw.get("model", "")),
                "temperature": get("ai_temperature_var", raw.get("temperature", 0.1)),
                "timeout": get("ai_timeout_var", raw.get("timeout", 60)),
            }
        )
        self.ai_settings = ai_summary.normalize_settings(raw)
        self._update_ai_endpoint_status()
        return dict(self.ai_settings)

    def _update_ai_endpoint_status(self) -> None:
        variable = getattr(self, "ai_endpoint_status_text", None)
        if variable is None:
            return
        try:
            if not self.ai_settings.get("enabled"):
                variable.set("LOCAL AI OFF \u2014 no network connection will be made.")
                return
            ok, message = ai_summary.endpoint_indicator(
                str(self.ai_settings.get("base_url") or ""),
                allow_private_lan=bool(self.ai_settings.get("allow_private_lan", False)),
                resolve_hostname=False,
            )
            variable.set(("ALLOWED: " if ok else "BLOCKED: ") + message)
        except tk.TclError:
            pass

    def on_ai_base_url_changed(self, *_args: Any) -> None:
        self._read_ai_settings_from_vars()

    def set_ai_base_url(self, value: str) -> None:
        if self.closed:
            return
        try:
            self.ai_base_url_var.set(str(value or ""))
        except tk.TclError:
            return
        self.on_ai_base_url_changed()

    def set_ai_enabled(self, value: bool) -> None:
        if self.closed:
            return
        enabled = bool(value)
        self._read_ai_settings_from_vars()
        self.ai_settings["enabled"] = enabled
        try:
            self.ai_enabled_var.set(enabled)
        except tk.TclError:
            pass
        if not enabled:
            self._clear_ai_state()
            self.ai_status_text.set("Local AI is off. The deterministic summary remains the default.")
        self._update_ai_endpoint_status()
        self._save_session_preferences()
        self._sync_ai_vars_from_settings()
        self.render()

    def set_ai_allow_private_lan(self, value: bool) -> None:
        if self.closed:
            return
        self._read_ai_settings_from_vars()
        self.ai_settings["allow_private_lan"] = bool(value)
        self.ai_allow_lan_var.set(bool(value))
        self._update_ai_endpoint_status()
        self._save_session_preferences()
        self._sync_ai_vars_from_settings()
        if self.screen == "settings":
            self.render()

    def set_ai_backend(self, backend: str) -> None:
        if self.closed:
            return
        if backend not in ai_summary.BACKENDS:
            return
        self._read_ai_settings_from_vars()
        self.ai_settings["backend"] = backend
        self.ai_settings["base_url"] = ai_summary.DEFAULT_BASE_URLS[backend]
        self.ai_settings["models"] = []
        self.ai_settings["model"] = ""
        self._update_ai_endpoint_status()
        self._save_session_preferences()
        self._sync_ai_vars_from_settings()
        if self.screen == "settings":
            self.render()

    def set_ai_temperature(self, value: Any) -> None:
        if self.closed:
            return
        self._read_ai_settings_from_vars()
        try:
            temperature = float(value)
        except (TypeError, ValueError):
            return
        if not any(abs(temperature - option) < 1e-6 for option in ai_summary.TEMPERATURES):
            return
        self.ai_settings["temperature"] = temperature
        self._sync_ai_vars_from_settings()
        self._save_session_preferences()
        if self.screen == "settings":
            self.render()

    def set_ai_timeout(self, value: Any) -> None:
        if self.closed:
            return
        self._read_ai_settings_from_vars()
        try:
            timeout = int(value)
        except (TypeError, ValueError):
            timeout = 60
        self.ai_settings["timeout"] = min(ai_summary.MAX_TIMEOUT, max(ai_summary.MIN_TIMEOUT, timeout))
        self._sync_ai_vars_from_settings()
        self._save_session_preferences()

    def set_ai_model(self, model: str) -> None:
        if self.closed:
            return
        self._read_ai_settings_from_vars()
        self.ai_settings["model"] = str(model or "").strip()
        self._save_session_preferences()
        self._sync_ai_vars_from_settings()

    def set_ai_include_trends(self, value: bool) -> None:
        if self.closed:
            return
        self._read_ai_settings_from_vars()
        self.ai_settings["include_trends"] = bool(value)
        self.ai_include_trends_var.set(bool(value))
        self._save_session_preferences()

    def detect_ai_models_click(self) -> None:
        if self.closed:
            return
        settings = self._read_ai_settings_from_vars()
        if not settings.get("enabled"):
            self.ai_connection_status_text.set("Enable Local AI first. No network request was made.")
            return
        ok, message = ai_summary.endpoint_indicator(
            str(settings.get("base_url") or ""),
            allow_private_lan=bool(settings.get("allow_private_lan", False)),
        )
        if not ok:
            self.ai_connection_status_text.set(message)
            return
        busy = self.buttons.get("ai_detect_models")
        self.ai_connection_status_text.set("Looking for local models...")

        def work() -> list[str]:
            return ai_summary.detect_models(settings)

        def done(models: list[str]) -> None:
            self.ai_settings["models"] = list(models)
            if models and not self.ai_settings.get("model"):
                self.ai_settings["model"] = models[0]
                try:
                    self.ai_model_var.set(models[0])
                except tk.TclError:
                    pass
            self.ai_connection_status_text.set(
                f"Detected {len(models)} local model(s)." if models else "No local models found."
            )
            if self.screen == "settings":
                self.render()

        def error(exc: Exception) -> None:
            self.ai_connection_status_text.set(str(exc))

        self._run_background(work, done, error, busy_button=busy)

    def test_ai_connection_click(self) -> None:
        if self.closed:
            return
        settings = self._read_ai_settings_from_vars()
        if not settings.get("enabled"):
            self.ai_connection_status_text.set("Local AI is off. No connection was attempted.")
            return
        busy = self.buttons.get("ai_test_connection")
        self.ai_connection_status_text.set("Testing local connection...")

        def work() -> tuple[bool, str]:
            return ai_summary.test_connection(settings)

        def done(result: tuple[bool, str]) -> None:
            ok, message = result
            prefix = "Connected: " if ok else "Not connected: "
            self.ai_connection_status_text.set((prefix + message).strip())

        def error(exc: Exception) -> None:
            self.ai_connection_status_text.set(str(exc))

        self._run_background(work, done, error, busy_button=busy)

    def _current_dsm_entry(self) -> dict[str, Any] | None:
        if not self.dsm_selected:
            return None
        try:
            disorder = dsm.load_schema_bundle().disorder(self.dsm_selected)
        except (dsm.SchemaError, KeyError):
            return None
        work = self._dsm_work(self.dsm_selected)
        answers = work.get("answers", {})
        has_answers = any(
            value not in (None, False, "", [], {}) for value in (answers or {}).values()
        )
        specifiers = {
            group: sorted(values)
            for group, values in (work.get("specifiers") or {}).items()
            if values
        }
        active = bool(
            has_answers
            or specifiers
            or work.get("subtype")
            or work.get("reason")
            or str(work.get("modifier") or "none") != "none"
        )
        if not active:
            return None
        evaluation = self.evaluate_current_dsm()
        if evaluation is None:
            return None
        subtype_name = None
        if evaluation.subtype_id:
            subtype_name = next(
                (
                    s.get("name")
                    for s in disorder.get("subtypes", [])
                    if s.get("id") == evaluation.subtype_id
                ),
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
        return {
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

    def _ai_trends(self, screeners: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not (self.store.mode == "vault" and self.store.unlocked):
            return []
        records = self.all_records()
        history: dict[str, list[Any]] = {}
        for record in records:
            if record.get("kind") != "screener":
                continue
            instrument_id = str(record.get("instrument_id") or "")
            if not instrument_id:
                continue
            score = record.get("score")
            if isinstance(score, (int, float)) and not isinstance(score, bool):
                history.setdefault(instrument_id, []).append(score)
        trends: list[dict[str, Any]] = []
        for screener in screeners:
            instrument_id = str(screener.get("instrument_id") or "")
            current = screener.get("score")
            if not instrument_id or not isinstance(current, (int, float)) or isinstance(current, bool):
                continue
            scores = history.get(instrument_id, [])
            prior = None
            if len(scores) >= 2 and scores[-1] == current:
                prior = scores[-2]
            elif scores and scores[-1] != current:
                prior = scores[-1]
            if prior is None or prior == current:
                continue
            acronym = str(screener.get("name") or instrument_id)
            try:
                acronym = get_instrument(instrument_id).short_name
            except ValueError:
                pass
            delta = current - prior
            trends.append(
                {
                    "instrument_id": instrument_id,
                    "acronym": acronym,
                    "prior_score": prior,
                    "current_score": current,
                    "delta": delta,
                    "direction": "up" if delta > 0 else ("down" if delta < 0 else "same"),
                }
            )
        return trends

    def build_ai_snapshot(self) -> dict[str, Any]:
        data = self.build_report()
        entries = list(data.get("dsm_entries") or [])
        extra_flags = list(self.crisis_reasons)
        current = self._current_dsm_entry()
        if current is not None:
            replaced = False
            for index, entry in enumerate(entries):
                if entry.get("disorder_id") == current.get("disorder_id"):
                    entries[index] = current
                    replaced = True
                    break
            if not replaced:
                entries.append(current)
            try:
                disorder = dsm.load_schema_bundle().disorder(current["disorder_id"])
                work = self._dsm_work(current["disorder_id"])
                for reason in self._endorsed_risk_reasons(disorder, work.get("answers", {})):
                    if reason not in extra_flags:
                        extra_flags.append(reason)
            except (dsm.SchemaError, KeyError):
                pass
        include_trends = bool(
            self.ai_settings.get("include_trends")
            and self.store.mode == "vault"
            and self.store.unlocked
        )
        screeners = list(data.get("screeners") or [])
        trends = self._ai_trends(screeners) if include_trends else []
        enriched_report = dict(data)
        enriched_report["dsm_entries"] = entries
        enriched_report["crisis_flags"] = extra_flags
        return ai_summary.build_clinical_context_snapshot(
            report_data=enriched_report,
            trends=trends,
            include_longitudinal=include_trends,
        )

    def _clear_ai_payload_widget(self) -> None:
        widget = getattr(self, "ai_payload_widget", None)
        if widget is not None:
            try:
                if widget.winfo_exists():
                    widget.configure(state="normal")
                    widget.delete("1.0", "end")
                    widget.configure(state="disabled")
            except tk.TclError:
                pass
            self.ai_payload_widget = None

    def _discard_ai_draft(self, *, keep_payload: bool = False) -> None:
        self.ai_draft = None
        self.export_mode = "deterministic"
        if not keep_payload:
            self.ai_payload = None
            self.ai_payload_visible = False
        self._clear_ai_payload_widget()

    def _clear_ai_state(self) -> None:
        event = getattr(self, "_ai_cancel_event", None)
        if event is not None:
            try:
                event.set()
            except Exception:  # noqa: BLE001
                pass
        self._ai_cancel_event = None
        self._ai_request_id = int(getattr(self, "_ai_request_id", 0)) + 1
        self.ai_loading = False
        self._discard_ai_draft()
        for name in (
            "ai_progress_text",
            "ai_error_text",
            "ai_status_text",
            "ai_summary_hint_text",
        ):
            variable = getattr(self, name, None)
            if variable is not None:
                try:
                    variable.set("")
                except tk.TclError:
                    pass

    def set_export_mode(self, mode: str) -> None:
        if self.closed:
            return
        if mode not in ("deterministic", "ai"):
            return
        self.export_mode = mode
        if self.screen == "export":
            self.render()

    def toggle_ai_payload_inspector(self) -> None:
        if self.closed:
            return
        self.ai_payload_visible = not self.ai_payload_visible
        if self.screen == "export":
            self.render()

    def cancel_ai_generation(self) -> None:
        if self.closed:
            return
        self._clear_ai_state()
        self.ai_status_text.set("Generation cancelled. The deterministic summary is preserved.")
        if self.screen == "export":
            self.render()

    def revert_to_deterministic_summary(self) -> None:
        if self.closed:
            return
        self._clear_ai_state()
        self.ai_status_text.set("Reverted to the deterministic summary.")
        if self.screen == "export":
            self.render()

    def generate_ai_brief_click(self) -> None:
        if self.closed or self.ai_loading:
            return
        settings = self._read_ai_settings_from_vars()
        if not settings.get("enabled"):
            self.ai_error_text.set("Local AI is off. Enable it in Privacy and Settings first.")
            self.ai_summary_hint_text.set("Enable Local AI to generate an AI-enhanced brief.")
            if self.screen == "export":
                self.render()
            return
        ok, message = ai_summary.endpoint_indicator(
            str(settings.get("base_url") or ""),
            allow_private_lan=bool(settings.get("allow_private_lan", False)),
        )
        if not ok:
            self.ai_error_text.set(message)
            self.ai_status_text.set("Local endpoint rejected. Deterministic summary kept.")
            if self.screen == "export":
                self.render()
            return
        if not settings.get("model"):
            self.ai_error_text.set("Choose or detect a local model first.")
            self.ai_status_text.set("No model selected. Deterministic summary kept.")
            if self.screen == "export":
                self.render()
            return
        snapshot = self.build_ai_snapshot()
        if not (snapshot.get("screeners") or snapshot.get("dsm_entries")):
            self.ai_error_text.set(
                "Complete a screener or add a DSM-5-TR reference item before generating a brief."
            )
            self.ai_status_text.set("Not enough session data for an AI brief.")
            if self.screen == "export":
                self.render()
            return
        self._ai_request_id += 1
        request_id = self._ai_request_id
        cancel_event = threading.Event()
        self._ai_cancel_event = cancel_event
        self.ai_loading = True
        self.ai_error_text.set("")
        self.ai_status_text.set("Generating local brief...")
        self.ai_progress_text.set("Local model is reading the session snapshot...")
        self._discard_ai_draft(keep_payload=True)
        self.ai_payload = snapshot
        if self.screen == "export":
            self.render()

        def work() -> tuple[int, dict[str, Any]]:
            result = ai_summary.generate_ai_summary(
                snapshot, settings, cancel_event=cancel_event
            )
            return request_id, result

        def done(result: tuple[int, dict[str, Any]]) -> None:
            returned_id, draft = result
            if returned_id != self._ai_request_id:
                return
            self._ai_cancel_event = None
            self.ai_loading = False
            self.ai_progress_text.set("")
            self.ai_error_text.set("")
            draft = dict(draft)
            draft["payload"] = snapshot
            self.ai_draft = draft
            self.ai_payload = snapshot
            self.export_mode = "ai"
            badge = draft.get("badge") or draft.get("headline") or ""
            self.ai_status_text.set(
                "Local AI brief ready. " + str(badge)
            )
            if self.screen == "export":
                self.render()

        def error(exc: Exception) -> None:
            if self.closed or cancel_event is not self._ai_cancel_event:
                return
            self.ai_loading = False
            self._ai_cancel_event = None
            self.ai_progress_text.set("")
            self._discard_ai_draft()
            if isinstance(exc, ai_summary.AICancelledError):
                self.ai_status_text.set("Generation cancelled. The deterministic summary is preserved.")
            else:
                self.ai_error_text.set(
                    f"Local AI could not generate the brief: {exc} The deterministic summary is still available."
                )
                self.ai_status_text.set("Local AI unavailable. Deterministic summary preserved.")
            if self.screen == "export":
                self.render()

        self._run_background(work, done, error)

    # ------------------------------------------------------------ trends/export
    def build_report(self) -> dict[str, Any]:
        records = self.all_records()
        instrument_titles = {item.id: item.title for item in list_instruments()}
        screeners: list[dict[str, Any]] = []
        for record in records:
            if record.get("kind") != "screener":
                continue
            instrument_id = record.get("instrument_id")
            name = instrument_titles.get(str(instrument_id), str(instrument_id))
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
                    "calculation_lines": record.get("calculation_lines") or record.get("item_endorsements") or [],
                    "severity_label": record.get("severity_label") or "",
                    "subscales": record.get("subscales") or [],
                    "domains": record.get("domains") or [],
                    "flags": record.get("flags") or [],
                    "crisis_triggers": record.get("crisis_triggers") or [],
                    "screen_name": record.get("screen_name") or "",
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
        ai_block = None
        if self.export_mode == "ai" and isinstance(self.ai_draft, Mapping):
            draft = self.ai_draft
            ai_block = {
                "label": draft.get("badge") or draft.get("headline") or ai_summary.DRAFT_BADGE_OK,
                "badge": draft.get("badge") or draft.get("headline") or ai_summary.DRAFT_BADGE_OK,
                "verified": bool(draft.get("verified", False)),
                "warnings": list(draft.get("warnings") or []),
                "safety_alert": list(draft.get("safety_alert") or []),
                "sections": draft.get("sections") or {},
                "appendix": draft.get("appendix") or {},
                "model": draft.get("model") or "",
                "backend": draft.get("backend") or self.ai_settings.get("backend") or "",
                "generated_at": draft.get("generated_at") or "",
            }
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
                "ai_summary": ai_block,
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

    def _choose_export_path(self, fmt: str) -> Any:
        normalized = fmt.lower().lstrip(".")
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
        return chosen

    def export_report(self, fmt: str, path: Any = None) -> Any:
        if self.closed:
            return None
        normalized = fmt.lower().lstrip(".")
        if path is None:
            path = self._choose_export_path(normalized)
            if path is None:
                return None
        return self.export_report_to(normalized, path)

    def export_report_click(self, fmt: str) -> None:
        """UI export action: keep report writing off the Tk main thread."""

        if self.closed:
            return
        normalized = fmt.lower().lstrip(".")
        path = self._choose_export_path(normalized)
        if path is None:
            return
        data = self.build_report()
        self.export_status_text.set("Exporting summary…")
        busy = self.buttons.get(f"export_{'md' if normalized == 'markdown' else normalized}")

        def work() -> Any:
            return reports.write_report(path, normalized, data)

        def done(target: Any) -> None:
            self.report_data = data
            self.export_status_text.set(
                f"Saved {normalized.upper()} summary to {target}. This file is outside the app's memory; store it carefully."
            )

        def error(exc: Exception) -> None:
            self.export_status_text.set(str(exc))

        self._run_background(work, done, error, busy_button=busy)

    # --------------------------------------------------- background work
    def _drain_background_queue(self) -> None:
        while True:
            try:
                self._bg_queue.get_nowait()
            except queue.Empty:
                return
            self._bg_active = max(0, self._bg_active - 1)

    def _schedule_background_poll(self) -> None:
        if self.closed or self._bg_polling:
            return
        self._bg_polling = True
        try:
            self._bg_after_id = self.root.after(25, self._poll_background)
        except tk.TclError:
            self._bg_polling = False
            self._bg_after_id = None

    def _run_background(
        self,
        work: Callable[[], Any],
        on_success: Callable[[Any], None] | None = None,
        on_error: Callable[[Exception], None] | None = None,
        *,
        busy_button: tk.Button | None = None,
    ) -> None:
        """Run local I/O in a worker thread and deliver results on Tk's thread."""

        if self.closed:
            return
        generation = self._state_generation
        if busy_button is not None:
            try:
                if busy_button.winfo_exists():
                    self._set_button_enabled(busy_button, False)
            except tk.TclError:
                pass
        self._bg_active += 1

        def runner() -> None:
            try:
                result = work()
                if not self.closed and not getattr(self, "_closing_guard", False):
                    self._bg_queue.put((generation, True, result, on_success, on_error, busy_button))
            except Exception as exc:  # noqa: BLE001 - report local I/O failure in UI
                if not self.closed and not getattr(self, "_closing_guard", False):
                    self._bg_queue.put((generation, False, exc, on_success, on_error, busy_button))

        threading.Thread(target=runner, daemon=True).start()
        self._schedule_background_poll()

    def _poll_background(self) -> None:
        self._bg_after_id = None
        if self.closed:
            self._bg_polling = False
            return
        try:
            while True:
                generation, ok, value, on_success, on_error, button = self._bg_queue.get_nowait()
                self._bg_active = max(0, self._bg_active - 1)
                if button is not None:
                    try:
                        if button.winfo_exists():
                            self._set_button_enabled(button, True)
                    except tk.TclError:
                        pass
                if generation != self._state_generation:
                    continue
                try:
                    if ok:
                        if on_success is not None:
                            on_success(value)
                    elif on_error is not None:
                        on_error(value)
                except tk.TclError:
                    pass
        except queue.Empty:
            pass
        if self.closed or self._bg_active <= 0:
            self._bg_polling = False
            return
        self._bg_polling = False
        self._schedule_background_poll()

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

    # --------------------------------------------------- async UI actions
    def save_context_click(self) -> None:
        if self.closed:
            return
        if self.store.mode != "vault" or not self.store.unlocked:
            self.save_context()
            return
        tags = [tag for tag, var in self.stressor_vars.items() if bool(var.get())]
        try:
            self.stressor_tags = list(adaptive.validate_stressors(tags))
        except adaptive.AssessmentError as exc:
            self.context_status_text.set(str(exc))
            return
        self.session_notes = self.session_notes_var.get().strip() if hasattr(self, "session_notes_var") else self.session_notes
        self.med_note = self.med_note_var.get().strip() if hasattr(self, "med_note_var") else self.med_note
        store = self.store
        note = (self.session_notes + "\n" + self.med_note).strip()

        def work() -> None:
            store.set_notes(note)

        def done(_: Any) -> None:
            self.context_status_text.set("Context saved to the local encrypted vault with this session's notes.")

        def error(exc: Exception) -> None:
            self.context_status_text.set(str(exc))

        self.context_status_text.set("Saving context to the local encrypted vault…")
        self._run_background(work, done, error, busy_button=self.buttons.get("save_context"))

    def save_cultural_click(self) -> None:
        if self.closed:
            return
        if self.store.mode != "vault" or not self.store.unlocked:
            self.save_cultural()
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
        context = dict(self.cultural_responses)
        store = self.store

        def work() -> None:
            store.set_cultural_context(context)

        def done(_: Any) -> None:
            self.context_status_text.set("Cultural context saved to the local encrypted vault.")

        def error(exc: Exception) -> None:
            self.context_status_text.set(str(exc))

        self.context_status_text.set("Saving cultural context to the local encrypted vault…")
        self._run_background(work, done, error, busy_button=self.buttons.get("save_cultural"))

    def create_vault_click(self) -> None:
        if self.closed:
            return
        passphrase = self.vault_passphrase_var.get() if hasattr(self, "vault_passphrase_var") else ""
        path = self.vault_path

        def work() -> storage.Vault:
            vault = storage.Vault(path)
            vault.create(passphrase)
            return vault

        def done(vault: storage.Vault) -> None:
            self.vault = vault
            self.store = vault
            self.dsm_entries_cache = []
            self.vault_status_text.set(
                f"Encrypted vault created at {self.vault_path}. It is unlocked for this session. Keep your passphrase safe; it cannot be recovered."
            )
            if hasattr(self, "vault_passphrase_var"):
                try:
                    self.vault_passphrase_var.set("")
                except tk.TclError:
                    pass
            self._sync_status_messages()
            if self.screen == "settings":
                self.render()

        def error(exc: Exception) -> None:
            self.vault_status_text.set(str(exc))

        self.vault_status_text.set("Creating local encrypted vault…")
        self._run_background(work, done, error, busy_button=self.buttons.get("vault_create"))

    def unlock_vault_click(self) -> None:
        if self.closed:
            return
        passphrase = self.vault_passphrase_var.get() if hasattr(self, "vault_passphrase_var") else ""
        path = self.vault_path
        candidate = self.vault

        def work() -> storage.Vault:
            vault = candidate or storage.Vault(path)
            vault.unlock(passphrase)
            return vault

        def done(vault: storage.Vault) -> None:
            self._apply_unlocked_vault(vault)
            if hasattr(self, "vault_passphrase_var"):
                try:
                    self.vault_passphrase_var.set("")
                except tk.TclError:
                    pass

        def error(exc: Exception) -> None:
            self.vault_status_text.set(str(exc))

        self.vault_status_text.set("Unlocking local encrypted vault…")
        self._run_background(work, done, error, busy_button=self.buttons.get("vault_unlock"))

    def save_pdf_link_click(self) -> None:
        if self.closed:
            return
        path_text = self.pdf_path_var.get().strip() if hasattr(self, "pdf_path_var") else ""
        pages = dict(self.pdf_index.get("pages") or {})
        override = self._pdf_index_override()

        def work() -> tuple[Any, Any]:
            resolved = dsm.validate_pdf_path(path_text)
            target = dsm.save_pdf_index(str(resolved), pages, path=override)
            return resolved, target

        def done(result: tuple[Any, Any]) -> None:
            resolved, target = result
            self.pdf_index = {"pdf_path": str(resolved), "pages": pages}
            if hasattr(self, "pdf_path_var"):
                self.pdf_path_var.set(str(resolved))
            self.pdf_status_text.set(
                f"Local PDF link saved to {target}. The PDF was not copied, uploaded or bundled."
            )
            if self.screen == "settings":
                self.render()

        def error(exc: Exception) -> None:
            self.pdf_status_text.set(str(exc))

        self.pdf_status_text.set("Saving local PDF link…")
        self._run_background(work, done, error, busy_button=self.buttons.get("pdf_link"))

    def clear_pdf_link_click(self) -> None:
        if self.closed:
            return
        override = self._pdf_index_override()

        def work() -> Any:
            return dsm.save_pdf_index("", {}, path=override)

        def done(target: Any) -> None:
            self.pdf_index = {"pdf_path": "", "pages": {}}
            if hasattr(self, "pdf_path_var"):
                self.pdf_path_var.set("")
            self.pdf_status_text.set(f"Local PDF link cleared in {target}. No PDF file was touched.")
            if self.screen == "settings":
                self.render()

        def error(exc: Exception) -> None:
            self.pdf_status_text.set(str(exc))

        self.pdf_status_text.set("Clearing local PDF link…")
        self._run_background(work, done, error, busy_button=self.buttons.get("pdf_clear"))

    def save_disorder_pdf_page_click(self, disorder_id: str, text: str) -> None:
        if self.closed:
            return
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
        pdf_path = str(self.pdf_index.get("pdf_path") or "")
        pages = dict(self.pdf_index.get("pages") or {})
        pages[disorder_id] = page
        override = self._pdf_index_override()

        def work() -> Any:
            return dsm.save_pdf_index(pdf_path, pages, path=override)

        def done(target: Any) -> None:
            self.pdf_index = {"pdf_path": pdf_path, "pages": pages}
            self.pdf_status_text.set(
                f"Saved page {page} for {disorder_id} in the local index ({target})."
            )
            if self.screen == "workbench":
                self.render()

        def error(exc: Exception) -> None:
            self.pdf_status_text.set(str(exc))
            if self.screen == "workbench":
                self.render()

        self.pdf_status_text.set("Saving local page reference…")
        self._run_background(work, done, error, busy_button=self.buttons.get("dsm_save_pdf_page"))

    def save_safety_plan_click(self) -> None:
        if self.closed:
            return
        if self.store.mode != "vault" or not self.store.unlocked:
            self.save_safety_plan()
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
        store = self.store

        def work() -> None:
            store.set_safety_plan(plan)

        def done(_: Any) -> None:
            self.safety_status_text.set("Safety plan saved to the local encrypted vault.")

        def error(exc: Exception) -> None:
            self.safety_status_text.set(str(exc))

        self.safety_status_text.set("Saving safety plan to the local encrypted vault…")
        self._run_background(work, done, error, busy_button=self.buttons.get("save_safety_plan"))

    # ------------------------------------------------------------ theme/vault
    def _rebuild_shell(self) -> None:
        """Rebuild the persistent shell so theme and font changes apply everywhere."""

        if self.closed:
            return
        self._cancel_scheduled_ui()
        self.clear_toasts()
        self._atmosphere_key = None
        self._close_palette_window()
        try:
            self._unbind_mousewheel()
        except tk.TclError:
            pass
        self._pending_focus = None
        try:
            if self.shell.winfo_exists():
                self.shell.destroy()
        except tk.TclError:
            return
        self.extra_buttons.clear()
        self.nav_buttons.clear()
        self.buttons = {}
        self._sidebar_collapsed = False
        try:
            self.root.configure(bg=self.palette.bg)
        except tk.TclError:
            pass
        self._setup_ttk()
        self._build_shell()
        self.render()

    def _apply_appearance(
        self,
        theme_name: str,
        font_scale: str,
        *,
        persist: bool = True,
    ) -> bool:
        new_palette = get_palette(theme_name)
        if new_palette.name != theme_name or font_scale not in FONT_SCALES:
            return False
        self.palette = new_palette
        self.theme_name = theme_name
        self.font_scale_name = font_scale
        _apply_legacy_palette(new_palette)
        self._setup_fonts()
        self._rebuild_shell()
        self._broadcast_theme_change()
        if persist:
            self._save_session_preferences()
        return True

    def _broadcast_theme_change(self) -> None:
        """Notify optional shared widgets that the palette changed."""

        for widget in list(self.buttons.values()) + list(self.nav_buttons.values()):
            refresh = getattr(widget, "refresh_theme", None)
            if callable(refresh):
                try:
                    refresh()
                except tk.TclError:
                    pass
        self._refresh_nav_highlight()
        self._update_privacy_badge()

    def apply_theme(self, name: str) -> None:
        if self.closed:
            return
        self._apply_appearance(name, self.font_scale_name, persist=True)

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
        if name == "standard":
            name = "normal"
        if self.closed or name not in FONT_SCALES:
            return
        self._apply_appearance(self.theme_name, name, persist=True)

    def apply_density(self, name: str) -> None:
        if self.closed:
            return
        aliases = {"small": "compact", "normal": "default", "large": "large"}
        name = aliases.get(name, name)
        if name not in ("compact", "default", "large"):
            return
        self.density_name = name
        self._rebuild_shell()
        self._broadcast_theme_change()
        self._save_session_preferences()

    def set_reduced_motion(self, value: bool) -> None:
        self.reduced_motion = bool(value)
        self._atmosphere_key = None
        self._save_session_preferences()
        try:
            if self.screen == "settings":
                self.render()
        except tk.TclError:
            pass

    def clear_toasts(self) -> None:
        for after_id in list(self._toast_after_ids):
            try:
                self.root.after_cancel(after_id)
            except tk.TclError:
                pass
        self._toast_after_ids.clear()
        for widget in list(self.toast_widgets):
            try:
                if widget.winfo_exists():
                    widget.destroy()
            except tk.TclError:
                pass
        self.toast_widgets.clear()

    def show_toast(self, message: str, *, kind: str = "info", duration_ms: int = 2200) -> None:
        """Show a calm floating pill toast in the bottom-right corner."""

        if self.closed or not str(message).strip():
            return
        layer = getattr(self, "toast_layer", None)
        if layer is None:
            return
        palette = self.palette
        surface = palette.alert_bg if kind == "error" else palette.surface
        ink = palette.alert if kind == "error" else palette.ink
        border = palette.alert_border if kind == "error" else palette.border_strong
        pill = tk.Frame(
            layer,
            bg=surface,
            highlightthickness=1,
            highlightbackground=border,
            padx=14,
            pady=8,
        )
        pill.pack(fill="x", pady=(6, 0))
        tk.Label(
            pill,
            text=str(message),
            font=self.fonts["small_bold"],
            fg=ink,
            bg=surface,
            anchor="w",
            justify="left",
        ).pack(side="left")
        self.toast_widgets.append(pill)
        delay = 120 if self.reduced_motion else max(400, int(duration_ms))
        after_id: str | None = None

        def dismiss(target: tk.Frame = pill) -> None:
            if after_id in self._toast_after_ids:
                self._toast_after_ids.remove(after_id)
            self._dismiss_toast(target)

        try:
            after_id = self.root.after(delay, dismiss)
            self._toast_after_ids.append(after_id)
        except tk.TclError:
            pass

    def _dismiss_toast(self, widget: tk.Frame) -> None:
        try:
            if widget.winfo_exists():
                widget.destroy()
        except tk.TclError:
            pass
        if widget in self.toast_widgets:
            self.toast_widgets.remove(widget)

    def toggle_dark_mode(self) -> None:
        self.apply_theme("light" if self.theme_name == "dark" else "dark")

    def _save_session_preferences(self) -> None:
        if self.store.mode == "vault" and self.store.unlocked:
            try:
                self.store.set_settings(
                    {
                        "theme": self.theme_name,
                        "font_scale": self.font_scale_name,
                        "density": self.density_name,
                        "reduced_motion": self.reduced_motion,
                        "ai": dict(self.ai_settings),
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
            self.store.lock()
            self._clear_vault_caches()
        self.store = storage.EphemeralStore()
        self.vault = None
        self.vault_status_text.set(
            "Switched to Ephemeral Session Mode. Zero disk writes from now on. The previous vault file, if any, was left untouched."
        )
        self._sync_status_messages()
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
        self.render()
        return True

    def create_vault_from_entry(self) -> None:
        passphrase = self.vault_passphrase_var.get() if hasattr(self, "vault_passphrase_var") else ""
        if self.create_vault(passphrase):
            try:
                self.vault_passphrase_var.set("")
            except tk.TclError:
                pass

    def _clear_vault_caches(self) -> None:
        self._clear_ai_state()
        self.dsm_entries_cache = []
        self.safety_plan = {}
        self.cultural_responses = {}
        self.session_notes = ""
        self.med_note = ""
        self.safety_plan_entries.clear()
        for name in ("session_notes_var", "med_note_var", "vault_passphrase_var"):
            variable = getattr(self, name, None)
            if variable is not None:
                try:
                    variable.set("")
                except tk.TclError:
                    pass
        if getattr(self, "report_data", None) is not None:
            self.report_data = None

    def _apply_unlocked_vault(self, vault: storage.Vault) -> None:
        self.vault = vault
        self.store = vault
        self.dsm_entries_cache = vault.dsm_entries()
        self.safety_plan = vault.safety_plan()
        self.cultural_responses = {str(k): str(v) for k, v in vault.cultural_context().items()}
        self.session_notes = vault.notes()
        self.med_note = ""
        if hasattr(self, "vault_passphrase_var"):
            try:
                self.vault_passphrase_var.set("")
            except tk.TclError:
                pass
        settings = vault.settings()
        if isinstance(settings.get("reduced_motion"), bool):
            self.reduced_motion = settings["reduced_motion"]
        if isinstance(settings.get("ai"), Mapping):
            self.ai_settings = ai_summary.normalize_settings(settings["ai"])
            self._sync_ai_vars_from_settings()
        theme_name = str(settings.get("theme") or self.theme_name)
        font_scale = str(settings.get("font_scale") or self.font_scale_name)
        density = str(settings.get("density") or self.density_name)
        if density not in ("compact", "default", "large"):
            density = self.density_name
        self.density_name = density
        appearance_changed = False
        if theme_name in ("light", "dark", "high_contrast") and font_scale in FONT_SCALES:
            if theme_name != self.theme_name or font_scale != self.font_scale_name:
                appearance_changed = self._apply_appearance(
                    theme_name, font_scale, persist=False
                )
        self.vault_status_text.set(
            f"Encrypted vault unlocked. {len(vault.records())} record(s) loaded from {self.vault_path}."
        )
        self._sync_status_messages()
        if not appearance_changed:
            self.render()

    def unlock_vault(self, passphrase: str) -> bool:
        if self.closed:
            return False
        try:
            vault = self.vault or storage.Vault(self.vault_path)
            vault.unlock(passphrase)
        except storage.VaultError as exc:
            self.vault_status_text.set(str(exc))
            return False
        self._apply_unlocked_vault(vault)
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
            self._clear_vault_caches()
            self.vault_status_text.set(
                "Vault locked. No vault data is loaded in memory. The encrypted file stays on disk."
            )
        else:
            self.vault_status_text.set("No vault is active. The app is in Ephemeral Session Mode.")
        self._sync_status_messages()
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
        self._clear_vault_caches()
        self.vault_status_text.set(
            "Vault wiped. The local encrypted file was deleted. The app is back in Ephemeral Session Mode."
        )
        self._sync_status_messages()
        self.render()



def create_app(root: tk.Misc | None = None) -> App:
    """Create the Tk root when needed and return the ready application."""

    if root is None:
        root = tk.Tk()
    return App(root)
