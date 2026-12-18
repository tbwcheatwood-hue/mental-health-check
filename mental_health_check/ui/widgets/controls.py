"""Owner-drawn controls and micro-interaction widgets for the desktop UI."""

from __future__ import annotations

import tkinter as tk
from typing import Any, Callable, Iterable, Sequence


def token(palette: Any, name: str, fallback: str = "") -> str:
    """Read a design token defensively so widgets work during theme rollout."""

    value = getattr(palette, name, None)
    if isinstance(value, str) and value:
        return value
    if fallback:
        return fallback
    aliases = {
        "canvas": "bg",
        "text_primary": "ink",
        "text_secondary": "muted",
        "text_muted": "muted",
        "surface_hover": "surface_alt",
        "rail": "surface_alt",
        "modal": "surface",
        "specular_top": "border_strong",
        "accent_tint": "accent_soft",
        "crisis": "alert",
    }
    alias = aliases.get(name)
    return str(getattr(palette, alias, "")) if alias else ""


def radius(palette: Any, name: str, fallback: int) -> int:
    radii = getattr(palette, "radii", None)
    if isinstance(radii, dict) and name in radii:
        try:
            return int(radii[name])
        except (TypeError, ValueError):
            pass
    try:
        return int(fallback)
    except (TypeError, ValueError):
        return 8


def rounded_polygon(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    r: float,
    **options: Any,
) -> int:
    """Draw a smooth rounded rectangle as a canvas polygon."""

    if x2 < x1:
        x1, x2 = x2, x1
    if y2 < y1:
        y1, y2 = y2, y1
    r = max(0.0, min(float(r), (x2 - x1) / 2.0, (y2 - y1) / 2.0))
    points = [
        x1 + r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, splinesteps=24, **options)


def _draw_icon(
    canvas: tk.Canvas,
    name: str,
    x: float,
    y: float,
    *,
    size: int = 16,
    color: str = "",
) -> None:
    try:
        from ..icons import draw_icon  # type: ignore

        draw_icon(canvas, name, x, y, size=size, color=color)
    except (ImportError, AttributeError, tk.TclError, TypeError, ValueError):
        return


