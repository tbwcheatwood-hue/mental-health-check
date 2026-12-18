"""Privacy & Settings view: theme, font, motion, privacy mode, vault and local PDF link."""

from __future__ import annotations

import tkinter as tk
from typing import Any

from ..theme import FONT_LABELS, FONT_SCALES, THEME_LABELS, THEME_NAMES

try:
    from ..theme import DENSITY_LABELS, DENSITY_SCALES
except ImportError:  # pragma: no cover - compatibility with older theme module
    DENSITY_SCALES = {"compact": 0.9, "default": 1.0, "large": 1.1}
    DENSITY_LABELS = {"compact": "Compact", "default": "Default", "large": "Large"}


def _lbl(app: Any, parent: tk.Misc, text: str, *, font: str = "body", fg: str | None = None, bg: str | None = None, **kwargs: Any) -> tk.Label:
    palette = app.palette
    if bg is None:
        try:
            bg = str(parent.cget("bg"))
        except tk.TclError:
            bg = palette.surface
    return tk.Label(parent, text=text, font=app.fonts[font], fg=fg or palette.ink, bg=bg, anchor="w", justify="left", **kwargs)


def _btn(app: Any, parent: tk.Misc, text: str, command: Any, key: str, kind: str = "secondary") -> tk.Button:
    palette = app.palette
    if kind == "primary":
        bg, fg, abg, afg, border = palette.accent, palette.on_accent, palette.accent_hover, palette.on_accent, palette.accent
    else:
        bg, fg, abg, afg, border = palette.surface, palette.ink, palette.accent_soft_light, palette.ink, palette.border_strong
    button = tk.Button(parent, text=text, command=command, font=app.fonts["small_bold"], relief="flat", borderwidth=0,
                       highlightthickness=2, takefocus=True, cursor="hand2", bg=bg, fg=fg, activebackground=abg,
                       activeforeground=afg, highlightbackground=border, highlightcolor=palette.focus, padx=12, pady=7,
                       anchor="w", justify="left")
    button.bind("<Return>", lambda _e, b=button: app._activate_button(b))
    app.buttons[key] = button
    return button


def _card(app: Any, parent: tk.Misc) -> tuple[tk.Frame, tk.Frame]:
    palette = app.palette
    outer = tk.Frame(parent, bg=palette.surface, highlightthickness=1, highlightbackground=palette.border, padx=16, pady=14)
    outer.pack(fill="x", pady=(0, 12))
    tk.Frame(outer, bg=getattr(palette, "specular_top", palette.border), height=1).pack(fill="x", pady=(0, 10))
    inner = tk.Frame(outer, bg=palette.surface)
    inner.pack(fill="both", expand=True)
    return outer, inner


