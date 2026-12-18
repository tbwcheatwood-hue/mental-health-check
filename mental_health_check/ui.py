"""Calm, keyboard-accessible Tk interface for Mental Health Check.

This module contains no scoring logic. All scores and result text come from
``screening.Session``. Answers live only in memory and nothing here writes
files, logs answers, opens links, or uses the network.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk
from typing import Any, Callable, Iterable

from .instruments import list_instruments
from .screening import IncompleteScreenError, Session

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
        self.shell = tk.Frame(self.root, bg=BG)
        self.shell.pack(fill="both", expand=True)
        self.shell.grid_rowconfigure(1, weight=1)
        self.shell.grid_columnconfigure(0, weight=1)
        self._build_masthead()
        self._build_body()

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

    def _build_body(self) -> None:
        self.body = tk.Frame(self.shell, bg=BG)
        self.body.grid(row=1, column=0, sticky="nsew")
        self.body.grid_rowconfigure(0, weight=1)
        self.body.grid_columnconfigure(0, weight=1)
        self.body.grid_columnconfigure(1, weight=0)

        self.main_wrap = tk.Frame(self.body, bg=BG)
        self.main_wrap.grid(row=0, column=0, sticky="nsew")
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
        panel.grid(row=0, column=1, sticky="new", padx=(2, 24), pady=(28, 24))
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

        if self.screen not in ("question", "result"):
            self.screen = "home"
            self.result_text.set("")

        if self.screen == "question":
            self._render_question()
        elif self.screen == "result":
            self._render_result()
        else:
            self._render_home()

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

    def _render_question(self) -> None:
        instrument = self.session.instrument
        if instrument is None:
            self.screen = "home"
            self._render_home()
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
        self._clear_result_panels()
        self.result_text.set("")
        self._pending_focus = "__first_radio__"
        self.render()

    def show_home(self) -> None:
        if self.closed:
            return
        self.session.return_home()
        self.screen = "home"
        self._clear_result_panels()
        self.result_text.set("")
        self._pending_focus = "start_phq2"
        self.render()

    def reset(self) -> None:
        if self.closed:
            return
        self.session.reset()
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
            self.session.submit()
        except IncompleteScreenError:
            self._update_submit_state()
            return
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
        except tk.TclError:
            pass
        self.closed = True
        self.screen = "home"
        try:
            self.root.destroy()
        except tk.TclError:
            pass


def create_app(root: tk.Misc | None = None) -> App:
    """Create the Tk root when needed and return the ready application."""

    if root is None:
        root = tk.Tk()
    return App(root)
