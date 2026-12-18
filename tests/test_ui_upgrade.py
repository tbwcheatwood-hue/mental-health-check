"""Real-Tk tests for the upgraded modular interface and keyboard flows."""

from __future__ import annotations

import os
import sys
import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from mental_health_check.adaptive import cross_cutting_items, whodas_items  # noqa: E402
from mental_health_check.storage import make_record  # noqa: E402
from mental_health_check.ui import PALETTES, create_app  # noqa: E402
from mental_health_check.ui import layout as ui_layout  # noqa: E402


def _relative_luminance(color: str) -> float:
    value = color.lstrip("#")
    channels = [int(value[index:index + 2], 16) / 255 for index in (0, 2, 4)]
    linear = [
        channel / 12.92 if channel <= 0.03928 else ((channel + 0.055) / 1.055) ** 2.4
        for channel in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast_ratio(first: str, second: str) -> float:
    light, dark = sorted((_relative_luminance(first), _relative_luminance(second)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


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

    def _pump(self, predicate, *, timeout: float = 8.0) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.root.update()
            if predicate():
                return
            time.sleep(0.01)
        self.fail("Timed out waiting for asynchronous UI work")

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
        app.safety_plan = {"warning_signs": "cached in memory"}
        app.session_notes = "cached note"
        raw = (self.tmp / "vault.json").read_text(encoding="utf-8")
        self.assertNotIn("housing", raw)
        app.lock_vault()
        self.assertTrue(app.store.locked)
        # Locking drops decrypted caches as well as the vault passphrase.
        self.assertEqual(app.safety_plan, {})
        self.assertEqual(app.session_notes, "")
        self.assertEqual(app.all_dsm_entries(), [])
        self.assertEqual(app.vault_passphrase_var.get(), "")
        self.assertFalse(app.unlock_vault("wrong passphrase"))
        self.assertTrue(app.unlock_vault("long-enough-passphrase"))
        self.assertEqual(len(app.store.records()), 1)
        self.assertEqual(app.dsm_hints_applied, set())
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

    def test_theme_contrast_fonts_and_viewport_wraps(self) -> None:
        pairs = (
            ("ink", "bg"),
            ("ink", "surface"),
            ("muted", "bg"),
            ("muted", "surface"),
            ("accent_dark", "chip_bg"),
            ("accent_dark", "accent_soft"),
            ("on_accent", "accent"),
            ("on_accent", "accent_hover"),
            ("urgent_body", "urgent_bg"),
            ("urgent_title", "urgent_bg"),
            ("alert", "alert_bg"),
            ("ink", "result_bg"),
            ("accent_dark", "surface"),
            ("disabled_fg", "disabled_bg"),
        )
        for theme_name, palette in PALETTES.items():
            for fg_field, bg_field in pairs:
                with self.subTest(theme=theme_name, pair=(fg_field, bg_field)):
                    ratio = _contrast_ratio(getattr(palette, fg_field), getattr(palette, bg_field))
                    self.assertGreaterEqual(ratio, 4.5)

        app = self.app
        old_font = None
        for theme_name in ("dark", "high_contrast", "light"):
            app.apply_theme(theme_name)
            self.root.update()
            palette = app.palette
            self.assertEqual(app.theme_name, theme_name)
            start = app.buttons["start_phq2"]
            self.assertEqual(str(start.cget("bg")).lower(), palette.accent.lower())
            self.assertEqual(str(start.cget("fg")).lower(), palette.on_accent.lower())
            self.assertEqual(str(app.reset_button.cget("bg")).lower(), palette.surface.lower())
            self.assertEqual(str(app.urgent_help_frame.cget("bg")).lower(), palette.urgent_bg.lower())
            self.assertEqual(
                str(app.urgent_help_labels[0].cget("fg")).lower(),
                palette.urgent_title.lower(),
            )
            page = app.main.winfo_children()[0]
            self.assertEqual(str(page.cget("bg")).lower(), palette.bg.lower())
            if old_font is not None:
                self.assertIsNot(app.reset_button, old_font)
            old_font = app.reset_button

        app.apply_font_scale("large")
        self.root.update()
        self.assertEqual(app.font_scale_name, "large")
        large_font = str(app.reset_button.cget("font"))
        app.apply_font_scale("small")
        self.root.update()
        self.assertNotEqual(str(app.reset_button.cget("font")), large_font)
        app.apply_font_scale("normal")
        self.root.update()

        # Views render cleanly under every theme, including the safety page.
        app.navigate("safety")
        self.root.update()
        self.assertEqual(app.screen, "safety")
        self.assertTrue(app.main.winfo_children())
        for label in app.main.winfo_children()[0].winfo_children():
            self.assertIsInstance(label, tk.Widget)

    def test_stale_state_invalidation_risk_banner_and_key_bindings(self) -> None:
        app = self.app
        app.start_cross_cutting()
        self.root.update()
        self.assertTrue(app.cross_buttons["dep_1"][0][0].bind("<Right>"))
        self.assertTrue(app.cross_buttons["dep_1"][0][0].bind("<Key-2>"))
        app.set_cross_answer("dep_1", 2)
        app.navigate("screeners")
        self.root.update()
        app.navigate("cross_cutting")
        self.root.update()
        self.assertEqual(app.cross_vars["dep_1"].get(), 2)

        for _domain, item_id, _text in cross_cutting_items():
            app.set_cross_answer(item_id, 0)
        app.set_cross_answer("dep_1", 2)
        app.submit_cross_cutting()
        self.root.update()
        self.assertEqual(app.screen, "cross_cutting_result")
        self.assertIsNotNone(app.cc_result)
        # Editing an answer invalidates a stale Stage 1 result and returns to the form.
        app.set_cross_answer("dep_1", 3)
        self.root.update()
        self.assertIsNone(app.cc_result)
        self.assertEqual(app.screen, "cross_cutting")
        self.assertEqual(app.cross_vars["dep_1"].get(), 3)

        # Suicide-risk answers trigger the banner immediately, before submit.
        app.set_cross_answer("sui_2", 1)
        self.root.update()
        self.assertTrue(app.crisis_reasons)
        self.assertIsNotNone(app.crisis_banner_frame)
        self.assertIn("acknowledge_crisis", app.extra_buttons)
        self.assertEqual(app.extra_buttons["acknowledge_crisis"].cget("takefocus"), 1)

        # WHODAS answers restore after navigation and editing invalidates a result.
        app.start_whodas()
        self.root.update()
        for _domain, item_id, _text in whodas_items():
            app.set_whodas_answer(item_id, 0)
        app.submit_whodas()
        self.root.update()
        self.assertIsNotNone(app.whodas_result)
        app.set_whodas_answer("cog_1", 1)
        self.root.update()
        self.assertIsNone(app.whodas_result)
        self.assertEqual(app.screen, "whodas")
        self.assertEqual(app.whodas_vars["cog_1"].get(), 1)

        # A self-harm entry triggers the crisis banner immediately on workbench editing.
        app.open_disorder("t_self_harm")
        self.root.update()
        app.set_dsm_value("A", True)
        self.root.update()
        self.assertTrue(any("self-harm" in reason.lower() or "suicide" in reason.lower() for reason in app.crisis_reasons))
        self.assertIsNotNone(app.crisis_banner_frame)
        self.assertIsNone(app.dsm_error_label.cget("text") or None)
        # A gate dict with only False values must not count as an endorsement.
        disorder = {"id": "t_self_harm", "name": "T", "risk_signal": True, "criteria": [{"id": "A", "kind": "required"}]}
        self.assertEqual(app._endorsed_risk_reasons(disorder, {"A": {"gate": False}}), [])
        self.assertTrue(app._endorsed_risk_reasons(disorder, {"A": True}))

    def test_async_local_io_export_and_full_panic_wipe(self) -> None:
        app = self.app
        app.open_command_palette()
        self.root.update()
        self.assertIsNotNone(app.palette_window)
        output = self.tmp / "async-summary.md"
        app._choose_export_path = lambda fmt: str(output)  # type: ignore[method-assign]
        app.export_report_click("md")
        self._pump(lambda: output.exists() and "saved md summary" in app.export_status_text.get().lower())
        self.assertIn("Clinician Prep Summary", output.read_text(encoding="utf-8"))

        index_path = self.tmp / "pdf-index.json"
        with mock.patch.dict(os.environ, {"MHC_PDF_INDEX_PATH": str(index_path)}):
            app.save_disorder_pdf_page_click("adhd", "58")
            self._pump(lambda: index_path.exists() and "saved page 58" in app.pdf_status_text.get().lower())
        self.assertEqual(app.pdf_index["pages"]["adhd"], 58)

        app.session_notes = "private note"
        app.stressor_tags = ["health"]
        app.cultural_responses = {"idioms": "heavy chest"}
        app.open_disorder("adhd")
        self.root.update()
        app._dsm_work("adhd")["answers"]["C"] = True
        app.add_dsm_to_summary()
        self.assertGreaterEqual(len(app.all_dsm_entries()), 1)
        app.panic_wipe()
        self.root.update()
        self.assertEqual(app.screen, "home")
        self.assertIsNone(app.palette_window)
        self.assertEqual(app.session_notes, "")
        self.assertEqual(app.stressor_tags, [])
        self.assertEqual(app.cultural_responses, {})
        self.assertEqual(app.dsm_work, {})
        self.assertEqual(app.dsm_entries_cache, [])
        self.assertEqual(app.pdf_index, {"pdf_path": "", "pages": {}})
        self.assertEqual(app.all_records(), [])
        self.assertFalse(app.crisis_reasons)
        self.assertEqual(app.cross_vars, {})
        self.assertEqual(app.whodas_vars, {})
        self.assertEqual(app.safety_plan, {})
        self.assertEqual(app.extra_buttons.get("acknowledge_crisis"), None)
        self.assertEqual(sorted(app.buttons), ["reset", "start_gad2", "start_phq2"])


if __name__ == "__main__":
    unittest.main()
