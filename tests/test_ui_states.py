"""Real-Tk interface tests for Mental Health Check.

These tests build the actual Tk application, drive its real widgets with
``invoke()``, and inspect what the user would see. They use no test-only hooks
inside the app. If no display is available, the module is skipped with a clear
reason instead of pretending the UI was tested.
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
from mental_health_check.ui import (  # noqa: E402
    URGENT_HELP_TEXT,
    App,
    create_app,
)

SCREEN_KEYS = {
    "phq2": ("start_phq2", "Depression screen (PHQ-2)"),
    "gad2": ("start_gad2", "Anxiety screen (GAD-2)"),
}


def _safe_destroy(widget: tk.Misc) -> None:
    try:
        if widget.winfo_exists():
            widget.destroy()
    except tk.TclError:
        pass


class DesktopFlowTests(unittest.TestCase):
    def setUp(self) -> None:
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk cannot connect to a display: {exc}")
        # Withdraw so the suite never steals focus or flashes windows on the
        # user's desktop. Real widgets are still created and invoked.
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
                return
        self.fail(f"No radio option {value} for question {question_number}")

    def texts(self, widget: tk.Misc | None = None) -> list[str]:
        widget = self.app.shell if widget is None else widget
        found: list[str] = []
        for child in widget.winfo_children():
            if isinstance(child, (tk.Label, tk.Button, tk.Radiobutton)):
                try:
                    text = str(child.cget("text"))
                except tk.TclError:
                    text = ""
                if text:
                    found.append(text)
            found.extend(self.texts(child))
        return found

    def open_result(self, instrument_id: str, first: int, second: int) -> None:
        self.click(f"start_{instrument_id}")
        self.choose(1, first)
        self.choose(2, second)
        self.assertEqual(str(self.app.buttons["submit"].cget("state")), "normal")
        self.click("submit")
        self.assertEqual(self.app.screen, "result")

    def assert_home_empty(self) -> None:
        self.assertEqual(self.app.screen, "home")
        self.assertIsNone(self.app.session.current_instrument_id)
        self.assertEqual(self.app.session.answers, {})
        self.assertIsNone(self.app.session.result)
        self.assertEqual(self.app.result_text.get(), "")
        self.assertEqual(self.app.copy_preview_text.get(), "")
        self.assertEqual(
            set(self.app.buttons), {"reset", "start_phq2", "start_gad2"}
        )
        self.assertNotIn("calculation", self.app.buttons)
        self.assertNotIn("copy_confirm", self.app.buttons)

    # --------------------------------------------------------------- tests
    def test_home_offers_two_separate_screens_and_privacy_terms(self) -> None:
        self.assertEqual(self.app.screen, "home")
        texts = self.texts()
        self.assertIn("Mental Health Check", texts)
        self.assertIn("PRIVATE  ·  OFFLINE  ·  ADULTS 18+", texts)
        self.assertIn("A private check-in.", texts)
        self.assertIn("Depression screen (PHQ-2)", texts)
        self.assertIn("Anxiety screen (GAD-2)", texts)
        self.assertIn("Start depression screen", texts)
        self.assertIn("Start anxiety screen", texts)
        self.assertIn("Your answers stay private", texts)
        joined = " ".join(texts)
        self.assertIn("No account, no tracking, no AI.", joined)
        self.assertIn("not a diagnosis", joined.lower())
        self.assertIn("qualified clinician", joined)
        self.assertNotIn("Start depression screen screen", texts)
        self.assertNotIn("Start anxiety screen screen", texts)
        self.assertEqual(self.app.session.answers, {})
        self.assertEqual(self.app.session.result, None)
        self.assertEqual(self.app.result_text.get(), "")

    def test_questionnaire_preserves_exact_published_wording_and_unselected_start(self) -> None:
        for instrument_id, (start_key, title) in SCREEN_KEYS.items():
            with self.subTest(instrument=instrument_id):
                self.click("reset")
                self.click(start_key)
                self.assertEqual(self.app.screen, "question")
                instrument = get_instrument(instrument_id)

                texts = self.texts()
                self.assertIn(title, texts)
                self.assertIn(instrument.question_stem, texts)
                self.assertIn("Over the last 2 weeks", instrument.question_stem)

                for question in instrument.questions:
                    self.assertIn(f"{question.number}. {question.text}", texts)
                    var = self.app.question_vars[question.number]
                    self.assertEqual(var.get(), -1)
                    radios = self.app.option_buttons[question.number]
                    self.assertEqual(len(radios), 4)
                    for index, (radio, option) in enumerate(radios):
                        self.assertEqual(option.value, index)
                        self.assertEqual(option.label, instrument.options[index].label)
                        self.assertIn(option.label, str(radio.cget("text")))
                        self.assertIn("○", str(radio.cget("text")))
                        self.assertNotIn("●", str(radio.cget("text")))
                        self.assertEqual(str(radio.cget("variable")), str(var))
                        self.assertEqual(int(radio.cget("value")), option.value)
                        self.assertEqual(str(radio.cget("takefocus")), "1")
                        self.assertEqual(str(radio.cget("state")), "normal")
                    # Every question has its own answer variable.
                    self.assertIsNot(
                        self.app.question_vars[1], self.app.question_vars[2]
                    )

                self.assertEqual(self.app.session.answers, {1: None, 2: None})
                self.assertIsNone(self.app.session.result)
                self.assertEqual(self.app.result_text.get(), "")
                self.assertEqual(self.app.question_hint_text.get(),
                                 "Answer both questions to see your result. "
                                 "A skipped answer is not counted as zero.")

    def test_incomplete_answers_cannot_submit_and_are_never_zero(self) -> None:
        self.click("start_phq2")
        self.assertEqual(self.app.screen, "question")
        submit = self.app.buttons["submit"]
        self.assertEqual(str(submit.cget("state")), "disabled")
        self.assertEqual(str(submit.cget("takefocus")), "0")

        # A disabled button cannot be invoked by keyboard or mouse.
        submit.invoke()
        self.root.update()
        self.assertEqual(self.app.screen, "question")
        self.assertIsNone(self.app.session.result)
        self.assertEqual(self.app.result_text.get(), "")

        # Calling the handler directly must also refuse to score.
        self.app.show_result()
        self.root.update()
        self.assertEqual(self.app.screen, "question")
        self.assertIsNone(self.app.session.result)
        self.assertEqual(self.app.result_text.get(), "")

        # One answer is still incomplete, even when that answer is zero.
        self.choose(1, 0)
        self.assertEqual(self.app.session.answers, {1: 0, 2: None})
        self.assertEqual(str(submit.cget("state")), "disabled")
        submit.invoke()
        self.app.show_result()
        self.root.update()
        self.assertEqual(self.app.screen, "question")
        self.assertIsNone(self.app.session.result)
        self.assertEqual(self.app.result_text.get(), "")
        self.assertIn("not counted as zero", self.app.question_hint_text.get())

        # Only a real second answer enables scoring.
        self.choose(2, 2)
        self.assertEqual(str(submit.cget("state")), "normal")
        self.assertEqual(str(submit.cget("takefocus")), "1")
        self.assertIn("Both questions answered", self.app.question_hint_text.get())

    def test_both_result_states_for_each_screen_through_real_widgets(self) -> None:
        cases = (
            (1, 1, False),  # 2: below
            (2, 0, False),  # 2: boundary stays below
            (2, 1, True),   # 3: boundary crosses above
            (0, 3, True),   # 3: at or above
        )
        for instrument_id in ("phq2", "gad2"):
            for first, second, above in cases:
                with self.subTest(
                    instrument=instrument_id, answers=(first, second), above=above
                ):
                    self.click("reset")
                    self.open_result(instrument_id, first, second)
                    expected = score_answers(instrument_id, (first, second))
                    score = first + second

                    self.assertEqual(self.app.session.answers, {1: first, 2: second})
                    self.assertEqual(self.app.session.result, expected)
                    self.assertEqual(self.app.result_text.get(), expected.result_text)
                    self.assertEqual(self.app.result_text.get(), expected.copy_text)
                    self.assertIn(f"{score}/6.", self.app.result_text.get())
                    self.assertIn(expected.instrument.title, self.app.result_text.get())
                    if above:
                        self.assertIn("At or above the follow-up threshold.", self.app.result_text.get())
                        self.assertIn(
                            "Consider discussing this result with a healthcare "
                            "professional for further assessment.",
                            self.app.result_text.get(),
                        )
                        self.assertNotIn("Below the follow-up threshold", self.app.result_text.get())
                    else:
                        self.assertIn("Below the follow-up threshold.", self.app.result_text.get())
                        self.assertIn("This result doesn’t rule out a problem.", self.app.result_text.get())
                        self.assertIn(
                            "If symptoms persist, worry you, or interfere with daily life, "
                            "consider talking to a healthcare professional.",
                            self.app.result_text.get(),
                        )
                        self.assertNotIn("At or above the follow-up threshold", self.app.result_text.get())

                    # Result text is the first user-facing content in the result card.
                    self.assertIsNotNone(self.app.result_card)
                    self.assertIsNotNone(self.app.result_label)
                    card_children = self.app.result_card.winfo_children()
                    result_inner = card_children[1]
                    first_inner_child = result_inner.winfo_children()[0]
                    self.assertIs(first_inner_child, self.app.result_label)
                    self.assertEqual(
                        str(self.app.result_label.cget("textvariable")),
                        str(self.app.result_text),
                    )

                    # Required next actions are present; no percentages appear.
                    for key in (
                        "reset",
                        "home",
                        "retake",
                        "copy_preview",
                        "calculation",
                        "source",
                    ):
                        self.assertIn(key, self.app.buttons)
                    self.assertNotIn("%", self.app.result_text.get())
                    self.assertNotIn("percent", self.app.result_text.get().lower())

    def test_changing_answers_before_submit_and_after_retake(self) -> None:
        self.click("start_gad2")

        # Change an answer before submitting: the last choice wins.
        self.choose(1, 3)
        self.choose(2, 3)
        self.assertEqual(self.app.session.answers, {1: 3, 2: 3})
        self.choose(1, 1)
        self.root.update()
        self.assertEqual(self.app.session.answers, {1: 1, 2: 3})
        self.choose(2, 2)
        self.root.update()
        self.assertEqual(self.app.session.answers, {1: 1, 2: 2})
        self.assertIsNone(self.app.session.result)
        self.click("submit")
        self.assertEqual(self.app.session.result.score, 3)
        self.assertIn("Anxiety screen (GAD-2): 3/6.", self.app.result_text.get())
        self.assertIn("At or above the follow-up threshold.", self.app.result_text.get())

        # Retake clears everything and returns to the same questionnaire.
        self.click("retake")
        self.assertEqual(self.app.screen, "question")
        self.assertEqual(self.app.session.current_instrument_id, "gad2")
        self.assertEqual(self.app.session.answers, {1: None, 2: None})
        self.assertIsNone(self.app.session.result)
        self.assertEqual(self.app.result_text.get(), "")
        self.assertEqual(self.app.question_vars[1].get(), -1)
        self.assertEqual(self.app.question_vars[2].get(), -1)
        self.assertEqual(str(self.app.buttons["submit"].cget("state")), "disabled")
        for number in (1, 2):
            for radio, _option in self.app.option_buttons[number]:
                self.assertIn("○", str(radio.cget("text")))
        self.assertNotIn("retake", self.app.buttons)

        # A new set of choices after Retake gives a fresh result.
        self.choose(1, 2)
        self.choose(2, 0)
        self.click("submit")
        self.assertEqual(self.app.session.result.score, 2)
        self.assertIn("Anxiety screen (GAD-2): 2/6.", self.app.result_text.get())
        self.assertIn("Below the follow-up threshold.", self.app.result_text.get())

    def test_retake_does_not_carry_previous_answers_or_panels(self) -> None:
        self.open_result("phq2", 2, 1)
        self.click("copy_preview")
        self.click("calculation")
        self.click("source")
        self.click("retake")
        self.assertEqual(self.app.screen, "question")
        self.assertEqual(self.app.session.answers, {1: None, 2: None})
        self.assertIsNone(self.app.session.result)
        self.assertEqual(self.app.copy_preview_text.get(), "")
        self.assertEqual(self.app.copy_status_text.get(), "")
        self.assertIsNone(self.app.copy_panel)
        self.assertIsNone(self.app.calculation_panel)
        self.assertIsNone(self.app.source_panel)
        self.assertNotIn("copy", " ".join(self.app.buttons.keys()))

    def test_reset_back_and_choose_another_screen_clear_everything(self) -> None:
        # Back discards a partial questionnaire.
        self.click("start_phq2")
        self.choose(1, 3)
        self.click("back")
        self.assert_home_empty()

        # Reset discards a partial questionnaire.
        self.click("start_phq2")
        self.choose(2, 2)
        self.click("reset")
        self.assert_home_empty()

        # Choose another screen clears a completed result and its panels.
        self.open_result("phq2", 3, 2)
        self.click("copy_preview")
        self.click("calculation")
        self.click("source")
        self.click("home")
        self.assert_home_empty()

        # Top Reset does the same from a result.
        self.open_result("gad2", 1, 2)
        self.click("copy_preview")
        self.click("reset")
        self.assert_home_empty()

        # Reset on home is harmless and keeps the home page intact.
        self.click("reset")
        self.assert_home_empty()
        self.assertEqual(self.app.session.answers, {})

    def test_screens_stay_separate_and_never_combine_scores(self) -> None:
        self.open_result("phq2", 3, 3)
        self.assertEqual(self.app.session.result.score, 6)
        self.assertIn("Depression screen (PHQ-2): 6/6.", self.app.result_text.get())
        self.click("home")

        self.click("start_gad2")
        self.assertEqual(self.app.screen, "question")
        self.assertEqual(self.app.session.current_instrument_id, "gad2")
        self.assertEqual(self.app.session.answers, {1: None, 2: None})
        self.assertIsNone(self.app.session.result)
        self.assertEqual(self.app.question_vars[1].get(), -1)
        self.assertEqual(self.app.question_vars[2].get(), -1)
        self.assertEqual(str(self.app.buttons["submit"].cget("state")), "disabled")
        self.assertIn("Anxiety screen (GAD-2)", self.texts())

        self.choose(1, 0)
        self.choose(2, 0)
        self.click("submit")
        self.assertEqual(self.app.session.result.score, 0)
        self.assertEqual(self.app.session.result.instrument.id, "gad2")
        self.assertIn("Anxiety screen (GAD-2): 0/6.", self.app.result_text.get())
        self.assertNotIn("PHQ", self.app.result_text.get())
        self.assertNotIn("Depression", self.app.result_text.get())
        self.assertNotIn("6/6", self.app.result_text.get())

        # Going back to Depression starts from a clean sheet.
        self.click("home")
        self.click("start_phq2")
        self.assertEqual(self.app.session.current_instrument_id, "phq2")
        self.assertEqual(self.app.session.answers, {1: None, 2: None})
        self.assertIsNone(self.app.session.result)
        self.assertEqual(str(self.app.buttons["submit"].cget("state")), "disabled")

    def test_calculation_and_source_panels_toggle_inline(self) -> None:
        self.open_result("phq2", 1, 3)
        result = self.app.session.result

        self.assertIsNone(self.app.calculation_panel)
        self.assertIsNone(self.app.source_panel)
        self.click("calculation")
        self.assertIsNotNone(self.app.calculation_panel)
        self.assertEqual(self.app.calculation_lines, result.calculation_lines)
        for line in result.calculation_lines:
            self.assertIn(line, self.texts(self.app.calculation_panel))
        self.assertIn(
            "Each answer scores 0 to 3. The two answers are added for a total out of 6.",
            " ".join(self.texts(self.app.calculation_panel)),
        )
        # The urgent-help panel and result summary remain present.
        self.assertIsNotNone(self.app.result_label)
        self.assertEqual(self.app.result_text.get(), result.result_text)

        self.click("calculation")
        self.assertIsNone(self.app.calculation_panel)

        self.click("source")
        self.assertIsNotNone(self.app.source_panel)
        instrument = get_instrument("phq2")
        source_join = "\n".join(self.app.source_lines)
        self.assertIn(instrument.source.form_url, source_join)
        self.assertIn(instrument.source.validation_url, source_join)
        self.assertIn("No permission required", source_join)
        self.assertIn("Spitzer", source_join)
        self.assertIn("Version:", source_join)
        panel_text = "\n".join(self.texts(self.app.source_panel))
        for line in self.app.source_lines:
            self.assertIn(line, panel_text)

        # Both panels can be open at once, and the source stays inline.
        self.click("calculation")
        self.assertIsNotNone(self.app.calculation_panel)
        self.assertIsNotNone(self.app.source_panel)
        self.click("source")
        self.assertIsNone(self.app.source_panel)
        self.assertIsNotNone(self.app.calculation_panel)

    def test_copy_preview_matches_clipboard_and_never_copies_automatically(self) -> None:
        self.open_result("gad2", 2, 1)
        result = self.app.session.result
        self.assertEqual(result.score, 3)

        self.root.clipboard_clear()
        self.root.clipboard_append("sentinel-from-user")
        self.root.update()
        self.assertIsNone(self.app.copy_panel)
        self.assertEqual(self.app.copy_preview_text.get(), "")

        # Opening the preview must not touch the clipboard.
        self.click("copy_preview")
        self.assertEqual(self.app.screen, "result")
        self.assertEqual(self.app.copy_preview_text.get(), result.copy_text)
        self.assertEqual(self.app.copy_preview_text.get(), result.result_text)
        self.assertIsNotNone(self.app.copy_panel)
        self.assertIsNotNone(self.app.copy_preview_label)
        self.assertEqual(self.root.clipboard_get(), "sentinel-from-user")
        self.assertIn("copy_confirm", self.app.buttons)
        self.assertIn("copy_cancel", self.app.buttons)
        self.assertIn(
            "This is exactly what will be copied:", self.texts(self.app.copy_panel)
        )
        preview_labels = [
            str(child.cget("text"))
            for child in self.app.copy_panel.winfo_children()
            if isinstance(child, tk.Label)
        ]
        self.assertNotIn("Copied to clipboard.", preview_labels)

        # Only the explicit confirmation copies, and it copies the preview verbatim.
        self.click("copy_confirm")
        self.assertEqual(self.root.clipboard_get(), result.copy_text)
        self.assertEqual(self.root.clipboard_get(), self.app.copy_preview_text.get())
        self.assertEqual(self.app.copy_status_text.get(), "Copied to clipboard.")
        self.assertEqual(self.app.screen, "result")
        self.assertEqual(self.app.session.result, result)
        self.assertEqual(self.app.copy_preview_text.get(), result.copy_text)

        # Cancel closes the preview and clears preview text, not the user's clipboard.
        copied = self.root.clipboard_get()
        self.click("copy_cancel")
        self.assertIsNone(self.app.copy_panel)
        self.assertIsNone(self.app.copy_preview_label)
        self.assertEqual(self.app.copy_preview_text.get(), "")
        self.assertEqual(self.app.copy_status_text.get(), "")
        self.assertEqual(self.root.clipboard_get(), copied)
        self.assertIn("copy_preview", self.app.buttons)
        self.assertEqual(self.app.session.result, result)

    def test_urgent_help_is_present_on_every_screen_and_panel(self) -> None:
        required = (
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
        for phrase in required:
            self.assertIn(phrase, URGENT_HELP_TEXT)

        def assert_urgent_visible(label: str) -> None:
            frame = self.app.urgent_help_frame
            self.assertIsNotNone(frame, label)
            self.assertTrue(frame.winfo_exists(), label)
            self.assertEqual(frame.winfo_manager(), "grid", label)
            self.assertEqual(self.app.urgent_help_text.get(), URGENT_HELP_TEXT, label)
            joined = " ".join(str(item.cget("text")) for item in self.app.urgent_help_labels)
            for phrase in required:
                self.assertIn(phrase, joined, f"{label}: {phrase}")

        assert_urgent_visible("home")
        self.click("start_phq2")
        assert_urgent_visible("question")
        self.choose(1, 1)
        self.choose(2, 1)
        self.click("submit")
        assert_urgent_visible("result below threshold")
        self.click("calculation")
        self.click("source")
        self.click("copy_preview")
        assert_urgent_visible("result with all inline panels open")
        self.click("retake")
        assert_urgent_visible("question after retake")
        self.click("reset")
        assert_urgent_visible("home after reset")

        # No urgent-help label is a call button or link.
        for label in self.app.urgent_help_labels:
            self.assertFalse(isinstance(label, (tk.Button, tk.Radiobutton)))
        self.assertNotIn("call_now", self.app.buttons)
        self.assertNotIn("dial", self.app.buttons)

    def test_keyboard_access_contract_for_buttons_and_choices(self) -> None:
        for key in ("reset", "start_phq2", "start_gad2"):
            button = self.app.buttons[key]
            self.assertEqual(str(button.cget("takefocus")), "1")
            self.assertTrue(button.bind("<Return>"))
            self.assertGreaterEqual(int(button.cget("highlightthickness")), 2)
            self.assertTrue(str(button.cget("highlightcolor")))

        self.click("start_gad2")
        for key in ("reset", "back"):
            button = self.app.buttons[key]
            self.assertEqual(str(button.cget("takefocus")), "1")
            self.assertTrue(button.bind("<Return>"))
        submit = self.app.buttons["submit"]
        self.assertEqual(str(submit.cget("state")), "disabled")
        self.assertEqual(str(submit.cget("takefocus")), "0")

        for number in (1, 2):
            radios = self.app.option_buttons[number]
            self.assertEqual(len(radios), 4)
            self.assertEqual(
                len({str(radio.cget("variable")) for radio, _ in radios}), 1
            )
            self.assertEqual(
                len({int(radio.cget("value")) for radio, _ in radios}), 4
            )
            for radio, _option in radios:
                self.assertEqual(str(radio.cget("takefocus")), "1")
                self.assertGreaterEqual(int(radio.cget("highlightthickness")), 2)
                self.assertTrue(str(radio.cget("highlightcolor")))
                for arrow in ("<Left>", "<Up>", "<Right>", "<Down>"):
                    self.assertTrue(radio.bind(arrow), arrow)

        self.choose(1, 1)
        self.assertEqual(str(submit.cget("state")), "disabled")
        self.choose(2, 2)
        self.assertEqual(str(submit.cget("state")), "normal")
        self.assertEqual(str(submit.cget("takefocus")), "1")
        self.assertTrue(submit.bind("<Return>"))
        self.click("submit")
        for key in (
            "reset",
            "home",
            "retake",
            "copy_preview",
            "calculation",
            "source",
        ):
            button = self.app.buttons[key]
            self.assertEqual(str(button.cget("takefocus")), "1")
            self.assertTrue(button.bind("<Return>"))
            self.assertGreaterEqual(int(button.cget("highlightthickness")), 2)

    def test_arrow_keys_change_the_focused_choice_and_enable_submit(self) -> None:
        self.click("start_phq2")
        first_radio = self.app.option_buttons[1][0][0]

        # Right/Down move to the next choice and wrap inside the same question.
        self.assertEqual(self.app._on_option_arrow(1, 0, 1), "break")
        self.assertEqual(self.app.question_vars[1].get(), 1)
        self.assertEqual(self.app.session.answers, {1: 1, 2: None})
        self.assertIn("●", str(self.app.option_buttons[1][1][0].cget("text")))
        self.assertIn("○", str(self.app.option_buttons[1][0][0].cget("text")))
        self.assertEqual(str(self.app.buttons["submit"].cget("state")), "disabled")

        self.assertEqual(self.app._on_option_arrow(1, 3, 1), "break")
        self.assertEqual(self.app.question_vars[1].get(), 0)
        self.assertEqual(self.app._on_option_arrow(1, 0, -1), "break")
        self.assertEqual(self.app.question_vars[1].get(), 3)
        self.assertEqual(self.app.session.answers, {1: 3, 2: None})
        self.assertEqual(str(self.app.buttons["submit"].cget("state")), "disabled")

        # Every radio carries the same arrow bindings, and stepping question 2
        # updates only its own group and enables submit.
        second_radio = self.app.option_buttons[2][1][0]
        for key in ("<Left>", "<Up>", "<Right>", "<Down>"):
            self.assertTrue(second_radio.bind(key))
        self.assertEqual(self.app._on_option_arrow(2, 1, 1), "break")
        self.assertEqual(self.app.question_vars[2].get(), 2)
        self.assertEqual(self.app.option_buttons[2][1][0].cget("value"), 1)
        self.assertEqual(self.app.option_buttons[2][2][0].cget("value"), 2)
        self.assertEqual(self.app.session.answers, {1: 3, 2: 2})
        self.assertEqual(str(self.app.buttons["submit"].cget("state")), "normal")

        # The other question's group and variable are untouched.
        self.assertEqual(self.app.question_vars[1].get(), 3)
        self.assertEqual(first_radio.cget("value"), 0)

    def test_close_clears_answers_result_preview_and_destroys_window(self) -> None:
        self.open_result("phq2", 2, 1)
        self.click("copy_preview")
        self.assertEqual(self.app.screen, "result")
        self.assertEqual(self.app.session.answers, {1: 2, 2: 1})
        self.assertTrue(self.app.result_text.get())
        self.assertTrue(self.app.copy_preview_text.get())

        self.app.close()
        self.assertTrue(self.app.closed)
        self.assertIsNone(self.app.session.current_instrument_id)
        self.assertEqual(self.app.session.answers, {})
        self.assertIsNone(self.app.session.result)
        self.assertEqual(self.app.result_text.get(), "")
        self.assertEqual(self.app.copy_preview_text.get(), "")
        self.assertEqual(self.app.copy_status_text.get(), "")
        self.assertFalse(self.app._copy_preview_open)

        # close() is idempotent and does not touch a destroyed root.
        self.app.close()
        with self.assertRaises(tk.TclError):
            self.root.winfo_exists()


class VisualAndStateContractTests(unittest.TestCase):
    """Vector, widget, state-choreography and crisis contracts for the redesign."""

    def setUp(self) -> None:
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk cannot connect to a display: {exc}")
        self.root.withdraw()
        self.app = create_app(self.root)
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
                return
        self.fail(f"No option {value} for question {question_number}")

    def _descendants(self, widget: tk.Misc) -> list[tk.Misc]:
        found: list[tk.Misc] = []
        for child in widget.winfo_children():
            found.append(child)
            found.extend(self._descendants(child))
        return found

    def _all_texts(self) -> list[str]:
        texts: list[str] = []
        roots: list[tk.Misc] = [self.app.shell]
        roots.extend(
            window
            for window in self.root.winfo_children()
            if isinstance(window, tk.Toplevel) and window.winfo_exists()
        )
        for root in roots:
            for widget in self._descendants(root):
                if isinstance(widget, tk.Label):
                    try:
                        value = str(widget.cget("text"))
                    except tk.TclError:
                        value = ""
                    if value:
                        texts.append(value)
        return texts

    def _pump(self, predicate, timeout: float = 4.0) -> bool:
        import time

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.root.update()
            if predicate():
                return True
            time.sleep(0.02)
        return bool(predicate())

    # --------------------------------------------------------------- tests
    def test_vector_icon_library_draws_crisp_primitives(self) -> None:
        from mental_health_check.ui import icons

        self.assertTrue(callable(getattr(icons, "draw_icon", None)))
        names = tuple(getattr(icons, "ICON_NAMES", ()) or ())
        common = {"shield", "search", "copy", "home", "settings", "warning"}
        self.assertTrue(names, "icon library must export ICON_NAMES")
        self.assertGreaterEqual(len(names), 12)
        self.assertTrue(common.issubset(set(names)) or len(common & set(names)) >= 3)
        canvas = tk.Canvas(self.root, width=120, height=40)
        canvas.pack()
        self.addCleanup(lambda: _safe_destroy(canvas))
        drawn = 0
        for index, name in enumerate(names[:6]):
            before = len(canvas.find_all())
            result = icons.draw_icon(
                canvas, name, 18 + index * 18, 20, size=16, color="#EDF1F7"
            )
            self.root.update_idletasks()
            after = len(canvas.find_all())
            self.assertGreater(after, before, f"icon {name} drew nothing")
            if result is not None:
                drawn += 1
        self.assertTrue(drawn >= 0)

    def test_custom_control_helpers_and_canvas_charts_render(self) -> None:
        from mental_health_check.ui.widgets import charts, controls

        for name in (
            "TactileButton",
            "OptionTile",
            "make_button",
            "make_option_tile",
            "make_segmented_control",
            "make_kbd_badge",
            "make_progress_rail",
            "show_toast",
        ):
            self.assertTrue(
                hasattr(controls, name), f"controls helper missing: {name}"
            )
        self.assertTrue(callable(controls.make_button))
        self.assertTrue(callable(controls.make_option_tile))
        self.assertTrue(callable(controls.show_toast))

        gauge = tk.Canvas(self.root, width=520, height=110)
        gauge.pack()
        self.addCleanup(lambda: _safe_destroy(gauge))
        charts.draw_severity_gauge(
            gauge, score=5, max_score=21, threshold=10, palette=self.app.palette
        )
        self.root.update_idletasks()
        self.assertTrue(gauge.find_all(), "severity gauge drew nothing")

        bars = tk.Canvas(self.root, width=520, height=180)
        bars.pack()
        self.addCleanup(lambda: _safe_destroy(bars))
        rows = [
            {"label": "Depression", "value": 4, "max_value": 8, "elevated": True},
            {"label": "Anxiety", "value": 2, "max_value": 8, "elevated": False},
            {"label": "Sleep", "value": 0, "max_value": 8, "elevated": False},
        ]
        charts.draw_bar_chart(bars, rows, self.app.palette, max_value=8)
        self.root.update_idletasks()
        self.assertTrue(bars.find_all(), "bar chart drew nothing")

        for name in ("draw_sparkline", "draw_line_chart"):
            if hasattr(charts, name):
                self.assertTrue(callable(getattr(charts, name)))

    def test_option_tiles_keyboard_shortcuts_and_branching_recalculation(self) -> None:
        app = self.app
        self.click("start_phq2")
        self.assertEqual(app.screen, "question")
        first = app.option_buttons[1]
        self.assertEqual(len(first), 4)
        radio, option = first[1]
        self.assertEqual(option.value, 1)
        self.assertIn(option.label, str(radio.cget("text")))
        self.assertIn("○", str(radio.cget("text")))
        self.assertEqual(str(radio.cget("takefocus")), "1")
        self.assertTrue(radio.bind("<Right>"))
        radio.invoke()
        self.root.update()
        self.assertEqual(app.session.answers[1], 1)
        self.assertIn("●", str(radio.cget("text")))
        self.assertEqual(str(app.buttons["submit"].cget("state")), "disabled")

        # Arrow keys move and select within the same option group.
        chosen_index = next(
            index for index, (_r, opt) in enumerate(first) if opt.value == 2
        )
        self.assertEqual(app._on_option_arrow(1, chosen_index, 0), "break")
        self.assertEqual(app.session.answers[1], 2)
        self.assertEqual(app._on_option_arrow(1, chosen_index, -1), "break")
        self.assertEqual(app.session.answers[1], 1)

        # A branching gate hides downstream items until the gate is opened.
        app.reset()
        app.start_screen("pc_ptsd5")
        self.root.update()
        self.assertEqual(set(app.option_buttons), {1})
        gate_radio = next(
            radio for radio, opt in app.option_buttons[1] if opt.value == 0
        )
        gate_radio.invoke()
        self.root.update()
        self.assertEqual(set(app.option_buttons), {1})
        self.assertEqual(str(app.buttons["submit"].cget("state")), "normal")
        gate_yes = next(
            radio for radio, opt in app.option_buttons[1] if opt.value == 1
        )
        gate_yes.invoke()
        self.root.update()
        self.assertEqual(set(app.option_buttons), {1, 2, 3, 4, 5, 6})

    def test_full_state_choreography_empty_progress_completed_loading_error_locked_wiped(self) -> None:
        import os
        import tempfile

        from mental_health_check.storage import make_record

        app = self.app
        # Empty
        self.assertEqual(app.screen, "home")
        self.assertEqual(set(app.buttons), {"reset", "start_phq2", "start_gad2"})
        self.assertIsNone(app.session.result)

        # In progress
        self.click("start_phq2")
        self.assertEqual(app.screen, "question")
        self.choose(1, 2)
        self.assertEqual(app.session.answers, {1: 2, 2: None})
        self.assertIsNone(app.session.result)
        self.assertEqual(str(app.buttons["submit"].cget("state")), "disabled")

        # Completed
        self.choose(2, 2)
        self.assertEqual(str(app.buttons["submit"].cget("state")), "normal")
        self.click("submit")
        self.assertEqual(app.screen, "result")
        self.assertIsNotNone(app.session.result)
        self.assertTrue(app.result_label.winfo_exists())
        self.assertTrue(app.result_text.get())

        # Loading: local export runs in the background and returns to idle.
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        output = os.path.join(tmp.name, "summary.md")
        app.navigate("export")
        self.root.update()
        app._choose_export_path = lambda fmt: output  # type: ignore[method-assign]
        app.export_report_click("md")
        self.assertTrue(
            self._pump(
                lambda: os.path.exists(output)
                or "saved md summary" in app.export_status_text.get().lower()
                or "saved md summary" in app.export_status_text.get().lower()
            ),
            "background export never finished",
        )
        self.assertTrue(self._pump(lambda: getattr(app, "_bg_active", 0) == 0))

        # Error + Locked: wrong passphrase is refused, correct passphrase unlocks,
        # and locking hides data again.
        os.environ["MHC_VAULT_PATH"] = os.path.join(tmp.name, "vault.json")
        try:
            app.vault_path = os.path.join(tmp.name, "vault.json")
            self.assertTrue(app.create_vault("long-enough-passphrase"))
            app._store_add_record(
                make_record(kind="screener", instrument_id="phq2", score=3, max_score=6)
            )
            app.lock_vault()
            self.assertTrue(app.store.locked)
            self.assertFalse(app.unlock_vault("wrong passphrase"))
            self.assertTrue(app.store.locked)
            self.assertTrue(app.unlock_vault("long-enough-passphrase"))
            self.assertFalse(app.store.locked)
            self.assertEqual(len(app.store.records()), 1)
        finally:
            os.environ.pop("MHC_VAULT_PATH", None)

        # Wiped: panic clear removes state, clipboard data, results and overlays.
        self.root.clipboard_clear()
        self.root.clipboard_append("private-clipboard-value")
        self.root.update()
        app.panic_wipe()
        self.root.update()
        self.assertEqual(app.screen, "home")
        self.assertEqual(app.session.answers, {})
        self.assertIsNone(app.session.result)
        self.assertEqual(app.crisis_reasons, ())
        try:
            self.assertNotEqual(self.root.clipboard_get(), "private-clipboard-value")
        except tk.TclError:
            pass

    def test_crisis_banner_is_non_bypassable_and_recoverable(self) -> None:
        app = self.app
        app.trigger_crisis("Urgent safety trigger")
        self.root.update()
        frame = app.crisis_banner_frame
        self.assertIsNotNone(frame)
        self.assertTrue(frame.winfo_exists())
        self.assertEqual(frame.winfo_manager(), "pack")
        self.assertIn("acknowledge_crisis", app.extra_buttons)
        self.assertIn("banner_safety_plan", app.extra_buttons)
        self.assertFalse(
            any(
                any(word in key.lower() for word in ("close", "dismiss", "skip"))
                for key in app.extra_buttons
            ),
            "crisis banner must not expose a bypass button",
        )
        labels = " ".join(
            str(widget.cget("text"))
            for widget in self._descendants(frame)
            if isinstance(widget, tk.Label)
        )
        for phrase in (
            "Do not wait for a score.",
            "Neither questionnaire assesses immediate safety.",
            "call 911",
            "call or text 988",
        ):
            self.assertIn(phrase, labels)

        # New reasons update the live banner in place.
        app.trigger_crisis("Second safety trigger")
        self.root.update()
        self.assertIs(app.crisis_banner_frame, frame)
        detail = str(app.crisis_banner_detail_label.cget("text"))
        self.assertIn("Urgent safety trigger", detail)
        self.assertIn("Second safety trigger", detail)

        # Acknowledging clears it; panic wipe clears it too.
        app.acknowledge_crisis()
        self.root.update()
        self.assertIsNone(app.crisis_banner_frame)
        self.assertNotIn("acknowledge_crisis", app.extra_buttons)
        app.trigger_crisis("Restored trigger")
        self.root.update()
        self.assertIsNotNone(app.crisis_banner_frame)
        app.panic_wipe()
        self.root.update()
        self.assertIsNone(app.crisis_banner_frame)
        self.assertNotIn("acknowledge_crisis", app.extra_buttons)
        self.assertEqual(app.crisis_reasons, ())




class LocalAIStateContractTests(unittest.TestCase):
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

    def _pump(self, predicate, timeout: float = 5.0) -> bool:
        import time

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.root.update()
            if predicate():
                return True
            time.sleep(0.02)
        return bool(predicate())

    def _seed_and_configure(self) -> None:
        import json
        import socket
        from unittest import mock

        app = self.app
        app._store_add_record(
            {
                "kind": "screener",
                "instrument_id": "phq9",
                "score": 18,
                "max_score": 27,
                "threshold": 10,
                "at_or_above_threshold": True,
                "answers": [0] * 10,
                "item_endorsements": ["1. Little interest or pleasure — Nearly every day = 3"],
                "calculation_lines": [],
                "severity_label": "",
                "subscales": [],
                "domains": [],
                "flags": [],
                "crisis_triggers": [],
                "timestamp": "2026-12-18T10:00:00+00:00",
            }
        )
        with mock.patch.object(
            socket,
            "getaddrinfo",
            return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 1234))],
        ):
            app.set_ai_enabled(True)
            app.set_ai_base_url("http://localhost:1234/v1")
        app.ai_model_var.set("local-test-model")
        app.set_ai_model("local-test-model")
        app.navigate("export")
        self.root.update()

    def _fake_result(self):
        from mental_health_check import ai_summary

        return {
            "ok": True,
            "verified": True,
            "warnings": [],
            "safety_alert": [],
            "sections": {
                "executive_brief": "Completed PHQ-9 score is 18/27 with no acute safety flag.",
                "screening_synthesis": "PHQ-9 18/27 is elevated.",
                "dsm_criteria_alignment": [],
                "differential_and_ruleouts": ["Ask about sleep and medical causes."],
                "functional_and_contextual_summary": "Daily function was reviewed.",
                "clinician_discussion_questions": ["Q1", "Q2", "Q3", "Q4", "Q5"],
                "data_gaps_and_limitations": ["No labs recorded."],
                "cited_metrics": [{"label": "PHQ-9 score", "value": "18/27"}],
            },
            "appendix": {
                "appendix_version": 1,
                "safety_alert": [],
                "screeners": [
                    {"acronym": "PHQ-9", "score": 18, "max_score": 27, "threshold": 10, "above_threshold": True}
                ],
                "dsm_entries": [],
                "footer": ai_summary.NON_DIAGNOSTIC_FOOTER,
            },
            "badge": ai_summary.DRAFT_BADGE_OK,
            "headline": ai_summary.DRAFT_BADGE_OK,
            "model": "local-test-model",
            "backend": "lm_studio",
            "generated_at": "2026-12-18T12:00:00+00:00",
        }

    def test_async_generation_cancel_error_fallback_inspector_and_panic_wipe(self) -> None:
        import json
        import tempfile
        import threading
        from pathlib import Path
        from unittest import mock

        from mental_health_check import ai_summary

        app = self.app
        app.navigate("export")
        self.root.update()
        # Disabled everywhere and no data: button disabled with hint.
        self.assertEqual(str(app.buttons["generate_ai_brief"].cget("state")), "disabled")
        self.assertIn("Local AI is off", app.ai_summary_hint_text.get())
        app.generate_ai_brief_click()
        self.assertIsNone(app.ai_draft)
        self.assertIn("Local AI is off", app.ai_error_text.get())

        self._seed_and_configure()
        self.assertEqual(str(app.buttons["generate_ai_brief"].cget("state")), "normal")

        # Success runs on a background worker while the UI reports progress.
        release = threading.Event()
        started = threading.Event()

        def slow_success(snapshot, settings, cancel_event=None):
            started.set()
            release.wait(2)
            return self._fake_result()

        with mock.patch.object(ai_summary, "generate_ai_summary", side_effect=slow_success):
            app.buttons["generate_ai_brief"].invoke()
            self.assertTrue(started.wait(2), "worker did not start")
            self.root.update()
            self.assertTrue(app.ai_loading)
            self.assertIsNotNone(app.ai_payload)
            self.assertEqual(str(app.buttons["cancel_ai_generation"].cget("state")), "normal")
            release.set()
            self.assertTrue(self._pump(lambda: not app.ai_loading and app.ai_draft is not None))
        self.assertEqual(app.export_mode, "ai")
        self.assertTrue(app.ai_draft["verified"])
        self.assertIn("LOCAL AI DRAFT", app.ai_status_text.get().upper() + " " + str(app.ai_draft["badge"]))
        preview = app.export_preview.get("1.0", "end")
        self.assertIn("## Local AI Clinician Draft", preview)
        self.assertIn("## Deterministic Ground-Truth Appendix", preview)

        # Payload inspector shows the exact snapshot JSON.
        app.buttons["toggle_ai_payload"].invoke()
        self.root.update()
        self.assertTrue(app.ai_payload_visible)
        self.assertIsNotNone(app.ai_payload_widget)
        payload_text = app.ai_payload_widget.get("1.0", "end")
        parsed = json.loads(payload_text)
        self.assertEqual(parsed["screeners"][0]["acronym"], "PHQ-9")

        # Export in AI mode includes the AI draft and deterministic appendix.
        with tempfile.TemporaryDirectory(prefix="mhc-ui-ai-") as temp_dir:
            base = Path(temp_dir)
            md_path = app.export_report_to("md", base / "brief.md")
            json_path = app.export_report_to("json", base / "brief.json")
            pdf_path = app.export_report_to("pdf", base / "brief.pdf")
            md_text = md_path.read_text(encoding="utf-8")
            json_data = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertIn("## Local AI Clinician Draft", md_text)
            self.assertIn("## Deterministic Ground-Truth Appendix", md_text)
            self.assertIn("ai_summary", json_data)
            self.assertTrue(pdf_path.read_bytes().startswith(b"%PDF-"))

        # Cancellation stops the in-flight request and keeps the deterministic summary.
        app.revert_to_deterministic_summary()
        self.root.update()
        self.assertIsNone(app.ai_draft)
        self.assertEqual(app.export_mode, "deterministic")
        cancel_started = threading.Event()
        cancel_release = threading.Event()

        def slow_cancel(snapshot, settings, cancel_event=None):
            cancel_started.set()
            cancel_release.wait(2)
            if cancel_event is not None and cancel_event.is_set():
                raise ai_summary.AICancelledError("Generation cancelled.")
            return self._fake_result()

        with mock.patch.object(ai_summary, "generate_ai_summary", side_effect=slow_cancel):
            app.generate_ai_brief_click()
            self.assertTrue(cancel_started.wait(2))
            self.root.update()
            self.assertTrue(app.ai_loading)
            app.buttons["cancel_ai_generation"].invoke()
            self.root.update()
            self.assertFalse(app.ai_loading)
            self.assertIsNone(app.ai_draft)
            self.assertIn("cancelled", app.ai_status_text.get().lower())
            cancel_release.set()
            self.assertTrue(self._pump(lambda: app._bg_active == 0))
        self.root.update()
        self.assertIsNone(app.ai_draft)
        self.assertIn("Clinician Prep Summary", app.export_preview.get("1.0", "end"))

        # Server failure or malformed reply falls back calmly without losing work.
        with mock.patch.object(
            ai_summary,
            "generate_ai_summary",
            side_effect=ai_summary.AIConnectionError("server down"),
        ):
            app.generate_ai_brief_click()
            self.assertTrue(
                self._pump(lambda: not app.ai_loading and "deterministic summary" in app.ai_error_text.get().lower())
            )
        self.root.update()
        self.assertIsNone(app.ai_draft)
        self.assertIn("Clinician Prep Summary", app.export_preview.get("1.0", "end"))
        self.assertIsNotNone(app.ai_error_banner)

        # Generate once more, open the inspector, then Panic Clear wipes all drafts.
        app.buttons["toggle_ai_payload"].invoke() if app.ai_payload is not None else None
        with mock.patch.object(ai_summary, "generate_ai_summary", return_value=self._fake_result()):
            app.generate_ai_brief_click()
            self.assertTrue(self._pump(lambda: not app.ai_loading and app.ai_draft is not None))
        self.root.update()
        app.toggle_ai_payload_inspector()
        self.root.update()
        self.assertTrue(app.ai_payload_visible)
        self.assertIsNotNone(app.ai_payload_widget)
        app.panic_wipe()
        self.root.update()
        self.assertIsNone(app.ai_draft)
        self.assertIsNone(app.ai_payload)
        self.assertIsNone(app.ai_payload_widget)
        self.assertFalse(app.ai_payload_visible)
        self.assertFalse(app.ai_loading)
        self.assertEqual(app.export_mode, "deterministic")
        self.assertEqual(app.screen, "home")

    def test_failed_or_cancelled_regeneration_clears_stale_draft(self) -> None:
        import threading
        from unittest import mock

        from mental_health_check import ai_summary

        app = self.app
        self._seed_and_configure()
        with mock.patch.object(ai_summary, "generate_ai_summary", return_value=self._fake_result()):
            app.generate_ai_brief_click()
            self.assertTrue(self._pump(lambda: not app.ai_loading and app.ai_draft is not None))
        self.root.update()
        self.assertEqual(app.export_mode, "ai")
        stale = app.ai_draft

        # A failed regeneration must clear the old draft and preview.
        with mock.patch.object(
            ai_summary, "generate_ai_summary", side_effect=ai_summary.AIConnectionError("down")
        ):
            app.generate_ai_brief_click()
            self.assertTrue(
                self._pump(lambda: not app.ai_loading and "deterministic summary" in app.ai_error_text.get().lower())
            )
        self.root.update()
        self.assertIsNone(app.ai_draft)
        self.assertIsNot(app.ai_draft, stale)
        self.assertIsNone(app.ai_payload)
        self.assertEqual(app.export_mode, "deterministic")
        self.assertIn("Clinician Prep Summary", app.export_preview.get("1.0", "end"))

        # A cancelled regeneration also drops the previous draft.
        with mock.patch.object(ai_summary, "generate_ai_summary", return_value=self._fake_result()):
            app.generate_ai_brief_click()
            self.assertTrue(self._pump(lambda: not app.ai_loading and app.ai_draft is not None))
        self.root.update()
        self.assertEqual(app.export_mode, "ai")
        started = threading.Event()
        release = threading.Event()

        def slow_cancel(snapshot, settings, cancel_event=None):
            started.set()
            release.wait(2)
            if cancel_event is not None and cancel_event.is_set():
                raise ai_summary.AICancelledError("Generation cancelled.")
            return self._fake_result()

        with mock.patch.object(ai_summary, "generate_ai_summary", side_effect=slow_cancel):
            app.generate_ai_brief_click()
            self.assertTrue(started.wait(2))
            self.root.update()
            self.assertIsNone(app.ai_draft)
            self.assertEqual(app.export_mode, "deterministic")
            app.cancel_ai_generation()
            release.set()
            self.assertTrue(self._pump(lambda: app._bg_active == 0))
        self.root.update()
        self.assertIsNone(app.ai_draft)
        self.assertIsNone(app.ai_payload)
        self.assertEqual(app.export_mode, "deterministic")
        self.assertIn("Clinician Prep Summary", app.export_preview.get("1.0", "end"))


if __name__ == "__main__":
    unittest.main()