class TactileButton(tk.Frame):
    """Theme-aware 4-tier button with hover, pressure and focus states.

    It keeps a small Tk-compatible surface used by the app's existing tests and
    keyboard helpers: ``invoke``, ``cget`` for text/state/bg/fg/font/focus
    properties, and normal ``configure`` updates for state and text.
    """

    def __init__(
        self,
        parent: tk.Misc,
        app: Any,
        text: str,
        command: Callable[[], Any] | None = None,
        *,
        kind: str = "secondary",
        key: str | None = None,
        compact: bool = False,
        icon: str | None = None,
        **kwargs: Any,
    ) -> None:
        self.app = app
        self.palette = getattr(app, "palette", None)
        self._command = command
        self._text = str(text)
        self._state = "normal"
        self._kind = kind if kind in ("primary", "secondary", "ghost", "crisis", "panic") else "secondary"
        self._compact = bool(compact)
        self._icon = icon
        self._hover = False
        self._pressed = False
        self._focused = False
        self._takefocus = True
        try:
            parent_bg = str(parent.cget("bg"))
        except (tk.TclError, AttributeError):
            parent_bg = token(self.palette, "canvas", "#101216")
        self._parent_bg = parent_bg
        self._font_spec = self._font()
        self._fill = ""
        self._fg = ""
        self._border = ""
        super().__init__(
            parent,
            bg=parent_bg,
            highlightthickness=0,
            bd=0,
            takefocus=1,
            cursor="hand2" if self._state == "normal" else "arrow",
        )
        self._height = 32 if self._compact else 42
        self._padx = 12 if self._compact else 18
        self.canvas = tk.Canvas(
            self,
            bg=parent_bg,
            highlightthickness=0,
            bd=0,
            height=self._height + 6,
            width=80,
        )
        self.canvas.pack(fill="both", expand=True)
        self.label = tk.Label(
            self.canvas,
            text=self._text,
            font=self._font_spec,
            bg=parent_bg,
            fg=token(self.palette, "text_primary", "#EDF1F7"),
            bd=0,
            padx=0,
            pady=0,
            anchor="center",
            justify="center",
            cursor="hand2",
        )
        self._label_id = self.canvas.create_window(0, 0, window=self.label, anchor="center")
        self._refresh_colors()
        self._measure()
        self._configure_bindings()
        for option, value in kwargs.items():
            if option in ("state", "text", "bg", "fg", "font"):
                self.configure(**{option: value})
        if key is not None:
            buttons = getattr(app, "buttons", None)
            if isinstance(buttons, dict):
                buttons[key] = self

    # ----------------------------------------------------------- geometry
    def _font(self) -> Any:
        fonts = getattr(self.app, "fonts", {})
        if isinstance(fonts, dict):
            return fonts.get("button", ("TkDefaultFont", 10, "bold"))
        return ("TkDefaultFont", 10, "bold")

    def _measure(self) -> None:
        try:
            text_width = int(self.label.winfo_reqwidth())
        except tk.TclError:
            text_width = len(self._text) * 7
        icon_extra = 22 if self._icon else 0
        requested = max(44, text_width + self._padx * 2 + icon_extra)
        self.canvas.configure(width=requested, height=self._height + 6)

    # ------------------------------------------------------------- drawing
    def _refresh_colors(self) -> None:
        p = self.palette
        surface = token(p, "surface", "#181D27")
        canvas_bg = token(p, "canvas", "#0E1116")
        accent = token(p, "accent", "#6D8CFF")
        on_accent = token(p, "on_accent", "#FFFFFF")
        hover = token(p, "surface_hover", surface)
        border = token(p, "border", "#262E3D")
        border_strong = token(p, "border_strong", border)
        disabled_bg = token(p, "disabled_bg", surface)
        disabled_fg = token(p, "disabled_fg", border_strong)
        alert = token(p, "alert", "#ED7A6B")
        alert_bg = token(p, "alert_bg", surface)
        if self._state == "disabled":
            self._fill, self._fg, self._border = disabled_bg, disabled_fg, border
        elif self._kind == "primary":
            self._fill = accent if not self._hover else token(p, "accent_hover", accent)
            self._fg, self._border = on_accent, accent
        elif self._kind == "ghost":
            self._fill = canvas_bg if not self._hover else hover
            self._fg = token(p, "text_secondary", "#9AA5B8") if not self._hover else token(p, "text_primary", "#EDF1F7")
            self._border = self._fill
        elif self._kind in ("crisis", "panic"):
            self._fill = alert_bg if self._hover else surface
            self._fg = alert
            self._border = alert
        else:
            self._fill = hover if self._hover else surface
            self._fg = token(p, "text_primary", "#EDF1F7")
            self._border = border_strong if self._hover else border
        try:
            self.label.configure(bg=self._fill, fg=self._fg, font=self._font_spec)
            self._font_spec = self._font()
            self.label.configure(font=self._font_spec)
        except tk.TclError:
            pass

    def redraw(self) -> None:
        self._refresh_colors()
        try:
            if not self.canvas.winfo_exists():
                return
            width = int(self.canvas.winfo_width())
            configured = int(float(self.canvas.cget("width") or 80))
            width = max(44, width if width > 1 else configured)
            height = max(self._height + 6, int(self.canvas.winfo_height() or self._height + 6))
            self.canvas.delete("chrome")
            pad = 3
            offset = 1 if self._pressed and self._state == "normal" else 0
            p = self.palette
            bg = self._parent_bg
            self.canvas.configure(bg=bg)
            r = radius(p, "control", 8)
            # Soft lift shadow for primary actions on hover.
            if self._hover and self._state == "normal" and self._kind in ("primary", "secondary"):
                rounded_polygon(
                    self.canvas,
                    pad, pad + 1 + offset, width - pad, height - pad + 1 + offset,
                    r, fill=token(p, "border", "#262E3D"), outline="", tags="chrome",
                )
            rounded_polygon(
                self.canvas,
                pad, pad + offset, width - pad, height - pad + offset,
                r, fill=self._fill, outline=self._border, width=1, tags="chrome",
            )
            if self._kind == "primary" and self._state == "normal":
                rounded_polygon(
                    self.canvas,
                    pad + 2, pad + 1 + offset, width - pad - 2, pad + 2 + offset,
                    max(2, r - 2),
                    fill=token(p, "specular_top", "#FFFFFF"),
                    outline="",
                    stipple="gray50",
                    tags="chrome",
                )
            if self._focused and self._state == "normal":
                rounded_polygon(
                    self.canvas,
                    pad - 2, pad - 2 + offset, width - pad + 2, height - pad + 2 + offset,
                    r + 2, fill="", outline=token(p, "focus", "#8FC7FF"), width=2, tags="chrome",
                )
            text_x = width / 2
            if self._icon:
                _draw_icon(self.canvas, self._icon, pad + 17, (height) / 2 + offset, size=15, color=self._fg)
                text_x += 9
            self.canvas.coords(self._label_id, text_x, height / 2 + offset)
            self.canvas.itemconfigure(self._label_id, state="normal")
            self.canvas.tag_lower("chrome")
        except (tk.TclError, ValueError):
            pass

    def _configure_bindings(self) -> None:
        for widget in (self, self.canvas, self.label):
            widget.bind("<Button-1>", self._on_press, add="+")
            widget.bind("<ButtonRelease-1>", self._on_release, add="+")
            widget.bind("<Enter>", self._on_enter, add="+")
            widget.bind("<Leave>", self._on_leave, add="+")
        self.bind("<Return>", self._on_key, add="+")
        self.bind("<space>", self._on_key, add="+")
        self.bind("<FocusIn>", self._on_focus, add="+")
        self.bind("<FocusOut>", self._on_blur, add="+")
        self.bind("<Configure>", lambda _e=None: self.redraw(), add="+")
        self.label.bind("<Configure>", lambda _e=None: self.redraw(), add="+")

    # -------------------------------------------------------------- events
    def _on_enter(self, _event: tk.Event | None = None) -> None:
        if self._state == "disabled":
            return
        self._hover = True
        self.redraw()

    def _on_leave(self, _event: tk.Event | None = None) -> None:
        self._hover = False
        self._pressed = False
        self.redraw()

    def _on_press(self, _event: tk.Event | None = None) -> str:
        if self._state != "disabled":
            self._pressed = True
            self.focus_set()
            self.redraw()
        return "break"

    def _on_release(self, event: tk.Event | None = None) -> str:
        was_pressed = self._pressed
        self._pressed = False
        if was_pressed and self._state != "disabled":
            try:
                if event is not None and event.widget is not self.label:
                    widget = event.widget
                    x, y = event.x, event.y
                    if hasattr(widget, "winfo_width") and not (0 <= x <= widget.winfo_width() and 0 <= y <= widget.winfo_height()):
                        self.redraw()
                        return "break"
            except (tk.TclError, AttributeError):
                pass
            self.invoke()
        self.redraw()
        return "break"

    def _on_key(self, _event: tk.Event | None = None) -> str:
        self.invoke()
        return "break"

    def _on_focus(self, _event: tk.Event | None = None) -> None:
        self._focused = True
        self.redraw()

    def _on_blur(self, _event: tk.Event | None = None) -> None:
        self._focused = False
        self._pressed = False
        self.redraw()

    # ---------------------------------------------------- Tk compatibility
    def invoke(self) -> Any:
        if self._state == "disabled":
            return None
        self._pressed = True
        self._hover = False
        self.redraw()
        reduced = bool(getattr(self.app, "reduced_motion", False))
        result: Any = None
        try:
            if self._command is not None:
                result = self._command()
        finally:
            if reduced:
                self._release_visual()
            else:
                try:
                    self.after_idle(self._release_visual)
                except tk.TclError:
                    self._pressed = False
        return result

    def _release_visual(self) -> None:
        self._pressed = False
        self.redraw()

    def cget(self, key: str) -> Any:
        key = str(key)
        if key == "text":
            return self._text
        if key == "state":
            return self._state
        if key == "bg":
            self._refresh_colors()
            return self._fill
        if key == "fg":
            self._refresh_colors()
            return self._fg
        if key == "font":
            return self._font_spec
        if key == "takefocus":
            return 1 if self._state == "normal" and self._takefocus else 0
        if key == "highlightthickness":
            return 2
        if key == "highlightcolor":
            return token(self.palette, "focus", "#8FC7FF")
        if key == "highlightbackground":
            return token(self.palette, "border", "#262E3D")
        if key == "activebackground":
            return token(self.palette, "accent_hover", token(self.palette, "accent", "#6D8CFF"))
        if key == "activeforeground":
            return token(self.palette, "on_accent", "#FFFFFF")
        if key == "relief":
            return "flat"
        if key == "borderwidth":
            return 0
        if key == "cursor":
            return "hand2" if self._state == "normal" else "arrow"
        if key == "width":
            try:
                return int(self.canvas.cget("width"))
            except (tk.TclError, ValueError):
                return 0
        return super().cget(key)

    def configure(self, cnf: Any = None, **kwargs: Any) -> Any:
        if cnf is not None and not isinstance(cnf, dict):
            return super().configure(cnf, **kwargs)
        if isinstance(cnf, dict):
            merged = dict(cnf)
            merged.update(kwargs)
            kwargs = merged
        unknown: dict[str, Any] = {}
        for key, value in kwargs.items():
            if key == "state":
                self._state = "disabled" if str(value) == "disabled" else "normal"
                self._takefocus = self._state == "normal"
                self.configure_cursor("hand2" if self._state == "normal" else "arrow")
                self._refresh_colors()
                self.redraw()
            elif key == "text":
                self._text = str(value)
                try:
                    self.label.configure(text=self._text)
                except tk.TclError:
                    pass
                self.redraw()
            elif key == "font":
                self._font_spec = value
                try:
                    self.label.configure(font=value)
                except tk.TclError:
                    pass
                self.redraw()
            elif key in ("bg", "fg"):
                # Theme-driven colors win over stale legacy callbacks.
                self._refresh_colors()
                self.redraw()
            else:
                unknown[key] = value
        if unknown:
            return super().configure(**unknown)
        return None

    config = configure

    def configure_cursor(self, cursor: str) -> None:
        try:
            super().configure(cursor=cursor)
            self.label.configure(cursor=cursor)
            self.canvas.configure(cursor=cursor)
        except tk.TclError:
            pass

    def set_text(self, text: str) -> None:
        self.configure(text=text)

    def set_enabled(self, enabled: bool) -> None:
        self.configure(state="normal" if enabled else "disabled")

    def set_kind(self, kind: str) -> None:
        if kind in ("primary", "secondary", "ghost", "crisis", "panic"):
            self._kind = kind
            self.redraw()

    def on_theme_change(self) -> None:
        self.palette = getattr(self.app, "palette", self.palette)
        self.redraw()

    def __setitem__(self, key: str, value: Any) -> None:
        self.configure(**{key: value})

    def __getitem__(self, key: str) -> Any:
        return self.cget(key)


