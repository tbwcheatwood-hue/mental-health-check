"""End-to-end desktop flows for Mental Health Check.

These tests build the real Tk application and drive its real widgets.  They
check integrated behavior only; scoring combinations and individual widget
states are covered by the unit and focused UI tests.
"""

from __future__ import annotations

import sys
import tkinter as tk
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mental_health_check.instruments import get_instrument  # noqa: E402
from mental_health_check.screening import score_answers  # noqa: E402
from mental_health_check.ui import App, create_app  # noqa: E402

PHQ_5_ABOVE = (
    "Depression screen (PHQ-2): 5/6. At or above the follow-up threshold. "
    "Consider discussing this result with a healthcare professional for "
    "further assessment."
)
PHQ_3_ABOVE = (
    "Depression screen (PHQ-2): 3/6. At or above the follow-up threshold. "
    "Consider discussing this result with a healthcare professional for "
    "further assessment."
)
PHQ_2_BELOW = (
    "Depression screen (PHQ-2): 2/6. Below the follow-up threshold. "
    "This result doesn’t rule out a problem. If symptoms persist, worry you, "
    "or interfere with daily life, consider talking to a healthcare "
    "professional."
)
GAD_2_BELOW = (
    "Anxiety screen (GAD-2): 2/6. Below the follow-up threshold. "
    "This result doesn’t rule out a problem. If symptoms persist, worry you, "
    "or interfere with daily life, consider talking to a healthcare "
    "professional."
)
GAD_1_BELOW = (
    "Anxiety screen (GAD-2): 1/6. Below the follow-up threshold. "
    "This result doesn’t rule out a problem. If symptoms persist, worry you, "
    "or interfere with daily life, consider talking to a healthcare "
    "professional."
)
GAD_3_ABOVE = (
    "Anxiety screen (GAD-2): 3/6. At or above the follow-up threshold. "
    "Consider discussing this result with a healthcare professional for "
    "further assessment."
)

URGENT_PHRASES = (
    "Urgent help",
    "Do not wait for a score.",
    "Neither questionnaire assesses immediate safety.",
    "United States",
    "Call or text 988",
    "For crisis support.",
    "Call 911",
    "For immediate physical danger.",
    "These are U.S. numbers.",
    "Outside the United States, contact your local emergency or crisis service.",
)