def render(app: Any, page: tk.Frame) -> None:
    palette = app.palette
    _lbl(app, page, "PRIVACY & SETTINGS", font="overline", fg=palette.accent, bg=palette.bg).pack(fill="x")
    _lbl(app, page, "Privacy and settings", font="page_title", bg=palette.bg).pack(fill="x", pady=(4, 4))
    _lbl(
        app,
        page,
        "Defaults are private and local. Ephemeral Session Mode writes nothing. The encrypted "
        "vault is opt-in and uses a passphrase that never leaves this device. There are no "
        "accounts, telemetry, network calls or AI.",
        fg=palette.muted,
        bg=palette.bg,
        wraplength=720,
    ).pack(fill="x")

    # --------------------------------------------------------------- theme
    card, inner = _card(app, page)
    _lbl(app, inner, "Appearance and accessibility", font="h3").pack(fill="x")
    row = tk.Frame(inner, bg=palette.surface)
    row.pack(fill="x", pady=(6, 4))
    _lbl(app, row, "Theme:", font="body_bold").pack(side="left")
    for name in THEME_NAMES:
        _btn(
            app, row, THEME_LABELS[name], lambda n=name: app.apply_theme(n),
            key=f"theme_{name}", kind="primary" if app.theme_name == name else "secondary",
        ).pack(side="left", padx=(6, 0))
    row2 = tk.Frame(inner, bg=palette.surface)
    row2.pack(fill="x", pady=(4, 4))
    _lbl(app, row2, "Text size:", font="body_bold").pack(side="left")
    for name, label in FONT_LABELS.items():
        _btn(
            app, row2, label, lambda n=name: app.apply_font_scale(n),
            key=f"font_{name}", kind="primary" if app.font_scale_name == name else "secondary",
        ).pack(side="left", padx=(6, 0))
    row_density = tk.Frame(inner, bg=palette.surface)
    row_density.pack(fill="x", pady=(4, 4))
    _lbl(app, row_density, "Density:", font="body_bold").pack(side="left")
    current_density = getattr(app, "density_name", "default")
    for name, label in DENSITY_LABELS.items():
        _btn(
            app, row_density, str(label),
            lambda n=name: app.apply_density(n) if hasattr(app, "apply_density") else None,
            key=f"density_{name}", kind="primary" if current_density == name else "secondary",
        ).pack(side="left", padx=(6, 0))
    reduced_var = tk.BooleanVar(master=app.root, value=app.reduced_motion)
    app.reduced_motion_var = reduced_var
    tk.Checkbutton(
        inner,
        text="Reduced motion (turn off the subtle transitions and background texture)",
        variable=reduced_var,
        command=lambda: app.set_reduced_motion(bool(reduced_var.get())),
        font=app.fonts["body"],
        fg=palette.ink,
        bg=palette.surface,
        activebackground=palette.surface,
        activeforeground=palette.ink,
        selectcolor=palette.surface_alt,
        anchor="w",
        justify="left",
        wraplength=620,
        highlightthickness=1,
        highlightbackground=palette.surface,
        highlightcolor=palette.focus,
    ).pack(fill="x", pady=(6, 0))

    # ------------------------------------------------------- privacy mode
    card, inner = _card(app, page)
    _lbl(app, inner, "Privacy mode and local storage", font="h3").pack(fill="x")
    mode_text = app.privacy_mode_summary()
    mode_label = _lbl(app, inner, mode_text, font="body_bold", fg=palette.accent_dark)
    mode_label.pack(fill="x", pady=(4, 6))
    app.settings_mode_label = mode_label
    note = _lbl(
        app,
        inner,
        "Ephemeral Session Mode is the default: zero disk writes. The optional Encrypted Vault "
        "stores sessions, DSM prep entries, context and the safety plan in one local encrypted "
        "file (PBKDF2-HMAC-SHA256 key derivation plus an HMAC-SHA256 authenticated stream). "
        "It is never sent off this device. A forgotten passphrase cannot be recovered.",
        font="small",
        fg=palette.muted,
        wraplength=640,
    )
    note.pack(fill="x", pady=(0, 8))

    pass_row = tk.Frame(inner, bg=palette.surface)
    pass_row.pack(fill="x", pady=(0, 6))
    _lbl(app, pass_row, "Vault passphrase (8+ characters):", font="small", fg=palette.muted).pack(side="left")
    if not hasattr(app, "vault_passphrase_var"):
        app.vault_passphrase_var = tk.StringVar(master=app.root, value="")
    pass_entry = tk.Entry(
        pass_row,
        textvariable=app.vault_passphrase_var,
        show="•",
        width=24,
        font=app.fonts["body"],
        bg=palette.surface_alt,
        fg=palette.ink,
        insertbackground=palette.ink,
        relief="flat",
        highlightthickness=2,
        highlightbackground=palette.border,
        highlightcolor=palette.focus,
    )
    pass_entry.pack(side="left", padx=(6, 0))
    app.vault_pass_entry = pass_entry

    actions = tk.Frame(inner, bg=palette.surface)
    actions.pack(fill="x")
    _btn(app, actions, "Use Ephemeral mode", app.switch_to_ephemeral, key="mode_ephemeral").pack(side="left")
    _btn(app, actions, "Create encrypted vault", app.create_vault_click, key="vault_create", kind="primary").pack(side="left", padx=(6, 0))
    _btn(app, actions, "Unlock vault", app.unlock_vault_click, key="vault_unlock").pack(side="left", padx=(6, 0))
    _btn(app, actions, "Lock vault", app.lock_vault, key="vault_lock").pack(side="left", padx=(6, 0))
    _btn(app, actions, "Wipe vault", app.wipe_vault, key="vault_wipe").pack(side="left", padx=(6, 0))
    tk.Label(inner, textvariable=app.vault_status_text, font=app.fonts["small_bold"], fg=palette.accent_dark, bg=palette.surface, anchor="w", justify="left").pack(fill="x", pady=(8, 0))

    # ----------------------------------------------------- local PDF link
    card, inner = _card(app, page)
    _lbl(app, inner, "Local DSM-5-TR PDF link (optional)", font="h3").pack(fill="x")
    _lbl(
        app,
        inner,
        "Link your own local copy of the DSM-5-TR PDF for page references. The app does not "
        "ship, copy, or upload any PDF. The PDF and local index stay on this device and are "
        "excluded from version control.",
        font="small",
        fg=palette.muted,
        wraplength=640,
    ).pack(fill="x", pady=(2, 6))
    pdf_row = tk.Frame(inner, bg=palette.surface)
    pdf_row.pack(fill="x")
    if not hasattr(app, "pdf_path_var"):
        app.pdf_path_var = tk.StringVar(master=app.root, value=str(app.pdf_index.get("pdf_path") or ""))
    tk.Entry(
        pdf_row,
        textvariable=app.pdf_path_var,
        font=app.fonts["body"],
        bg=palette.surface_alt,
        fg=palette.ink,
        insertbackground=palette.ink,
        relief="flat",
        highlightthickness=2,
        highlightbackground=palette.border,
        highlightcolor=palette.focus,
    ).pack(side="left", fill="x", expand=True)
    _btn(app, pdf_row, "Save local PDF link", app.save_pdf_link_click, key="pdf_link").pack(side="left", padx=(6, 0))
    _btn(app, pdf_row, "Clear link", app.clear_pdf_link_click, key="pdf_clear").pack(side="left", padx=(6, 0))
    tk.Label(inner, textvariable=app.pdf_status_text, font=app.fonts["small_bold"], fg=palette.accent_dark, bg=palette.surface, anchor="w", justify="left").pack(fill="x", pady=(8, 0))

    actions2 = tk.Frame(page, bg=palette.bg)
    actions2.pack(fill="x")
    _btn(app, actions2, "Back to overview", app.show_home, key="settings_back_home", kind="ghost").pack(side="left")