def make_button(
    parent: tk.Misc,
    app: Any,
    text: str,
    command: Callable[[], Any] | None = None,
    *,
    kind: str = "secondary",
    key: str | None = None,
    compact: bool = False,
    icon: str | None = None,
    **kwargs: Any,
) -> TactileButton:
    """Create a theme-aware button and optionally register it in app.buttons."""

    return TactileButton(
        parent,
        app,
        text,
        command,
        kind=kind,
        key=key,
        compact=compact,
        icon=icon,
        **kwargs,
    )


def make_option_tile(
    parent: tk.Misc,
    app: Any,
    *,
    question_number: int,
    option: Any,
    variable: tk.Variable,
    value: int,
    command: Callable[[], Any] | None = None,
    prefix: str | int | None = None,
    width: int | None = None,
) -> tuple[tk.Radiobutton, tk.Frame]:
    """Create a padded option tile plus a Tk-compatible radio control.

    The returned radio keeps the contract used by the keyboard layer and older
    tests (text includes the label and an ○/● state marker, variable, value,
    takefocus and focus_set), while the visible surface is a custom tile.
    """

    p = getattr(app, "palette", None)
    bg = token(p, "surface", "#181D27")
    border = token(p, "border", "#262E3D")
    accent = token(p, "accent", "#6D8CFF")
    label_fg = token(p, "text_primary", "#EDF1F7")
    muted = token(p, "text_secondary", "#9AA5B8")
    scale_name = getattr(app, "font_scale_name", "normal")
    fonts = getattr(app, "fonts", {})
    option_font = fonts.get("option", ("TkDefaultFont", 11)) if isinstance(fonts, dict) else ("TkDefaultFont", 11)
    option_bold = fonts.get("option_bold", ("TkDefaultFont", 11, "bold")) if isinstance(fonts, dict) else ("TkDefaultFont", 11, "bold")
    keycap = str(question_number if prefix is None else prefix)
    label_text = str(getattr(option, "label", option))

    tile = tk.Frame(
        parent,
        bg=bg,
        highlightthickness=1,
        highlightbackground=border,
        highlightcolor=border,
        bd=0,
        takefocus=0,
    )
    if width is not None:
        try:
            tile.configure(width=int(width))
        except (tk.TclError, ValueError):
            pass

    keycap_canvas = tk.Canvas(tile, width=30, height=30, bg=bg, highlightthickness=0, bd=0)
    keycap_canvas.pack(side="left", padx=(12, 8), pady=11)
    text_label = tk.Label(
        tile,
        text=label_text,
        font=option_font,
        fg=label_fg,
        bg=bg,
        anchor="w",
        justify="left",
        wraplength=520,
        cursor="hand2",
    )
    text_label.pack(side="left", fill="x", expand=True, pady=11)
    ring_canvas = tk.Canvas(tile, width=28, height=28, bg=bg, highlightthickness=0, bd=0, cursor="hand2")
    ring_canvas.pack(side="right", padx=(8, 12), pady=11)

    def wrapped(*_args: Any) -> Any:
        if command is not None:
            return command()
        return None

    radio = tk.Radiobutton(
        tile,
        variable=variable,
        value=value,
        text=f"{keycap}  ○  {label_text}",
        command=wrapped,
        takefocus=1,
        highlightthickness=2,
        highlightbackground=bg,
        highlightcolor=token(p, "focus", "#8FC7FF"),
        state="normal",
        bd=0,
        indicatoron=True,
    )
    # Keep the real radio mapped (so focus_set/focus_get works) but nearly invisible.
    radio.place(x=0, y=0, width=1, height=1)
    state = {"hover": False, "focus": False}

    def draw_keycap(selected: bool) -> None:
        try:
            keycap_canvas.delete("all")
            key_fill = token(p, "accent_soft", "#232B3A") if selected else token(p, "modal", "#232B3A")
            key_border = accent if selected else token(p, "border_strong", border)
            rounded_polygon(keycap_canvas, 1, 1, 29, 29, radius(p, "keycap", 4), fill=key_fill, outline=key_border, width=1)
            keycap_canvas.create_text(
                15, 15, text=keycap, fill=accent if selected else muted,
                font=fonts.get("mono_small", ("TkFixedFont", 9, "bold")) if isinstance(fonts, dict) else ("TkFixedFont", 9, "bold"),
            )
        except tk.TclError:
            pass

    def draw_ring(selected: bool) -> None:
        try:
            ring_canvas.delete("all")
            if selected:
                ring_canvas.create_oval(3, 3, 25, 25, outline=accent, width=2)
                ring_canvas.create_oval(7, 7, 21, 21, fill=accent, outline=accent)
                ring_canvas.create_line(11, 14, 14, 17, 18, 11, fill=token(p, "on_accent", "#FFFFFF"), width=2, capstyle=tk.ROUND, joinstyle=tk.ROUND)
            else:
                ring_canvas.create_oval(3, 3, 25, 25, outline=token(p, "border_strong", border) if not state["focus"] else token(p, "focus", accent), width=2)
                if state["hover"]:
                    ring_canvas.create_oval(8, 8, 20, 20, fill=token(p, "surface_hover", bg), outline="")
        except tk.TclError:
            pass

    def refresh(*_args: Any) -> None:
        try:
            selected = int(variable.get()) == int(value)
        except (tk.TclError, TypeError, ValueError):
            selected = False
        try:
            tile_bg = token(p, "accent_tint", token(p, "accent_soft", "#232B3A")) if selected else (
                token(p, "surface_hover", bg) if state["hover"] else bg
            )
            tile_border = accent if selected else (
                token(p, "focus", accent) if state["focus"] else (token(p, "border_strong", border) if state["hover"] else border)
            )
            for widget in (tile, keycap_canvas, text_label, ring_canvas, radio):
                widget.configure(bg=tile_bg)
            text_label.configure(fg=label_fg, font=option_bold if selected else option_font)
            tile.configure(
                bg=tile_bg,
                highlightthickness=2 if (selected or state["focus"]) else 1,
                highlightbackground=tile_border,
                highlightcolor=tile_border,
            )
            if selected:
                radio.configure(
                    text=f"{keycap}  ●  {label_text}",
                    bg=tile_bg,
                    fg=label_fg,
                    selectcolor=tile_bg,
                    highlightbackground=tile_bg,
                    highlightcolor=token(p, "focus", "#8FC7FF"),
                    takefocus=1,
                )
            else:
                radio.configure(
                    text=f"{keycap}  ○  {label_text}",
                    bg=tile_bg,
                    fg=label_fg,
                    selectcolor=tile_bg,
                    highlightbackground=tile_bg,
                    highlightcolor=token(p, "focus", "#8FC7FF"),
                    takefocus=1,
                )
            draw_keycap(selected)
            draw_ring(selected)
        except tk.TclError:
            pass

    def select(_event: tk.Event | None = None) -> str:
        if str(radio.cget("state")) != "disabled":
            radio.invoke()
        return "break"

    def on_enter(_event: tk.Event | None = None) -> None:
        state["hover"] = True
        refresh()
        try:
            tile.configure(cursor="hand2")
        except tk.TclError:
            pass

    def on_leave(_event: tk.Event | None = None) -> None:
        state["hover"] = False
        refresh()

    def focus_in(_event: tk.Event | None = None) -> None:
        state["focus"] = True
        refresh()

    def focus_out(_event: tk.Event | None = None) -> None:
        state["focus"] = False
        refresh()

    for widget in (tile, keycap_canvas, text_label, ring_canvas):
        widget.bind("<Button-1>", select, add="+")
        widget.bind("<Enter>", on_enter, add="+")
        widget.bind("<Leave>", on_leave, add="+")
    radio.bind("<FocusIn>", focus_in, add="+")
    radio.bind("<FocusOut>", focus_out, add="+")
    radio.bind("<Return>", select, add="+")
    radio.bind("<space>", select, add="+")
    trace_id: list[str | None] = [None]
    try:
        trace_id[0] = variable.trace_add("write", refresh)
    except (AttributeError, tk.TclError):
        trace_id[0] = None

    def cleanup_trace(event: tk.Event) -> None:
        if event.widget is not tile:
            return
        if trace_id[0] is not None:
            try:
                variable.trace_remove("write", trace_id[0])
            except (tk.TclError, ValueError):
                pass
            trace_id[0] = None

    tile.bind("<Destroy>", cleanup_trace, add="+")

    def resize(event: tk.Event) -> None:
        try:
            wrap = max(80, int(event.width) - 110)
            text_label.configure(wraplength=wrap)
        except (tk.TclError, TypeError, ValueError):
            pass

    tile.bind("<Configure>", resize, add="+")
    refresh()
    return radio, tile


