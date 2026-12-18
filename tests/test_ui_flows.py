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


if __name__ == "__main__":
    unittest.main()