class IntegratedDesktopFlowTests(unittest.TestCase):
    def setUp(self) -> None:
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk cannot connect to a display: {exc}")
        self.root.withdraw()
        self.app: App = create_app(self.root)
        self.root.update()

    def tearDown(self) -> None:
        try:
            self.root.update_idletasks()
            self.root.update()
        except tk.TclError:
            pass
        if getattr(self, "app", None) is not None and not self.app.closed:
            self.app.close()

    # ------------------------------------------------------------- helpers
    def click(self, key: str) -> None:
        self.app.buttons[key].invoke()
        self.root.update()

    def choose(self, question_number: int, value: int) -> None:
        for radio, option in self.app.option_buttons[question_number]:
            if option.value == value:
                radio.invoke()
                self.root.update()
                self.assertEqual(self.app.question_vars[question_number].get(), value)
                self.assertIn("●", str(radio.cget("text")))
                return
        self.fail(f"No radio option {value} for question {question_number}")

    def texts(self, widget: tk.Misc | None = None) -> list[str]:
        widget = self.app.shell if widget is None else widget
        found: list[str] = []
        for child in widget.winfo_children():
            text = ""
            if isinstance(child, tk.Label):
                text = str(child.cget("text"))
                variable = str(child.cget("textvariable"))
                if variable:
                    text = str(child.getvar(variable))
            elif isinstance(child, (tk.Button, tk.Radiobutton)):
                text = str(child.cget("text"))
            if text:
                found.append(text)
            found.extend(self.texts(child))
        return found

    def joined(self, widget: tk.Misc | None = None) -> str:
        return "\n".join(self.texts(widget))

    def open_result(self, instrument_id: str, first: int, second: int) -> None:
        self.click(f"start_{instrument_id}")
        self.assertEqual(self.app.screen, "question")
        self.choose(1, first)
        self.choose(2, second)
        self.assertEqual(str(self.app.buttons["submit"].cget("state")), "normal")
        self.click("submit")
        self.assertEqual(self.app.screen, "result")

    def assert_home_clean(self) -> None:
        self.assertEqual(self.app.screen, "home")
        self.assertIsNone(self.app.session.current_instrument_id)
        self.assertIsNone(self.app.session.instrument)
        self.assertEqual(self.app.session.answers, {})
        self.assertIsNone(self.app.session.result)
        self.assertEqual(self.app.result_text.get(), "")
        self.assertEqual(self.app.copy_preview_text.get(), "")
        self.assertEqual(self.app.copy_status_text.get(), "")
        self.assertEqual(self.app.question_vars, {})
        self.assertEqual(
            set(self.app.buttons), {"reset", "start_phq2", "start_gad2"}
        )
        self.assertIsNone(self.app.source_panel)
        self.assertIsNone(self.app.calculation_panel)
        self.assertIsNone(self.app.copy_panel)

    # --------------------------------------------------------------- tests
    def test_branding_privacy_and_not_a_diagnosis_are_visible(self) -> None:
        self.assertEqual(self.root.title(), "Mental Health Check")
        self.assertEqual(self.app.screen, "home")
        texts = self.texts()
        joined = "\n".join(texts)

        self.assertIn("PRIVATE  ·  OFFLINE  ·  ADULTS 18+", texts)
        self.assertIn("Your answers stay private", texts)
        self.assertIn(
            "They stay in memory on this device only. Nothing is sent or saved.", joined
        )
        self.assertIn("No account, no tracking, no AI.", joined)
        self.assertIn("not a diagnosis", joined.lower())
        self.assertIn("Screening aid only. Not a diagnosis.", joined)
        self.assertIn(
            "Pre-release · requires review by a qualified clinician before public release.",
            joined,
        )

    def test_full_phq2_above_flow_then_separate_gad2_below_flow(self) -> None:
        # Start PHQ-2 and confirm it opens empty, with scoring still locked.
        self.click("start_phq2")
        self.assertEqual(self.app.screen, "question")
        self.assertEqual(self.app.session.current_instrument_id, "phq2")
        self.assertEqual(self.app.session.answers, {1: None, 2: None})
        self.assertIsNone(self.app.session.result)
        self.assertEqual(self.app.question_vars[1].get(), -1)
        self.assertEqual(self.app.question_vars[2].get(), -1)
        self.assertEqual(str(self.app.buttons["submit"].cget("state")), "disabled")

        self.choose(1, 2)
        self.assertEqual(str(self.app.buttons["submit"].cget("state")), "disabled")
        self.choose(2, 3)
        self.assertIsNone(self.app.session.result)
        self.click("submit")

        self.assertEqual(self.app.screen, "result")
        self.assertEqual(self.app.session.result.score, 5)
        self.assertEqual(self.app.session.result.answers, (2, 3))
        self.assertTrue(self.app.session.result.at_or_above_threshold)
        self.assertEqual(self.app.result_text.get(), PHQ_5_ABOVE)
        self.assertEqual(self.app.result_text.get(), self.app.session.result.copy_text)
        self.assertIsNotNone(self.app.result_card)
        self.assertIsNotNone(self.app.result_label)

        # Choose another screen: prior answers and result are gone.
        self.click("home")
        self.assert_home_clean()

        self.click("start_gad2")
        self.assertEqual(self.app.screen, "question")
        self.assertEqual(self.app.session.current_instrument_id, "gad2")
        self.assertEqual(self.app.session.answers, {1: None, 2: None})
        self.assertIsNone(self.app.session.result)
        self.assertEqual(self.app.question_vars[1].get(), -1)
        self.assertEqual(self.app.question_vars[2].get(), -1)
        self.assertEqual(self.app.result_text.get(), "")
        self.assertEqual(str(self.app.buttons["submit"].cget("state")), "disabled")
        self.assertNotIn("PHQ", self.joined(self.app.main))
        self.assertNotIn("Depression", self.joined(self.app.main))

        self.choose(1, 0)
        self.choose(2, 1)
        self.click("submit")

        self.assertEqual(self.app.screen, "result")
        self.assertEqual(self.app.session.result.score, 1)
        self.assertEqual(self.app.session.result.answers, (0, 1))
        self.assertFalse(self.app.session.result.at_or_above_threshold)
        self.assertEqual(self.app.result_text.get(), GAD_1_BELOW)
        self.assertNotIn("PHQ", self.app.result_text.get())
        self.assertNotIn("Depression", self.app.result_text.get())
        self.assertNotIn("5/6", self.app.result_text.get())

    def test_reverse_order_gad2_below_then_phq2_above(self) -> None:
        self.click("start_gad2")
        self.assertEqual(self.app.session.answers, {1: None, 2: None})
        self.choose(1, 1)
        self.choose(2, 1)
        self.click("submit")
        self.assertEqual(self.app.session.result.score, 2)
        self.assertFalse(self.app.session.result.at_or_above_threshold)
        self.assertEqual(self.app.result_text.get(), GAD_2_BELOW)

        self.click("home")
        self.assert_home_clean()

        self.click("start_phq2")
        self.assertEqual(self.app.session.answers, {1: None, 2: None})
        self.assertIsNone(self.app.session.result)
        self.choose(1, 1)
        self.choose(2, 2)
        self.click("submit")
        self.assertEqual(self.app.session.result.score, 3)
        self.assertTrue(self.app.session.result.at_or_above_threshold)
        self.assertEqual(self.app.result_text.get(), PHQ_3_ABOVE)
        self.assertNotIn("GAD", self.app.result_text.get())
        self.assertNotIn("Anxiety", self.app.result_text.get())

    def test_threshold_boundary_two_below_and_three_above_through_ui(self) -> None:
        cases = (
            ("phq2", 2, 0, 2, False, PHQ_2_BELOW),
            ("phq2", 2, 1, 3, True, PHQ_3_ABOVE),
            ("gad2", 2, 0, 2, False, GAD_2_BELOW),
            ("gad2", 2, 1, 3, True, GAD_3_ABOVE),
        )
        for instrument_id, first, second, score, above, expected in cases:
            with self.subTest(
                instrument=instrument_id, answers=(first, second), score=score
            ):
                if self.app.screen != "home":
                    self.click("home")
                self.open_result(instrument_id, first, second)
                result = self.app.session.result
                self.assertEqual(result.score, score)
                self.assertEqual(result.at_or_above_threshold, above)
                self.assertEqual(self.app.result_text.get(), expected)
                self.assertEqual(
                    self.app.result_text.get(), score_answers(instrument_id, (first, second)).result_text
                )
                if above:
                    self.assertIn("At or above the follow-up threshold.", expected)
                    self.assertNotIn("Below the follow-up threshold.", expected)
                else:
                    self.assertIn("Below the follow-up threshold.", expected)
                    self.assertNotIn("At or above the follow-up threshold.", expected)
                self.assertNotIn("%", self.app.result_text.get())

    def test_urgent_help_panel_is_visible_on_every_screen_and_panel(self) -> None:
        try:
            self.root.deiconify()
            self.root.update_idletasks()
            self.root.update()

            def assert_visible(label: str) -> None:
                frame = self.app.urgent_help_frame
                self.assertIsNotNone(frame, label)
                self.assertTrue(frame.winfo_exists(), label)
                self.assertTrue(frame.winfo_ismapped(), label)
                self.assertTrue(frame.winfo_viewable(), label)
                self.assertGreater(frame.winfo_width(), 200, label)
                self.assertGreater(frame.winfo_height(), 200, label)
                shown = "\n".join(
                    str(item.cget("text")) for item in self.app.urgent_help_labels
                )
                for phrase in URGENT_PHRASES:
                    self.assertIn(phrase, shown, f"{label}: {phrase}")

            assert_visible("home")
            self.click("start_phq2")
            assert_visible("question empty")
            self.choose(1, 0)
            self.choose(2, 0)
            assert_visible("question answered")
            self.click("submit")
            assert_visible("result below threshold")
            self.click("copy_preview")
            self.click("calculation")
            self.click("source")
            self.assertIsNotNone(self.app.copy_panel)
            self.assertIsNotNone(self.app.calculation_panel)
            self.assertIsNotNone(self.app.source_panel)
            assert_visible("result with copy, calculation, and source panels open")
            self.click("retake")
            assert_visible("question after retake")
            self.choose(1, 3)
            self.choose(2, 3)
            self.click("submit")
            assert_visible("result at or above threshold")
            self.click("reset")
            assert_visible("home after reset")
        finally:
            self.root.withdraw()
            self.root.update()

    def test_calculation_and_source_panels_show_breakdown_and_reuse_terms(self) -> None:
        for instrument_id, first, second in (("phq2", 1, 3), ("gad2", 2, 1)):
            with self.subTest(instrument=instrument_id):
                if self.app.screen != "home":
                    self.click("home")
                self.open_result(instrument_id, first, second)
                result = self.app.session.result
                instrument = get_instrument(instrument_id)
                self.assertEqual(result.instrument, instrument)
                self.assertNotIn("%", self.app.result_text.get())

                self.click("calculation")
                self.assertIsNotNone(self.app.calculation_panel)
                calculation_text = self.joined(self.app.calculation_panel)
                for line in result.calculation_lines:
                    self.assertIn(line, calculation_text)
                self.assertIn(
                    f"Total = {first} + {second} = {first + second} out of 6.",
                    calculation_text,
                )
                self.assertIn(instrument.questions[0].text, calculation_text)
                self.assertIn(instrument.questions[1].text, calculation_text)
                self.assertIn("Each answer scores 0 to 3.", calculation_text)
                self.assertIn(
                    "A score of 3 or higher is at or above the follow-up threshold",
                    calculation_text,
                )
                self.assertIn("This is a screening result, not a diagnosis.", self.joined())
                lower = calculation_text.lower()
                for forbidden in ("percent", "mild", "moderate", "severe", "diagnosis of"):
                    self.assertNotIn(forbidden, lower)

                self.click("source")
                self.assertIsNotNone(self.app.source_panel)
                source_text = self.joined(self.app.source_panel)
                for value in (
                    instrument.source.form_citation,
                    instrument.source.form_url,
                    instrument.source.validation_citation,
                    instrument.source.validation_url,
                    instrument.source.attribution,
                    instrument.source.reuse_terms,
                    instrument.source.reuse_terms_source,
                    instrument.source.scoring_note,
                    instrument.source.wording_note,
                ):
                    self.assertIn(value, source_text)
                for label in ("Version:", "Attribution:", "Reuse terms:", "Scoring:"):
                    self.assertIn(label, source_text)
                self.assertIn("No permission required to reproduce", source_text)

                # Both panels stay inline while the persistent help panel remains.
                self.assertEqual(self.app.screen, "result")
                self.assertEqual(self.app.result_text.get(), result.result_text)
                self.assertIsNotNone(self.app.urgent_help_frame)
                self.assertTrue(self.app.urgent_help_frame.winfo_exists())

    def test_copy_requires_confirmation_and_copies_preview_exactly(self) -> None:
        try:
            original_clipboard = self.root.clipboard_get()
        except tk.TclError:
            original_clipboard = None

        try:
            self.root.clipboard_clear()
            self.root.clipboard_append("sentinel-from-user")
            self.root.update()

            self.open_result("phq2", 2, 1)
            result = self.app.session.result
            self.assertEqual(result.score, 3)
            self.assertEqual(self.app.result_text.get(), PHQ_3_ABOVE)
            # Showing the result and opening the preview must not copy anything.
            self.assertEqual(self.root.clipboard_get(), "sentinel-from-user")

            self.click("copy_preview")
            self.assertIsNotNone(self.app.copy_panel)
            self.assertEqual(self.app.copy_preview_text.get(), result.copy_text)
            self.assertEqual(self.app.copy_preview_text.get(), PHQ_3_ABOVE)
            self.assertEqual(self.root.clipboard_get(), "sentinel-from-user")
            self.assertIn("This is exactly what will be copied:", self.joined(self.app.copy_panel))

            self.click("copy_confirm")
            self.assertEqual(self.root.clipboard_get(), result.copy_text)
            self.assertEqual(self.root.clipboard_get(), self.app.copy_preview_text.get())
            self.assertEqual(self.app.copy_status_text.get(), "Copied to clipboard.")
            self.assertEqual(self.app.screen, "result")

            self.click("copy_cancel")
            self.assertIsNone(self.app.copy_panel)
            self.assertEqual(self.app.copy_preview_text.get(), "")
            self.assertEqual(self.root.clipboard_get(), result.copy_text)
        finally:
            try:
                self.root.clipboard_clear()
                if original_clipboard:
                    self.root.clipboard_append(original_clipboard)
                self.root.update()
            except tk.TclError:
                pass

    def test_reset_and_window_close_clear_all_answers_and_ui_state(self) -> None:
        # Reset from a result with all transient panels open.
        self.open_result("gad2", 3, 2)
        self.click("copy_preview")
        self.click("calculation")
        self.click("source")
        self.assertIsNotNone(self.app.copy_panel)
        self.assertIsNotNone(self.app.calculation_panel)
        self.assertIsNotNone(self.app.source_panel)
        self.assertEqual(self.app.session.result.score, 5)

        self.click("reset")
        self.assert_home_clean()

        # The window manager close protocol is wired to the same full cleanup.
        self.open_result("phq2", 2, 2)
        self.click("copy_preview")
        self.click("calculation")
        self.click("source")
        self.assertEqual(self.app.session.answers, {1: 2, 2: 2})
        self.assertTrue(self.app.copy_preview_text.get())
        self.assertIsNotNone(self.app.source_panel)

        handler = self.root.protocol("WM_DELETE_WINDOW")
        self.assertTrue(handler, "WM_DELETE_WINDOW handler was not registered")
        self.root.tk.call(handler)

        self.assertTrue(self.app.closed)
        self.assertEqual(self.app.screen, "home")
        self.assertIsNone(self.app.session.current_instrument_id)
        self.assertEqual(self.app.session.answers, {})
        self.assertIsNone(self.app.session.result)
        self.assertEqual(self.app.result_text.get(), "")
        self.assertEqual(self.app.copy_preview_text.get(), "")
        self.assertEqual(self.app.copy_status_text.get(), "")
        with self.assertRaises(tk.TclError):
            self.root.winfo_exists()
        # Idempotent and safe after the root is gone.
        self.app.close()