class SteppedScale(tk.Scale):
    """A real Tk Scale with a owner-drawn stepped percentage track."""

    def __init__(
        self,
        parent: tk.Misc,
        app: Any,
        variable: tk.Variable,
        command: Callable[[str], Any] | None = None,
        *,
        from_: int = 0,
        to: int = 100,
        resolution: int = 10,
        width: int = 420,
    ) -> None:
        self.app = app
        self.palette = getattr(app, "palette", None)
        self._command = command
        self._hover = False
        self._focused = False
        p = self.palette
        bg = token(p, "canvas", "#0E1116")
        surface = token(p, "surface", "#181D27")
        super().__init__(
            parent,
            from_=from_,
            to=to,
            resolution=resolution,
            orient=tk.HORIZONTAL,
            showvalue=False,
            variable=variable,
            command=self._on_scale,
            takefocus=1,
            highlightthickness=2,
            highlightbackground=token(p, "border", "#262E3D"),
            highlightcolor=token(p, "focus", "#8FC7FF"),
            bd=0,
            relief=tk.FLAT,
            sliderrelief=tk.FLAT,
            bg=bg,
            troughcolor=surface,
            activebackground=token(p, "accent", "#6D8CFF"),
            length=width,
            width=78,
            sliderlength=22,
        )
        self._canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0, cursor="hand2", takefocus=0)
        self._canvas.place(x=2, y=2, relwidth=1.0, width=-4, relheight=1.0, height=-4)
        self._canvas.bind("<Button-1>", self._on_click, add="+")
        self._canvas.bind("<B1-Motion>", self._on_click, add="+")
        self._canvas.bind("<Enter>", self._on_enter, add="+")
        self._canvas.bind("<Leave>", self._on_leave, add="+")
        self.bind("<FocusIn>", self._on_focus, add="+")
        self.bind("<FocusOut>", self._on_blur, add="+")
        self.bind("<Configure>", lambda _e=None: self.redraw(), add="+")
        self._tracked_variable = variable
        self._var_trace_id: str | None = None
        try:
            self._var_trace_id = variable.trace_add("write", lambda *_a: self.redraw())
        except (AttributeError, tk.TclError):
            pass
        self.bind("<Destroy>", self._on_destroy, add="+")
        self.redraw()

    def _on_destroy(self, event: tk.Event) -> None:
        if event.widget is not self:
            return
        trace_id = getattr(self, "_var_trace_id", None)
        if trace_id is None:
            return
        try:
            self._tracked_variable.trace_remove("write", trace_id)
        except (tk.TclError, ValueError, AttributeError):
            pass
        self._var_trace_id = None

    def _on_scale(self, value: str) -> None:
        self.redraw()
        if self._command is not None:
            self._command(value)

    def _set_from_x(self, x: int) -> None:
        try:
            width = max(80, int(self._canvas.winfo_width()))
        except tk.TclError:
            width = 420
        left, right = 28, width - 28
        span = max(1, right - left)
        fraction = max(0.0, min(1.0, (x - left) / span))
        low = int(float(self.cget("from")))
        high = int(float(self.cget("to")))
        step = int(float(self.cget("resolution"))) or 10
        raw = low + fraction * (high - low)
        snapped = int(round((raw - low) / step) * step + low)
        snapped = max(low, min(high, snapped))
        self.set(snapped)

    def _on_click(self, event: tk.Event) -> str:
        try:
            self.focus_set()
        except tk.TclError:
            pass
        self._set_from_x(int(event.x))
        return "break"

    def _on_enter(self, _event: tk.Event | None = None) -> None:
        self._hover = True
        self.redraw()

    def _on_leave(self, _event: tk.Event | None = None) -> None:
        self._hover = False
        self.redraw()

    def _on_focus(self, _event: tk.Event | None = None) -> None:
        self._focused = True
        self.redraw()

    def _on_blur(self, _event: tk.Event | None = None) -> None:
        self._focused = False
        self.redraw()

    def redraw(self) -> None:
        canvas = getattr(self, "_canvas", None)
        if canvas is None:
            return
        try:
            if not canvas.winfo_exists():
                return
            width = int(canvas.winfo_width())
            if width <= 1:
                width = int(float(self.cget("width") or 420))
            height = int(canvas.winfo_height())
            if height <= 1:
                height = 56
            height = max(height, 56)
            canvas.delete("all")
            p = self.palette
            bg = token(p, "canvas", "#0E1116")
            surface = token(p, "surface", "#181D27")
            accent = token(p, "accent", "#6D8CFF")
            muted = token(p, "text_secondary", "#9AA5B8")
            text_fg = token(p, "text_primary", "#EDF1F7")
            canvas.configure(bg=bg)
            try:
                value = float(self.get())
            except (tk.TclError, ValueError):
                value = 0.0
            low = float(self.cget("from"))
            high = float(self.cget("to"))
            span = max(1.0, high - low)
            fraction = max(0.0, min(1.0, (value - low) / span))
            pill_w = 58
            rounded_polygon(canvas, width - pill_w - 4, 5, width - 4, 29, 12, fill=token(p, "accent_tint", surface), outline=token(p, "border", "#262E3D"), width=1)
            canvas.create_text(width - pill_w / 2 - 4, 17, text=f"{int(round(value))}%", fill=text_fg, font=("TkFixedFont", 10, "bold"))
            canvas.create_text(6, 17, text="0%", anchor="w", fill=muted, font=("TkFixedFont", 9))
            track_y = min(height - 22, max(34, int(height * 0.58)))
            left, right = 28, max(60, width - 28)
            rounded_polygon(canvas, left, track_y - 3, right, track_y + 3, 3, fill=surface, outline=token(p, "border", "#262E3D"), width=1)
            marker_x = left + (right - left) * fraction
            if marker_x > left + 2:
                rounded_polygon(canvas, left, track_y - 3, max(left + 6, marker_x), track_y + 3, 3, fill=accent, outline="")
            steps = 10
            for index in range(steps + 1):
                x = left + (right - left) * index / steps
                canvas.create_line(x, track_y + 8, x, track_y + 12, fill=token(p, "border_strong", muted), width=1)
            # Score thumb with inner highlight.
            canvas.create_oval(marker_x - 8, track_y - 8, marker_x + 8, track_y + 8, fill=accent, outline=token(p, "surface", bg), width=2)
            canvas.create_oval(marker_x - 4, track_y - 5, marker_x + 1, track_y, fill=token(p, "specular_top", "#FFFFFF"), outline="", stipple="gray25")
            label_y = min(height - 5, track_y + 23)
            canvas.create_text(left, label_y, text="0%", anchor="w", fill=muted, font=("TkFixedFont", 8))
            canvas.create_text((left + right) / 2, label_y, text="50%", anchor="center", fill=muted, font=("TkFixedFont", 8))
            canvas.create_text(right, label_y, text="100%", anchor="e", fill=muted, font=("TkFixedFont", 8))
            if self._focused:
                rounded_polygon(canvas, 2, 32, width - 2, 62, 8, fill="", outline=token(p, "focus", "#8FC7FF"), width=2)
        except (tk.TclError, ValueError):
            pass


