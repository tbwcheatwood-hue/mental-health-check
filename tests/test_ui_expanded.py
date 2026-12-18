"""Focused Tk tests for the expanded screener hub, escalation, and safety UI."""

from __future__ import annotations

import sys
import tkinter as tk
import unittest
from pathlib import Path
from types import SimpleNamespace

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mental_health_check.instruments import get_instrument  # noqa: E402
from mental_health_check.ui import App, create_app  # noqa: E402


def descendants(widget: tk.Misc) -> list[tk.Misc]:
    found: list[tk.Misc] = []
    for child in widget.winfo_children():
        found.append(child)
        found.extend(descendants(child))
    return found


class ExpandedUiTests(unittest.TestCase):
    def setUp(self) -> None:
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk cannot connect to a display: {exc}")
        self.root.withdraw()
        self.app: App = create_app(self.root)
        self.root.update()

    def tearDown(self) -> None:
        app = getattr(self, "app", None)
        if app is not None and not app.closed:
            app.close()

    def click(self, key: str) -> None:
        self.app.buttons[key].invoke()
        self.root.update()

    def choose(self, question: int, value: int) -> None:
        for radio, option in self.app.option_buttons[question]:
            if option.value == value:
                radio.invoke()
                self.root.update()
                return
        self.fail(f"Option {value} not found for question {question}")

    def clear_crisis(self) -> None:
        app = self.app
        if "acknowledge_crisis" in app.extra_buttons:
            app.acknowledge_crisis()
            self.root.update()
        app.crisis_reasons = ()
        app.crisis_acknowledged = False
        app._update_crisis_banner()
        app.reset()
        self.root.update()

    def test_screeners_hub_categories_and_search(self) -> None:
        self.app.navigate("screeners")
        self.root.update()
        self.assertEqual(self.app.screen, "screeners")
        self.assertIn("start_phq2", self.app.buttons)
        self.assertIn("start_gad2", self.app.buttons)
        self.assertNotIn("start_phq9", self.app.buttons)

        self.click("category_depression")
        self.assertIn("start_phq9", self.app.buttons)
        self.assertIn("start_cesd", self.app.buttons)
        self.assertNotIn("start_audit", self.app.buttons)

        self.app.screener_search_var.set("alcohol")
        self.root.update()
        self.assertIn("start_audit", self.app.buttons)
        self.assertIn("start_audit_c", self.app.buttons)
        self.assertNotIn("start_phq9", self.app.buttons)

        self.app.screener_search_var.set("sleep")
        self.root.update()
        self.assertIn("start_phq9", self.app.buttons)
        self.assertNotIn("start_audit", self.app.buttons)

        self.app.screener_search_var.set("")
        self.root.update()
        self.click("category_all")
        self.assertIn("start_phq2", self.app.buttons)
        self.assertIn("start_audit", self.app.buttons)

    def test_brief_to_full_escalation_prefills_and_stays_editable(self) -> None:
        self.click("start_phq2")
        self.choose(1, 2)
        self.choose(2, 1)
        self.click("submit")
        self.assertEqual(self.app.screen, "result")
        self.assertIn("escalate_phq9", self.app.buttons)
        self.click("escalate_phq9")
        self.assertEqual(self.app.screen, "question")
        self.assertEqual(self.app.session.current_instrument_id, "phq9")
        self.assertEqual(self.app.session.answers[1], 2)
        self.assertEqual(self.app.session.answers[2], 1)
        self.assertIsNone(self.app.session.answers[3])
        self.assertEqual(self.app.prefilled_questions, {1, 2})
        self.assertEqual(self.app.question_vars[1].get(), 2)
        self.assertEqual(self.app.question_vars[2].get(), 1)
        self.assertEqual(str(self.app.buttons["submit"].cget("state")), "disabled")
        # Pre-filled answers remain editable.
        self.choose(1, 3)
        self.assertEqual(self.app.session.answers[1], 3)

    def test_branching_gate_skips_and_reveals_downstream_items(self) -> None:
        self.app.start_screen("pc_ptsd5")
        self.root.update()
        self.assertEqual(set(self.app.option_buttons), {1})
        self.choose(1, 0)
        self.assertEqual(set(self.app.option_buttons), {1})
        self.assertEqual(str(self.app.buttons["submit"].cget("state")), "normal")
        self.click("submit")
        self.assertEqual(self.app.screen, "result")
        result = self.app.session.result
        self.assertEqual(result.score, 0)
        self.assertEqual(result.skipped_items, (2, 3, 4, 5, 6))

        self.click("retake")
        self.choose(1, 1)
        self.assertEqual(set(self.app.option_buttons), {1, 2, 3, 4, 5, 6})
        self.assertEqual(str(self.app.buttons["submit"].cget("state")), "disabled")

    def test_des2_uses_stepped_percentage_scale(self) -> None:
        self.app.start_screen("des2")
        self.root.update()
        self.assertEqual(self.app.option_buttons[1], [])
        scales = [w for w in descendants(self.app.main) if isinstance(w, tk.Scale)]
        self.assertTrue(scales)
        self.assertEqual(str(scales[0].cget("takefocus")), "1")
        self.assertIs(self.app.first_question_focus_widget, scales[0])
        self.assertEqual(int(float(scales[0].cget("from"))), 0)
        self.assertEqual(int(float(scales[0].cget("to"))), 100)
        self.assertEqual(int(float(scales[0].cget("resolution"))), 10)
        for number in range(1, 29):
            self.app.select_answer(number, 30)
        self.root.update()
        self.assertEqual(self.app.question_vars[1].get(), 30)
        self.click("submit")
        result = self.app.session.result
        self.assertEqual(result.score, 30)
        self.assertTrue(result.at_or_above_threshold)

    def test_crisis_banner_triggers_for_every_safety_instrument(self) -> None:
        cases = [
            ("phq9", 9),
            ("qids_sr16", 12),
            ("epds", 10),
            ("asq", 1),
            ("asq", 5),
            ("cssrs", 1),
            ("dsm_level1", 11),
        ]
        for instrument_id, trigger_item in cases:
            with self.subTest(instrument=instrument_id, item=trigger_item):
                self.clear_crisis()
                instrument = get_instrument(instrument_id)
                self.app.start_screen(instrument_id)
                self.root.update()
                answers = {
                    q.number: instrument.question_options(q)[0].value
                    for q in instrument.questions
                }
                if instrument_id == "cssrs":
                    answers = {n: 0 for n in range(1, 7)}
                options = instrument.question_options(
                    instrument.question_by_number(trigger_item)
                )
                answers[trigger_item] = next(
                    (o.value for o in options if o.value > 0), 1
                )
                for number, value in answers.items():
                    self.app.select_answer(number, value)
                self.root.update()
                self.click("submit")
                self.assertEqual(self.app.screen, "result")
                result = self.app.session.result
                self.assertIn(trigger_item, result.crisis_triggers)
                self.assertTrue(self.app.crisis_reasons)
                self.assertIsNotNone(self.app.crisis_banner_frame)
                self.assertTrue(self.app.crisis_banner_frame.winfo_exists())

    def test_branching_gate_clears_stale_downstream_answers(self) -> None:
        self.app.start_screen("pc_ptsd5")
        self.root.update()
        self.choose(1, 1)
        self.assertEqual(set(self.app.option_buttons), {1, 2, 3, 4, 5, 6})
        self.choose(2, 1)
        self.assertEqual(self.app.session.answers[2], 1)
        # Changing the gate to stop must clear downstream answers, not hide them.
        self.choose(1, 0)
        self.root.update()
        self.assertEqual(set(self.app.option_buttons), {1})
        self.assertIsNone(self.app.session.answers[2])
        self.assertEqual(self.app.session.answers[1], 0)
        # Re-opening the gate must not resurrect the old downstream answer.
        self.choose(1, 1)
        self.root.update()
        self.assertEqual(set(self.app.option_buttons), {1, 2, 3, 4, 5, 6})
        self.assertIsNone(self.app.session.answers[2])

    def test_focus_mode_handles_branching_skip_and_des_options(self) -> None:
        app = self.app
        app.start_screen("pc_ptsd5")
        self.root.update()
        app.toggle_focus_mode()
        self.root.update()
        self.assertTrue(app.focus_mode)
        self.assertEqual(sorted(app.option_buttons), [1])
        # Gate "No" stops the screen; Enter submits without walking skipped items.
        result = app._on_focus_key(SimpleNamespace(char="1", keysym="1"))
        self.assertEqual(result, "break")
        self.assertEqual(app.session.answers[1], 0)
        self.assertEqual(sorted(app.option_buttons), [1])
        app._on_focus_key(SimpleNamespace(char="", keysym="Return"))
        self.root.update()
        self.assertEqual(app.screen, "result")
        self.assertIsNotNone(app.session.result)
        self.assertEqual(app.session.result.score, 0)
        self.assertEqual(app.session.result.skipped_items, (2, 3, 4, 5, 6))

        # Gate "Yes" in focus mode walks all active questions.
        app.start_screen("pc_ptsd5")
        self.root.update()
        app.toggle_focus_mode()
        self.root.update()
        app._on_focus_key(SimpleNamespace(char="2", keysym="2"))
        self.assertEqual(app.session.answers[1], 1)
        app._on_focus_key(SimpleNamespace(char="", keysym="Return"))
        self.root.update()
        self.assertEqual(app.focus_index, 1)
        self.assertEqual(sorted(app.option_buttons), [2])

        # DES-II has 11 options; focus digit keys map to positions, not raw values.
        app.start_screen("des2")
        self.root.update()
        app.toggle_focus_mode()
        self.root.update()
        self.assertEqual(len(app.option_buttons[1]), 11)
        app._on_focus_key(SimpleNamespace(char="3", keysym="3"))
        self.assertEqual(app.focus_mode, True)
        self.assertEqual(app.session.answers[1], 20)
        app._on_focus_key(SimpleNamespace(char="", keysym="Down"))
        self.assertEqual(app.session.answers[1], 30)
        app._on_focus_key(SimpleNamespace(char="0", keysym="0"))
        self.assertEqual(app.session.answers[1], 90)
        app._on_focus_key(SimpleNamespace(char="", keysym="Down"))
        self.assertEqual(app.session.answers[1], 100)
        app.pause_focus()
        self.root.update()
        self.assertEqual(app.screen, "screeners")

    def test_screener_search_rebuilds_live_entry_not_stale_widget(self) -> None:
        self.app.navigate("screeners")
        self.root.update()
        self.app.screener_search_var.set("sleep")
        self.root.update()
        self.assertEqual(self.app.screener_query, "sleep")
        entry = self.app.screener_search_entry
        self.assertIsNotNone(entry)
        self.assertTrue(entry.winfo_exists())
        self.assertEqual(entry.get(), "sleep")
        self.app.screener_search_var.set("alcohol")
        self.root.update()
        self.assertEqual(self.app.screener_query, "alcohol")
        self.assertIn("start_audit", self.app.buttons)
        self.assertNotIn("start_phq9", self.app.buttons)
        self.assertTrue(self.app.screener_search_entry.winfo_exists())
        self.assertEqual(self.app.screener_search_entry.get(), "alcohol")

    def test_results_show_subscales_and_export_includes_new_screeners(self) -> None:
        self.app.start_screen("dass21")
        self.root.update()
        for number in range(1, 22):
            self.app.select_answer(number, 3)
        self.root.update()
        self.click("submit")
        result = self.app.session.result
        self.assertEqual(result.score, 126)
        self.assertEqual(len(result.subscale_scores), 3)
        texts = [
            str(widget.cget("text"))
            for widget in descendants(self.app.main)
            if isinstance(widget, tk.Label)
        ]
        joined = " ".join(texts)
        self.assertIn("Subscales", joined)
        self.assertIn("Depression", joined)
        self.assertIn("Anxiety", joined)
        self.assertIn("Stress", joined)

        report = self.app.build_report()
        self.assertTrue(report["screeners"])
        latest = report["screeners"][-1]
        self.assertEqual(latest["instrument_id"], "dass21")
        self.assertEqual(len(latest["subscales"]), 3)
        self.assertTrue(latest["calculation_lines"])


if __name__ == "__main__":
    unittest.main()