class VisualOverhaulFlowTests(unittest.TestCase):
    """Contract tests for the tokenized theme, density, toasts and ICD copy."""

    def setUp(self) -> None:
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk cannot connect to a display: {exc}")
        self.root.withdraw()
        self.app: App = create_app(self.root)
        self.root.update()

    def tearDown(self) -> None:
        try:
            self.root.update_idletasks()
            self.root.update()
        except tk.TclError:
            pass
        if getattr(self, "app", None) is not None and not self.app.closed:
            self.app.close()

    # ------------------------------------------------------------- helpers
    @staticmethod
    def _luminance(color: str) -> float:
        value = color.lstrip("#")
        channels = [int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        linear = [
            c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
            for c in channels
        ]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    def _contrast(self, first: str, second: str) -> float:
        light, dark = sorted(
            (self._luminance(first), self._luminance(second)), reverse=True
        )
        return (light + 0.05) / (dark + 0.05)

    def _shell_texts(self) -> list[str]:
        texts: list[str] = []

        def collect(widget: tk.Misc) -> None:
            for child in widget.winfo_children():
                if isinstance(child, tk.Label):
                    try:
                        value = str(child.cget("text"))
                    except tk.TclError:
                        value = ""
                    if value:
                        texts.append(value)
                collect(child)

        collect(self.app.shell)
        for window in self.root.winfo_children():
            if isinstance(window, tk.Toplevel) and window.winfo_exists():
                collect(window)
        return texts

    # --------------------------------------------------------------- tests
    def test_public_facade_theme_tokens_and_accessibility_contrast(self) -> None:
        import re

        import mental_health_check.ui as ui
        from mental_health_check.ui import icons, theme

        for name in (
            "APP_NAME",
            "BRAND_OVERLINE",
            "URGENT_HELP_TEXT",
            "App",
            "create_app",
            "source_display_lines",
            "PALETTES",
            "THEME_NAMES",
            "THEME_LABELS",
            "FONT_SCALES",
            "FONT_LABELS",
            "DENSITY_SCALES",
            "DENSITY_LABELS",
            "SPACING",
            "RADII",
            "get_palette",
        ):
            self.assertTrue(hasattr(ui, name), f"missing public facade symbol {name}")
        self.assertEqual(set(ui.THEME_NAMES), {"light", "dark", "high_contrast"})
        self.assertEqual(ui.THEME_LABELS["dark"], "Obsidian Calm")
        self.assertEqual(ui.THEME_LABELS["light"], "Warm Paper")
        self.assertIn("high", ui.THEME_LABELS["high_contrast"].lower())
        self.assertEqual(set(ui.FONT_SCALES), {"small", "normal", "large"})
        self.assertEqual(set(ui.DENSITY_SCALES), {"compact", "default", "large"})
        self.assertTrue(callable(theme.get_palette))
        self.assertTrue(callable(getattr(icons, "draw_icon", None)))

        color_tokens = (
            "canvas", "rail", "surface", "surface_hover", "modal", "border",
            "border_strong", "specular_top", "text_primary", "text_secondary",
            "text_muted", "accent", "accent_tint", "warn", "crisis",
        )
        non_color_tokens = ("spacing", "radii", "fonts", "reduced_motion", "density")
        hex_pattern = re.compile(r"^#[0-9A-Fa-f]{6}$")
        for theme_name in ui.THEME_NAMES:
            palette = ui.get_palette(theme_name)
            with self.subTest(theme=theme_name):
                self.assertEqual(palette.name, theme_name)
                for token in color_tokens + non_color_tokens:
                    self.assertTrue(
                        hasattr(palette, token), f"{theme_name} missing token {token}"
                    )
                for token in color_tokens:
                    value = str(getattr(palette, token))
                    if token == "specular_top":
                        self.assertTrue(
                            hex_pattern.match(value)
                            or value.lower().startswith("rgba(")
                            or value.lower().startswith("#"),
                            f"{theme_name}.{token} must be a color: {value!r}",
                        )
                    else:
                        self.assertRegex(value, hex_pattern, f"{theme_name}.{token}")
                self.assertGreaterEqual(
                    self._contrast(palette.text_primary, palette.surface), 4.5,
                    f"{theme_name}: primary text contrast",
                )
                self.assertGreaterEqual(
                    self._contrast(palette.text_secondary, palette.surface), 4.5,
                    f"{theme_name}: secondary text contrast",
                )
                self.assertGreaterEqual(
                    self._contrast(palette.on_accent, palette.accent), 4.5,
                    f"{theme_name}: accent button contrast",
                )
                # Legacy palette attributes remain available for existing callers.
                for legacy in (
                    "bg", "ink", "muted", "surface_alt", "accent_dark",
                    "accent_hover", "accent_soft", "focus", "alert", "alert_bg",
                ):
                    self.assertTrue(hasattr(palette, legacy), f"missing legacy token {legacy}")
                if theme_name == "high_contrast":
                    self.assertGreaterEqual(
                        self._contrast(palette.text_primary, palette.canvas), 7.0,
                        "high contrast primary text on canvas must be AAA",
                    )
                    self.assertGreaterEqual(
                        self._contrast(palette.text_primary, palette.surface), 7.0,
                        "high contrast primary text on surface must be AAA",
                    )

    def test_default_is_obsidian_calm_and_all_three_themes_switch_live(self) -> None:
        import mental_health_check.ui as ui

        app = self.app
        self.assertEqual(app.theme_name, "dark")
        self.assertEqual(ui.THEME_LABELS[app.theme_name], "Obsidian Calm")
        self.assertEqual(app.palette.name, "dark")

        for theme_name in ("light", "high_contrast", "dark"):
            with self.subTest(theme=theme_name):
                app.apply_theme(theme_name)
                self.root.update()
                palette = app.palette
                self.assertEqual(app.theme_name, theme_name)
                self.assertEqual(palette.name, theme_name)
                self.assertTrue(app.shell.winfo_exists())
                shell_bg = str(app.shell.cget("bg")).lower()
                self.assertIn(shell_bg, {palette.canvas.lower(), palette.bg.lower()})
                self.assertIn("start_phq2", app.buttons)
                start = app.buttons["start_phq2"]
                self.assertEqual(str(start.cget("bg")).lower(), palette.accent.lower())
                self.assertEqual(
                    str(start.cget("fg")).lower(), palette.on_accent.lower()
                )
                # Navigation and the page canvas are rebuilt for the new tokens.
                self.assertTrue(app.nav_buttons)
                page = app.main.winfo_children()[0]
                page_bg = str(page.cget("bg")).lower()
                self.assertIn(page_bg, {palette.canvas.lower(), palette.bg.lower()})

    def test_density_font_scaling_reduced_motion_and_viewport_geometry(self) -> None:
        import mental_health_check.ui as ui
        from mental_health_check.ui import theme

        app = self.app
        self.assertTrue(callable(getattr(app, "apply_density", None)))
        for density in ("compact", "default", "large"):
            with self.subTest(density=density):
                app.apply_density(density)
                self.root.update()
                current = getattr(app, "density_name", None)
                if current is None:
                    current = getattr(app, "density", None)
                self.assertEqual(current, density)
        app.apply_density("default")
        self.root.update()

        def font_signature() -> tuple[str, ...]:
            values = []
            for value in app.fonts.values():
                try:
                    values.append(str(value.cget("size")))
                except (AttributeError, tk.TclError):
                    values.append(str(value))
            return tuple(values)

        app.apply_font_scale("normal")
        self.root.update()
        normal_sig = font_signature()
        app.apply_font_scale("large")
        self.root.update()
        self.assertEqual(app.font_scale_name, "large")
        large_sig = font_signature()
        self.assertNotEqual(large_sig, normal_sig)
        self.assertEqual(
            str(app.buttons["start_phq2"].cget("font")) != "",
            True,
        )
        app.apply_font_scale("small")
        self.root.update()
        self.assertEqual(app.font_scale_name, "small")
        self.assertNotEqual(font_signature(), large_sig)
        app.apply_font_scale("standard")
        self.root.update()
        self.assertIn(app.font_scale_name, {"normal", "standard"})
        app.apply_font_scale("normal")
        self.root.update()

        self.assertTrue(callable(theme.scaled_fonts))
        if hasattr(theme, "TOKENS"):
            self.assertIn("reduced_motion", theme.TOKENS)

        app.set_reduced_motion(True)
        self.assertTrue(app.reduced_motion)
        app.navigate("settings")
        self.root.update()
        app.navigate("home")
        self.root.update()
        app.set_reduced_motion(False)
        self.assertFalse(app.reduced_motion)

        previous_geometry = self.root.geometry()
        try:
            self.root.deiconify()
            for geometry in ("1280x720", "2560x1440", "3840x2160"):
                with self.subTest(geometry=geometry):
                    width, height = (int(part) for part in geometry.split("x"))
                    self.root.geometry(geometry)
                    self.root.update_idletasks()
                    self.root.update()
                    self.assertTrue(app.shell.winfo_exists())
                    self.assertGreater(app.shell.winfo_width(), 200)
                    self.assertGreater(app.shell.winfo_height(), 200)
                    self.assertLessEqual(app.shell.winfo_width(), width + 4)
                    self.assertLessEqual(app.shell.winfo_height(), height + 4)
                    self.assertGreater(app.canvas.winfo_width(), 100)
                    self.assertGreater(app.canvas.winfo_height(), 100)
                    for child in app.main.winfo_children():
                        if isinstance(child, tk.Frame) and child.winfo_ismapped():
                            self.assertGreaterEqual(child.winfo_width(), 0)
                            self.assertGreaterEqual(child.winfo_height(), 0)
        finally:
            self.root.geometry(previous_geometry or "1100x760")
            self.root.withdraw()
            self.root.update()

    def test_floating_toast_auto_dismisses_and_command_palette_shortcut(self) -> None:
        import time

        from mental_health_check.ui.widgets import controls

        show_toast = getattr(controls, "show_toast", None)
        self.assertTrue(callable(show_toast), "controls.show_toast is required")
        message = "Visual toast confirmation"
        show_toast(self.app, message, duration_ms=140)
        self.root.update()
        found = any(message in text for text in self._shell_texts())
        widgets = getattr(self.app, "toast_widgets", None)
        if isinstance(widgets, dict):
            found = found or bool(widgets)
        elif isinstance(widgets, (list, tuple, set)):
            found = found or bool(widgets)
        self.assertTrue(found, "toast did not render in the floating overlay")

        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline:
            self.root.update()
            still_visible = any(message in text for text in self._shell_texts())
            widgets = getattr(self.app, "toast_widgets", None)
            if not still_visible:
                break
            time.sleep(0.03)
        self.assertFalse(
            any(message in text for text in self._shell_texts()),
            "toast did not auto-dismiss",
        )

        # Palette shortcut and Escape close contract remain intact.
        self.assertTrue(self.root.bind("<Control-k>"))
        self.app.open_command_palette()
        self.root.update()
        self.assertIsNotNone(self.app.palette_window)
        self.assertTrue(self.app.palette_window.bind("<Escape>"))
        self.app._close_palette_window()
        self.root.update()

    def test_view_theme_switching_does_not_leak_traces_or_callbacks(self) -> None:
        from mental_health_check.ui.widgets import controls

        app = self.app
        app.navigate("screeners")
        self.root.update()
        app.screener_query = "sleep"
        app.navigate("workbench")
        self.root.update()
        app.navigate("settings")
        self.root.update()
        for theme_name in ("light", "high_contrast", "dark"):
            app.apply_theme(theme_name)
            self.root.update()

        traces = self.root.tk.call(
            "trace", "info", "variable", app.screener_search_var._name
        )
        self.assertEqual(len(traces) if traces else 0, 1)

        app.open_command_palette()
        self.root.update()
        self.assertIsNotNone(app.palette_window)
        app._close_palette_window()
        self.root.update()
        self.assertIsNone(app.palette_window)
        toplevels = [
            child
            for child in self.root.winfo_children()
            if isinstance(child, tk.Toplevel)
        ]
        self.assertEqual(toplevels, [])

        controls.show_toast(app, "leak check", duration_ms=5000)
        self.root.update()
        app.clear_toasts()
        self.assertEqual(app._toast_after_ids, [])
        self.assertEqual(app.toast_widgets, [])

        variable = tk.IntVar(master=self.root, value=0)
        slider = controls.make_stepped_slider(self.root, app, variable)
        self.root.update_idletasks()
        self.assertTrue(
            self.root.tk.call("trace", "info", "variable", variable._name)
        )
        slider.destroy()
        self.root.update()
        self.assertFalse(
            self.root.tk.call("trace", "info", "variable", variable._name)
        )

    def test_escape_pauses_question_and_selected_radio_repaints(self) -> None:
        app = self.app
        app.start_screen("phq2")
        self.root.update()
        selected_style: list[str] = []
        unselected_style: list[str] = []
        app.select_answer(1, 1)
        self.root.update()
        for radio, option in app.option_buttons[1]:
            if option.value == 1:
                selected_style.append(str(radio.cget("bg")))
            else:
                unselected_style.append(str(radio.cget("bg")))
        self.assertTrue(selected_style and unselected_style)
        self.assertNotEqual(selected_style[0], unselected_style[0])

        self.assertEqual(app._on_escape_key(), "break")
        self.root.update()
        self.assertEqual(app.screen, "home")
        self.assertEqual(app.session.answers, {})

        app.start_screen("phq2")
        app.toggle_focus_mode()
        self.root.update()
        self.assertEqual(app._on_escape_key(), "break")
        self.root.update()
        self.assertEqual(app.screen, "screeners")

    def test_copyable_icd10_code_writes_clipboard_and_shows_feedback(self) -> None:
        app = self.app
        app.navigate("workbench")
        self.root.update()
        app.open_disorder("adhd")
        self.root.update()
        self.assertIsNotNone(app.dsm_code_label)
        code_text = str(app.dsm_code_label.cget("text"))
        code = code_text.replace("ICD-10-CM", "").strip().split()[0]
        self.assertRegex(code, r"^[A-Z]\d{2}(\.\d+)?$")
        self.root.clipboard_clear()
        self.root.clipboard_append("sentinel")
        self.root.update()

        copied = False
        for method_name in (
            "copy_dsm_code",
            "copy_icd_code",
            "copy_dsm_icd_code",
            "copy_code",
        ):
            method = getattr(app, method_name, None)
            if callable(method):
                method()
                copied = True
                break
        if not copied:
            candidates = [
                key
                for key in app.buttons
                if "copy" in key.lower() and ("code" in key.lower() or "icd" in key.lower())
            ]
            if candidates:
                app.buttons[candidates[0]].invoke()
                copied = True
        if not copied:
            bindings = app.dsm_code_label.bind("<Button-1>")
            if bindings:
                copied = True
        self.assertTrue(copied, "no copy action for the ICD-10-CM code pill")
        self.root.update()
        self.assertIn(code, self.root.clipboard_get())
        feedback = " ".join(self._shell_texts()).lower()
        status = ""
        for attr in ("toast_text", "context_status_text"):
            value = getattr(app, attr, None)
            if value is not None:
                try:
                    status += " " + str(value.get())
                except tk.TclError:
                    pass
        self.assertIn("copied", feedback + " " + status.lower())




class LocalAISettingsFlowTests(unittest.TestCase):
    def setUp(self) -> None:
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk cannot connect to a display: {exc}")
        self.root.withdraw()
        self.app: App = create_app(self.root)
        self.root.update()

    def tearDown(self) -> None:
        if getattr(self, "app", None) is not None and not self.app.closed:
            self.app.close()

    def labels(self) -> str:
        found: list[str] = []

        def walk(widget: tk.Misc) -> None:
            for child in widget.winfo_children():
                if isinstance(child, (tk.Label, tk.Button, tk.Checkbutton, tk.Radiobutton)):
                    try:
                        found.append(str(child.cget("text")))
                        if isinstance(child, tk.Label):
                            variable = str(child.cget("textvariable"))
                            if variable:
                                found.append(str(child.getvar(variable)))
                    except tk.TclError:
                        pass
                walk(child)

        walk(self.app.shell)
        return "\n".join(found)

    def test_local_ai_settings_default_off_and_live_validation(self) -> None:
        app = self.app
        self.assertFalse(app.ai_settings["enabled"])
        app.navigate("settings")
        self.root.update()
        joined = self.labels()
        for phrase in (
            "Local AI Clinician Summary",
            "Local-Only \u2022 Zero Cloud",
            "Enable Local AI Synthesis",
            "Allow private LAN / Tailscale IPs",
            "Detect Models",
            "Test Connection",
        ):
            self.assertIn(phrase, joined)
        self.assertIn("LOCAL AI OFF", app.ai_endpoint_status_text.get())

        # Public endpoints are blocked live, even after enabling Local AI.
        app.ai_enabled_var.set(True)
        app.set_ai_enabled(True)
        self.root.update()
        app.set_ai_base_url("http://8.8.8.8:1234/v1")
        self.assertIn("BLOCKED", app.ai_endpoint_status_text.get())
        app.ai_base_url_var.set("http://localhost:1234/v1")
        app.on_ai_base_url_changed()
        self.assertIn("Local endpoint allowed", app.ai_endpoint_status_text.get())

        # Private LAN is rejected until the explicit toggle is on.
        app.set_ai_base_url("http://192.168.1.25:1234/v1")
        self.assertIn("BLOCKED", app.ai_endpoint_status_text.get())
        app.set_ai_allow_private_lan(True)
        self.root.update()
        self.assertTrue(app.ai_settings["allow_private_lan"])
        self.assertIn("Local endpoint allowed", app.ai_endpoint_status_text.get())
        app.set_ai_allow_private_lan(False)
        self.assertIn("BLOCKED", app.ai_endpoint_status_text.get())

        # Backend preset updates default base URL and clears stale models.
        app.set_ai_model("old-model")
        app.buttons["ai_backend_ollama"].invoke()
        self.root.update()
        self.assertEqual(app.ai_settings["backend"], "ollama")
        self.assertEqual(app.ai_settings["base_url"], "http://localhost:11434")
        self.assertEqual(app.ai_model_var.get(), "")
        app.buttons["ai_backend_lm_studio"].invoke()
        self.root.update()
        self.assertEqual(app.ai_settings["backend"], "lm_studio")
        self.assertEqual(app.ai_settings["base_url"], "http://localhost:1234/v1")

        # Temperature and timeout controls stay in the documented bounds.
        app.buttons["ai_temp_2"].invoke()
        self.root.update()
        self.assertEqual(app.ai_settings["temperature"], 0.2)
        app.set_ai_timeout("999")
        self.assertEqual(app.ai_settings["timeout"], 180)
        app.set_ai_timeout("1")
        self.assertEqual(app.ai_settings["timeout"], 30)
        app.ai_model_var.set("local-model")
        app.set_ai_model("local-model")
        self.assertEqual(app.ai_settings["model"], "local-model")

        # Disabling clears cached drafts and returns to deterministic mode.
        app.ai_draft = {"badge": "LOCAL AI DRAFT"}
        app.set_ai_enabled(False)
        self.root.update()
        self.assertFalse(app.ai_settings["enabled"])
        self.assertIsNone(app.ai_draft)
        self.assertEqual(app.export_mode, "deterministic")


if __name__ == "__main__":
    unittest.main()