def make_stepped_slider(
    parent: tk.Misc,
    app: Any,
    variable: tk.Variable,
    command: Callable[[str], Any] | None = None,
    *,
    from_: int = 0,
    to: int = 100,
    resolution: int = 10,
    width: int = 420,
) -> tk.Scale:
    return SteppedScale(
        parent,
        app,
        variable,
        command,
        from_=from_,
        to=to,
        resolution=resolution,
        width=width,
    )


def make_segmented_control(
    parent: tk.Misc,
    app: Any,
    options: Sequence[Any],
    variable: tk.Variable,
    command: Callable[[], Any] | None = None,
    *,
    key_prefix: str | None = None,
) -> tk.Frame:
    p = getattr(app, "palette", None)
    track_bg = token(p, "surface_alt", "#1F2633")
    border = token(p, "border", "#262E3D")
    accent = token(p, "accent", "#6D8CFF")
    fg = token(p, "text_primary", "#EDF1F7")
    muted = token(p, "text_secondary", "#9AA5B8")
    track = tk.Frame(parent, bg=track_bg, highlightthickness=1, highlightbackground=border, bd=0, padx=3, pady=3)
    normalized: list[tuple[Any, str]] = []
    for item in options:
        if isinstance(item, (tuple, list)) and len(item) >= 2:
            normalized.append((item[0], str(item[1])))
        else:
            normalized.append((item, str(item)))
    buttons: list[tuple[tk.Radiobutton, Any]] = []
    fonts = getattr(app, "fonts", {})

    def refresh(*_args: Any) -> None:
        try:
            current = variable.get()
        except tk.TclError:
            return
        for radio, value in buttons:
            try:
                selected = str(current) == str(value)
                bg = token(p, "accent_soft", track_bg) if selected else track_bg
                radio.configure(
                    bg=bg,
                    fg=accent if selected else muted,
                    activebackground=bg,
                    activeforeground=accent if selected else fg,
                    selectcolor=bg,
                )
            except tk.TclError:
                pass

    def wrapped() -> None:
        if command is not None:
            command()

    for index, (value, label) in enumerate(normalized):
        radio = tk.Radiobutton(
            track,
            text=label,
            value=value,
            variable=variable,
            command=wrapped,
            indicatoron=False,
            relief=tk.FLAT,
            bd=0,
            padx=12,
            pady=6,
            takefocus=1,
            highlightthickness=2,
            highlightbackground=track_bg,
            highlightcolor=token(p, "focus", "#8FC7FF"),
            cursor="hand2",
            font=fonts.get("small_bold", ("TkDefaultFont", 9, "bold")) if isinstance(fonts, dict) else ("TkDefaultFont", 9, "bold"),
        )
        radio.pack(side="left", padx=(0 if index == 0 else 2, 0))
        buttons.append((radio, value))
        if key_prefix:
            radio.configure(text=label)
    trace_id: list[str | None] = [None]
    try:
        trace_id[0] = variable.trace_add("write", refresh)
    except (AttributeError, tk.TclError):
        trace_id[0] = None

    def cleanup_trace(event: tk.Event) -> None:
        if event.widget is not track:
            return
        if trace_id[0] is not None:
            try:
                variable.trace_remove("write", trace_id[0])
            except (tk.TclError, ValueError):
                pass
            trace_id[0] = None

    track.bind("<Destroy>", cleanup_trace, add="+")
    refresh()
    return track


