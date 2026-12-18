"""Real-Tk tests for the upgraded modular interface and keyboard flows."""

from __future__ import annotations

import os
import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mental_health_check.adaptive import cross_cutting_items  # noqa: E402
from mental_health_check.storage import make_record  # noqa: E402
from mental_health_check.ui import create_app  # noqa: E402
from mental_health_check.ui import layout as ui_layout  # noqa: E402


class UpgradeFlowTests(unittest.TestCase):
    def setUp(self) -> None:
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk cannot connect to a display: {exc}")
        self.root.withdraw()
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        with mock.patch.dict(os.environ, {"MHC_VAULT_PATH": str(self.tmp / "vault.json")}):
            self.app = create_app(self.root)
        self.root.update()

    def tearDown(self) -> None:
        if getattr(self, "app", None) is not None and not self.app.closed:
            self.app.close()

    def _key(self, char: str = "", keysym: str = "") -> str:
        return self.app._on_focus_key(SimpleNamespace(char=char, keysym=keysym))

    def test_focus_mode_keyboard_flow_pause_resume_and_panic(self) -> None:
        app = self.app
        app.start_screen("phq2")
        self.root.update()
        self.assertEqual(app.screen, "question")
        self.assertEqual(sorted(app.option_buttons), [1, 2])

        app.toggle_focus_mode()
        self.root.update()
        self.assertTrue(app.focus_mode)
        self.assertEqual(sorted(app.option_buttons), [1])
        self.assertEqual(app.focus_index, 0)

        # Digit selects, Enter advances (refuses while unanswered).
        self.assertEqual(self._key(keysym="Return"), "break")
        self.assertEqual(app.focus_index, 0)
        self.assertEqual(self._key(char="2", keysym="2"), "break")
        self.assertEqual(app.session.answers[1], 1)
        app.focus_next()
        self.root.update()
        self.assertEqual(app.focus_index, 1)
        self.assertEqual(sorted(app.option_buttons), [2])
        self.assertEqual(app.session.answers[2], None)
        self.assertEqual(self._key(char="3", keysym="3"), "break")
        self.assertEqual(app.session.answers[2], 2)
        self.assertEqual(self._key(keysym="Return"), "break")
        self.root.update()
        self.assertEqual(app.screen, "result")
        self.assertFalse(app.focus_mode)
        self.assertIn("3/6", app.result_text.get())

        # Escape pauses to the screeners view; the partial session can resume.
        app.reset()
        app.start_screen("gad2")
        app.toggle_focus_mode()
        self.root.update()
        self._key(char="1", keysym="1")
        self.assertTrue(app.has_partial_session())
        self.assertEqual(self._key(keysym="Escape"), "break")
        self.root.update()
        self.assertEqual(app.screen, "screeners")
        self.assertFalse(app.focus_mode)
        app.resume_current_screen()
        self.root.update()
        self.assertEqual(app.screen, "question")
        self.assertEqual(app.session.answers[1], 0)
        self.assertEqual(app.session.answers[2], None)

        # Panic wipe clears in-memory state and returns home immediately.
        app.trigger_crisis("test safety reason")
        self.root.update()
        self.assertIn("acknowledge_crisis", app.extra_buttons)
        self.assertEqual(app._on_panic_key(), "break")
        self.root.update()
        self.assertEqual(app.screen, "home")
        self.assertEqual(app.session.answers, {})
        self.assertEqual(app.crisis_reasons, ())
        self.assertFalse(app.focus_mode)
        self.assertNotIn("acknowledge_crisis", app.extra_buttons)
        self.assertEqual(sorted(app.buttons), ["reset", "start_gad2", "start_phq2"])

    def test_sidebar_command_palette_and_vault_wiring(self) -> None:
        app = self.app
        self.assertEqual(
            sorted(app.nav_buttons),
            ["export", "overview", "safety", "screeners", "settings", "trends", "workbench"],
        )
        for view in ("screeners", "trends", "export", "safety", "settings"):
            app.navigate(view)
            self.root.update()
            self.assertEqual(app.screen, view)

        items = ui_layout.build_palette_items(app)
        adhd = ui_layout.filter_palette(items, "ADHD")
        self.assertTrue(adhd)
        self.assertEqual(adhd[0]["value"], "adhd")
        code = ui_layout.filter_palette(items, "F31.81")
        self.assertTrue(any(item["value"] == "bipolar_ii" for item in code))
        action = ui_layout.filter_palette(items, "panic wipe")
        self.assertTrue(any(item["value"] == "panic_wipe" for item in action))

        app.open_command_palette()
        self.root.update()
        self.assertIsNotNone(app.palette_window)
        app.palette_query_var.set("ADHD")
        self.root.update()
        labels = [item["label"] for item in app.palette_visible_items]
        self.assertTrue(any("Attention-Deficit" in label for label in labels))
        self.assertTrue(app.palette_window.bind("<Escape>"))
        app.palette_window.destroy()
        app.palette_window = None
        self.root.update()

        # Running a disorder item jumps to the workbench and selects it.
        ui_layout.run_palette_item(app, adhd[0])
        self.root.update()
        self.assertEqual(app.screen, "workbench")
        self.assertEqual(app.dsm_selected, "adhd")

        # Theme and font scale change cleanly.
        app.navigate("settings")
        self.root.update()
        app.apply_font_scale("large")
        self.assertEqual(app.font_scale_name, "large")
        app.apply_font_scale("standard")

        # Vault create, add, lock, unlock and wipe through app methods.
        app.vault_path = str(self.tmp / "vault.json")
        self.assertTrue(app.create_vault("long-enough-passphrase"))
        self.assertEqual(app.store.mode, "vault")
        app._store_add_record(make_record(kind="screener", instrument_id="phq2", score=4, max_score=6, stressors=["housing"]))
        raw = (self.tmp / "vault.json").read_text(encoding="utf-8")
        self.assertNotIn("housing", raw)
        app.lock_vault()
        self.assertTrue(app.store.locked)
        self.assertFalse(app.unlock_vault("wrong passphrase"))
        self.assertTrue(app.unlock_vault("long-enough-passphrase"))
        self.assertEqual(len(app.store.records()), 1)
        app.wipe_vault()
        self.assertFalse((self.tmp / "vault.json").exists())
        self.assertEqual(app.store.mode, "ephemeral")
        app.close()

    def test_crisis_banner_acknowledge_and_safety_plan_memory(self) -> None:
        app = self.app
        app.start_cross_cutting()
        self.root.update()
        for _domain, item_id, _text in cross_cutting_items():
            app.set_cross_answer(item_id, 0)
        app.set_cross_answer("sui_1", 2)
        self.root.update()
        self.assertEqual(str(app.cc_submit_button.cget("state")), "normal")
        app.submit_cross_cutting()
        self.root.update()
        self.assertEqual(app.screen, "cross_cutting_result")
        self.assertTrue(app.cc_result.acute_risk)
        self.assertTrue(app.crisis_reasons)
        self.assertEqual(app.crisis_banner_frame.winfo_manager(), "pack")
        self.assertIn("acknowledge_crisis", app.extra_buttons)

        app.extra_buttons["acknowledge_crisis"].invoke()
        self.root.update()
        self.assertTrue(app.crisis_acknowledged)
        self.assertNotIn("acknowledge_crisis", app.extra_buttons)

        # Safety plan screen saves to memory in ephemeral mode without files.
        app.navigate("safety")
        self.root.update()
        first_key = next(iter(app.safety_plan_entries), None)
        self.assertIsNotNone(first_key)
        widget = app.safety_plan_entries[first_key]
        widget.insert("1.0", "call my sister")
        app.save_safety_plan()
        self.assertEqual(app.safety_plan.get(first_key), "call my sister")
        self.assertIn("memory", app.safety_status_text.get().lower())
        self.assertEqual(app.store.mode, "ephemeral")
        self.assertEqual(app.store.safety_plan().get(first_key), "call my sister")
        app.close()

    def test_workbench_hints_specifiers_crisis_and_export_files(self) -> None:
        app = self.app
        # Complete PHQ-2 with answers that trigger MDD hints.
        app.start_screen("phq2")
        self.root.update()
        for question, value in ((1, 2), (2, 3)):
            for radio, option in app.option_buttons[question]:
                if option.value == value:
                    radio.invoke()
                    self.root.update()
                    break
        app.buttons["submit"].invoke()
        self.root.update()
        self.assertEqual(app.screen, "result")

        app.navigate("workbench")
        self.root.update()
        app.open_disorder("mdd")
        self.root.update()
        self.assertIn("A", app.dsm_hints["mdd"])
        self.assertEqual(app.dsm_work["mdd"]["answers"], {})
        app.apply_dsm_hints()
        self.root.update()
        applied = app.dsm_work["mdd"]["answers"].get("A", [])
        self.assertIn("depressed_mood", applied)
        self.assertIn("anhedonia", applied)
        self.assertEqual(app.dsm_hints.get("mdd"), None)

        # Complete ADHD and confirm live ICD code updates by subtype.
        app.open_disorder("adhd")
        self.root.update()
        for index in range(1, 7):
            app.toggle_dsm_item("A", f"a{index}", True)
        app.toggle_dsm_item("B", "onset12", True)
        app.set_dsm_value("C", True)
        app.set_dsm_value("D", True)
        app.set_dsm_gate(
            "E", "another_mental_disorder", False, ["another_mental_disorder", "psychotic_episode"]
        )
        app.set_dsm_gate(
            "E", "psychotic_episode", False, ["another_mental_disorder", "psychotic_episode"]
        )
        self.assertEqual(app.dsm_current_eval.status, "meets_threshold")
        self.assertEqual(app.dsm_current_eval.icd10_code, "F90.0")
        self.assertEqual(app.dsm_status_badge.cget("text"), "Meets Threshold")
        app.set_dsm_tab("specifiers")
        self.root.update()
        app.set_dsm_subtype("combined")
        self.assertEqual(app.dsm_work["adhd"]["subtype"], "combined")
        self.assertEqual(app.dsm_current_eval.icd10_code, "F90.2")
        self.assertIn("F90.2", str(app.dsm_code_label.cget("text")))
        app.set_dsm_tab("criteria")
        self.root.update()
        app.add_dsm_to_summary()
        self.assertEqual(len(app.all_dsm_entries()), 1)
        entry = app.all_dsm_entries()[0]
        self.assertEqual(entry["disorder_name"], "Attention-Deficit/Hyperactivity Disorder")
        self.assertEqual(entry["icd10_code"], "F90.2")
        self.assertEqual(entry["status"], "meets_threshold")

        # Export preview and explicit files in a temp folder.
        app.navigate("export")
        self.root.update()
        md_text = app.render_report_preview("md")
        self.assertIn("Clinician Prep Summary", md_text)
        self.assertIn("Attention-Deficit/Hyperactivity Disorder", md_text)
        self.assertIn("Depression screen (PHQ-2)", md_text)
        self.assertIn("Generated locally on this device", md_text)
        out = self.tmp / "export"
        md_path = app.export_report_to("md", out / "summary.md")
        json_path = app.export_report_to("json", out / "summary.json")
        pdf_path = app.export_report_to("pdf", out / "summary.pdf")
        self.assertEqual(md_path.suffix, ".md")
        self.assertEqual(json_path.suffix, ".json")
        self.assertEqual(pdf_path.suffix, ".pdf")
        self.assertTrue(pdf_path.read_bytes().startswith(b"%PDF-"))
        status = app.export_status_text.get().lower()
        self.assertIn("saved pdf summary", status)
        self.assertIn("store it carefully", status)

        # Panic wipe removes summary and returns home without deleting exported files.
        app.panic_wipe()
        self.root.update()
        self.assertEqual(app.screen, "home")
        self.assertEqual(app.all_dsm_entries(), [])
        self.assertTrue(md_path.exists())
        app.close()


if __name__ == "__main__":
    unittest.main()