def make_kbd_badge(parent: tk.Misc, app: Any, text: str) -> tk.Label:
    p = getattr(app, "palette", None)
    fonts = getattr(app, "fonts", {})
    return tk.Label(
        parent,
        text=text,
        font=fonts.get("mono_small", ("TkFixedFont", 9, "bold")) if isinstance(fonts, dict) else ("TkFixedFont", 9, "bold"),
        fg=token(p, "text_secondary", "#9AA5B8"),
        bg=token(p, "modal", "#232B3A"),
        padx=5,
        pady=1,
        highlightthickness=1,
        highlightbackground=token(p, "border_strong", "#354055"),
        bd=0,
        takefocus=0,
    )


def make_progress_rail(parent: tk.Misc, app: Any, total: int, current: int) -> tk.Canvas:
    p = getattr(app, "palette", None)
    bg = ""
    try:
        bg = str(parent.cget("bg"))
    except (tk.TclError, AttributeError):
        bg = token(p, "canvas", "#0E1116")
    canvas = tk.Canvas(parent, height=8, bg=bg, highlightthickness=0, bd=0)
    total = max(1, int(total))
    current = max(0, min(total, int(current)))

    def draw(event: tk.Event | None = None) -> None:
        try:
            width = int(canvas.winfo_width())
            if event is not None:
                width = int(event.width)
            if width <= 1:
                width = 300
            canvas.delete("all")
            # Shrink the gaps on narrow rails so every segment stays inside
            # the canvas instead of overflowing past the right edge.
            gap = 4.0
            if total > 1 and (width - gap * (total - 1)) / total < 4.0:
                gap = max(0.5, (width - total * 4.0) / (total - 1))
                if gap <= 0.5:
                    gap = 0.5
            seg_w = max(1.0, (width - gap * (total - 1)) / total)
            for index in range(total):
                x1 = index * (seg_w + gap)
                x2 = x1 + seg_w
                fill = token(p, "accent", "#6D8CFF") if index < current else token(p, "surface_hover", "#1F2633")
                rounded_polygon(canvas, x1, 1, x2, 7, 3, fill=fill, outline="")
        except (tk.TclError, ValueError):
            pass

    canvas.bind("<Configure>", draw, add="+")
    draw()
    return canvas


def make_error_banner(parent: tk.Misc, app: Any, text: str) -> tk.Frame:
    p = getattr(app, "palette", None)
    bg = token(p, "alert_bg", "#3A1F1A")
    border = token(p, "alert_border", "#8E4B3D")
    alert = token(p, "alert", "#ED7A6B")
    frame = tk.Frame(parent, bg=bg, highlightthickness=1, highlightbackground=border, bd=0, padx=12, pady=9)
    tk.Frame(frame, bg=alert, width=3).pack(side="left", fill="y", padx=(0, 10))
    label = tk.Label(
        frame,
        text=text,
        font=getattr(app, "fonts", {}).get("small_bold", ("TkDefaultFont", 9, "bold")) if isinstance(getattr(app, "fonts", {}), dict) else ("TkDefaultFont", 9, "bold"),
        fg=token(p, "text_primary", "#EDF1F7"),
        bg=bg,
        anchor="w",
        justify="left",
        wraplength=560,
    )
    label.pack(side="left", fill="x", expand=True)
    frame.error_label = label  # type: ignore[attr-defined]
    return frame


def make_empty_state(
    parent: tk.Misc,
    app: Any,
    title: str,
    body: str,
    *,
    icon: str = "file_text",
) -> tk.Frame:
    p = getattr(app, "palette", None)
    try:
        bg = str(parent.cget("bg"))
    except (tk.TclError, AttributeError):
        bg = token(p, "canvas", "#0E1116")
    frame = tk.Frame(parent, bg=bg, padx=16, pady=22)
    art = tk.Canvas(frame, width=72, height=72, bg=bg, highlightthickness=0, bd=0)
    art.pack()
    try:
        art.create_oval(6, 6, 66, 66, fill=token(p, "surface_alt", "#1F2633"), outline=token(p, "border", "#262E3D"), width=1)
        _draw_icon(art, icon, 36, 34, size=26, color=token(p, "text_muted", "#6B768B"))
    except tk.TclError:
        pass
    title_label = tk.Label(
        frame,
        text=title,
        font=getattr(app, "fonts", {}).get("h3", ("TkDefaultFont", 12, "bold")) if isinstance(getattr(app, "fonts", {}), dict) else ("TkDefaultFont", 12, "bold"),
        fg=token(p, "text_primary", "#EDF1F7"),
        bg=bg,
        anchor="center",
        justify="center",
    )
    title_label.pack(fill="x", pady=(8, 2))
    body_label = tk.Label(
        frame,
        text=body,
        font=getattr(app, "fonts", {}).get("small", ("TkDefaultFont", 9)) if isinstance(getattr(app, "fonts", {}), dict) else ("TkDefaultFont", 9),
        fg=token(p, "text_secondary", "#9AA5B8"),
        bg=bg,
        anchor="center",
        justify="center",
        wraplength=460,
    )
    body_label.pack(fill="x")
    return frame


def make_skeleton(parent: tk.Misc, app: Any, width: int = 300, height: int = 18) -> tk.Canvas:
    p = getattr(app, "palette", None)
    try:
        bg = str(parent.cget("bg"))
    except (tk.TclError, AttributeError):
        bg = token(p, "canvas", "#0E1116")
    canvas = tk.Canvas(parent, width=width, height=height, bg=bg, highlightthickness=0, bd=0)

    def draw(event: tk.Event | None = None) -> None:
        try:
            w = int(event.width) if event is not None else max(width, int(canvas.winfo_width() or width))
            h = max(height, int(canvas.winfo_height() or height))
            canvas.delete("all")
            rounded_polygon(canvas, 1, 1, max(4, w - 1), h - 1, min(6, h / 2), fill=token(p, "surface_hover", "#1F2633"), outline="")
        except (tk.TclError, TypeError, ValueError):
            pass

    canvas.bind("<Configure>", draw, add="+")
    draw()
    return canvas


def clear_toasts(app: Any) -> None:
    widgets = getattr(app, "toast_widgets", None)
    if isinstance(widgets, list):
        for widget in list(widgets):
            try:
                if widget.winfo_exists():
                    widget.destroy()
            except (tk.TclError, AttributeError):
                pass
        widgets.clear()
    root = getattr(app, "root", None)
    for attr in ("_toast_after_ids", "_toast_after"):
        afters = getattr(app, attr, None)
        if not isinstance(afters, list):
            continue
        for after_id in list(afters):
            try:
                if root is not None:
                    root.after_cancel(after_id)
            except (tk.TclError, AttributeError, ValueError):
                pass
        afters.clear()


def show_toast(
    app: Any,
    message: str,
    *,
    kind: str = "info",
    duration_ms: int = 2200,
) -> tk.Frame | None:
    """Show a floating bottom-right pill toast that auto-dismisses."""

    if getattr(app, "closed", False):
        return None
    root = getattr(app, "root", None)
    parent = getattr(app, "shell", None) or root
    if parent is None:
        return None
    p = getattr(app, "palette", None)
    bg = token(p, "modal", "#232B3A")
    border = token(p, "border_strong", "#354055")
    accent = token(p, "accent", "#6D8CFF")
    if kind in ("error", "danger", "crisis"):
        accent = token(p, "alert", "#ED7A6B")
        border = token(p, "alert_border", "#8E4B3D")
    elif kind in ("warn", "warning"):
        accent = token(p, "warn", "#E4B363")
    widgets = getattr(app, "toast_widgets", None)
    if not isinstance(widgets, list):
        widgets = []
        try:
            app.toast_widgets = widgets
        except AttributeError:
            pass
    afters = getattr(app, "_toast_after_ids", None)
    if not isinstance(afters, list):
        afters = getattr(app, "_toast_after", None)
    if not isinstance(afters, list):
        afters = []
        try:
            app._toast_after_ids = afters
        except AttributeError:
            pass
    toast = tk.Frame(parent, bg=bg, highlightthickness=1, highlightbackground=border, bd=0, padx=12, pady=9)
    tk.Frame(toast, bg=accent, width=3).pack(side="left", fill="y", padx=(0, 9))
    fonts = getattr(app, "fonts", {})
    label = tk.Label(
        toast,
        text=str(message),
        font=fonts.get("small_bold", ("TkDefaultFont", 9, "bold")) if isinstance(fonts, dict) else ("TkDefaultFont", 9, "bold"),
        fg=token(p, "text_primary", "#EDF1F7"),
        bg=bg,
        anchor="w",
        justify="left",
    )
    label.pack(side="left")
    stack_offset = -18 - 44 * len(widgets)
    try:
        toast.place(relx=1.0, rely=1.0, x=-18, y=stack_offset, anchor="se")
        toast.lift()
    except tk.TclError:
        pass
    widgets.append(toast)
    after_holder: dict[str, str | None] = {"id": None}

    def dismiss() -> None:
        after_id = after_holder["id"]
        if after_id is not None and after_id in afters:
            try:
                afters.remove(after_id)
            except ValueError:
                pass
        try:
            if toast.winfo_exists():
                toast.destroy()
        except (tk.TclError, AttributeError):
            pass
        try:
            widgets.remove(toast)
        except ValueError:
            pass
        # Re-stack remaining toasts.
        for index, remaining in enumerate(widgets):
            try:
                if remaining.winfo_exists():
                    remaining.place_configure(y=-18 - 44 * index)
            except (tk.TclError, AttributeError):
                pass

    reduced = bool(getattr(app, "reduced_motion", False))
    delay = max(400, int(duration_ms if not reduced else max(duration_ms, 2600)))
    if root is not None:
        try:
            after_id = root.after(delay, dismiss)
            after_holder["id"] = after_id
            afters.append(after_id)
        except (tk.TCLException, ValueError):  # pragma: no cover - defensive Tk fallback
            pass
    return toast


def OptionTile(*args: Any, **kwargs: Any) -> tuple[tk.Radiobutton, tk.Frame]:
    """Compatibility factory for a keycap option tile and its radio control."""

    return make_option_tile(*args, **kwargs)


__all__ = [
    "OptionTile",
    "SteppedScale",
    "TactileButton",
    "clear_toasts",
    "make_button",
    "make_empty_state",
    "make_error_banner",
    "make_kbd_badge",
    "make_option_tile",
    "make_progress_rail",
    "make_segmented_control",
    "make_skeleton",
    "make_stepped_slider",
    "radius",
    "rounded_polygon",
    "show_toast",
    "token",
]
