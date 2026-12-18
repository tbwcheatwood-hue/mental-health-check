"""Cross-cutting end-to-end audit and recovery tests.

These tests exercise real public APIs and the real Tk application across
module boundaries.  They deliberately keep scoring deterministic (seeded)
while still covering malformed input, crisis paths, exports and ephemeral
privacy invariants.
"""

from __future__ import annotations

import json
import os
import random
import re
import socket
import tempfile
import tkinter as tk
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from mental_health_check import screening
from mental_health_check.adaptive import engine as adaptive_engine
from mental_health_check.dsm import (
    PDFIndexError,
    evaluate_disorder,
    load_pdf_index,
    load_schema_bundle,
    validate_pdf_path,
    validate_schema,
)
from mental_health_check.instruments import get_instrument, list_instruments
from mental_health_check.reports import report
from mental_health_check.screening import (
    IncompleteScreenError,
    InvalidAnswerError,
    Session,
    UnknownInstrumentError,
    score_answers,
)
from mental_health_check.storage import vault as vault_module
from mental_health_check.storage.vault import Vault, VaultFormatError
from mental_health_check.ui.app import create_app


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _project_files() -> set[str]:
    ignored_parts = {".git", ".worktrees", "__pycache__", ".pytest_cache"}
    files: set[str] = set()
    for path in PROJECT_ROOT.rglob("*"):
        if any(part in ignored_parts for part in path.parts):
            continue
        if path.suffix in {".pyc", ".pyo"}:
            continue
        files.add(str(path.relative_to(PROJECT_ROOT)))
    return files


def _base_instrument_answers(instrument_id: str) -> dict[int, int]:
    instrument = get_instrument(instrument_id)
    return {
        question.number: instrument.question_options(question)[0].value
        for question in instrument.questions
    }


class CrossModuleWorkflowTests(unittest.TestCase):
    def setUp(self) -> None:
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:  # pragma: no cover - only without a display
            self.skipTest(f"Tk cannot connect to a display: {exc}")
        self.root.withdraw()
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.env = mock.patch.dict(
            os.environ,
            {
                "MHC_VAULT_PATH": str(self.tmp / "vault.json"),
                "XDG_DATA_HOME": str(self.tmp / "xdg-data"),
                "XDG_CONFIG_HOME": str(self.tmp / "xdg-config"),
                "XDG_CACHE_HOME": str(self.tmp / "xdg-cache"),
            },
        )
        self.env.start()
        self.addCleanup(self.env.stop)
        self.app = create_app(self.root)
        self.root.update()

    def tearDown(self) -> None:
        app = getattr(self, "app", None)
        if app is not None and not app.closed:
            app.close()
        root = getattr(self, "root", None)
        if root is not None:
            try:
                root.destroy()
            except tk.TclError:
                pass

    def _clear_crisis_and_home(self) -> None:
        if "acknowledge_crisis" in self.app.extra_buttons:
            self.app.acknowledge_crisis()
        self.app.panic_wipe()
        self.root.update()

    def test_stage1_routing_brief_to_full_dsm_hints_export_and_panic_wipe(self) -> None:
        app = self.app
        app.start_cross_cutting()
        self.root.update()
        answers = {item_id: 0 for _domain, item_id, _text in adaptive_engine.cross_cutting_items()}
        for item_id in ("dep_1", "dep_2"):
            answers[item_id] = 2
        for item_id, value in answers.items():
            app.set_cross_answer(item_id, value)
        self.root.update()
        app.submit_cross_cutting()
        self.root.update()
        self.assertEqual(app.screen, "cross_cutting_result")
        self.assertIsNotNone(app.cc_result)
        self.assertIn("depression", app.cc_result.elevated_domains)
        self.assertIn("phq2", app.cc_result.recommended_screeners)

        # Brief screen -> escalation with editable carry-over.
        app.start_screen("phq2")
        self.root.update()
        app.select_answer(1, 2)
        app.select_answer(2, 1)
        app.show_result()
        self.root.update()
        self.assertEqual(app.screen, "result")
        self.assertEqual(app.session.result.score, 3)
        self.assertTrue(app.session.result.positive)
        link = next(link for link in app.session.result.escalations if link.target_id == "phq9")
        app.start_escalation(link, app.session.result)
        self.root.update()
        self.assertEqual(app.session.current_instrument_id, "phq9")
        self.assertEqual(app.prefilled_questions, {1, 2})
        self.assertEqual(app.session.answers[1], 2)
        self.assertEqual(app.session.answers[2], 1)
        self.assertIsNone(app.session.answers[3])
        # Pre-filled answers stay editable and recalculate.
        app.select_answer(2, 3)
        app.select_answer(3, 2)
        app.select_answer(4, 2)
        app.select_answer(5, 1)
        self.root.update()
        self.assertEqual(app.session.answers[2], 3)
        for number in range(6, 10):
            app.select_answer(number, 0)
        app.select_answer(10, 0)
        self.root.update()
        app.show_result()
        self.root.update()
        self.assertEqual(app.screen, "result")
        self.assertEqual(app.session.result.instrument.id, "phq9")
        self.assertEqual(app.session.result.score, 10)
        self.assertTrue(app.session.result.positive)

        # A second PHQ-2 result carries into the DSM workbench as an
        # explicitly unverified hint, and applying it does not auto-diagnose.
        app.start_screen("phq2")
        self.root.update()
        app.select_answer(1, 2)
        app.select_answer(2, 1)
        app.show_result()
        self.root.update()
        app.open_disorder("mdd")
        self.root.update()
        self.assertEqual(app.screen, "workbench")
        hint = app.dsm_hints.get("mdd", {}).get("A")
        self.assertIsNotNone(hint)
        self.assertIn("verify", hint["note"].lower())
        app.apply_dsm_hints()
        self.root.update()
        applied = app.dsm_work["mdd"]["answers"].get("A", [])
        self.assertEqual(set(applied), {"depressed_mood", "anhedonia"})

        # Clinician summary export includes every completed screener and a
        # non-diagnostic framing header.
        data = app.build_report()
        markdown = report.markdown_from_data(data)
        self.assertIn("not a diagnosis", markdown.lower())
        self.assertIn("PHQ-9", markdown)
        self.assertIn("PHQ-2", markdown)
        output = self.tmp / "handoff.md"
        app.export_report_to("md", output)
        self.assertTrue(output.exists())
        exported = output.read_text(encoding="utf-8")
        self.assertIn("not a diagnosis", exported.lower())
        self.assertIn("PHQ-9", exported)
        self.assertEqual(sorted(p.name for p in self.tmp.iterdir()), ["handoff.md"])

        # Panic Clear wipes all in-memory state and cached records.
        app.session_notes = "sensitive note"
        app.stressor_tags = ["housing"]
        app.panic_wipe()
        self.root.update()
        self.assertEqual(app.screen, "home")
        self.assertEqual(app.session.answers, {})
        self.assertIsNone(app.session.result)
        self.assertEqual(app.all_records(), [])
        self.assertEqual(app.dsm_work, {})
        self.assertEqual(app.session_notes, "")
        self.assertEqual(app.stressor_tags, [])
        self.assertFalse(app.crisis_reasons)
        self.assertNotIn("acknowledge_crisis", app.extra_buttons)

    def test_stage1_substance_domain_routes_to_audit_c(self) -> None:
        answers = {item_id: 0 for _domain, item_id, _text in adaptive_engine.cross_cutting_items()}
        answers["sub_1"] = 2
        answers["sub_2"] = 2
        result = adaptive_engine.score_cross_cutting(answers)
        self.assertIn("substance", result.elevated_domains)
        self.assertIn("audit_c", result.recommended_screeners)

    def test_stage1_acute_risk_sets_crisis_flag_and_banner(self) -> None:
        app = self.app
        app.start_cross_cutting()
        self.root.update()
        answers = {item_id: 0 for _domain, item_id, _text in adaptive_engine.cross_cutting_items()}
        for item_id, value in answers.items():
            app.set_cross_answer(item_id, value)
        app.set_cross_answer("sui_1", 1)
        self.root.update()
        self.assertTrue(any("suicid" in reason.lower() for reason in app.crisis_reasons))
        self.assertIsNotNone(app.crisis_banner_frame)
        self.assertTrue(app.crisis_banner_frame.winfo_exists())
        app.submit_cross_cutting()
        self.root.update()
        self.assertEqual(app.screen, "cross_cutting_result")
        self.assertTrue(app.cc_result.acute_risk)
        self._clear_crisis_and_home()
        self.assertEqual(app.screen, "home")

    def test_dsm_level1_routing_themes_export_panic_key_and_crisis_recovery(self) -> None:
        app = self.app
        root = self.root
        before_files = _project_files()
        with mock.patch.object(
            socket.socket, "connect", side_effect=AssertionError("network call")
        ), mock.patch.object(
            socket.socket, "connect_ex", side_effect=AssertionError("network call")
        ), mock.patch.object(
            socket, "create_connection", side_effect=AssertionError("network call")
        ), mock.patch.object(
            socket, "getaddrinfo", side_effect=AssertionError("DNS lookup")
        ), mock.patch.object(
            urllib.request, "urlopen", side_effect=AssertionError("network call")
        ):
            # DSM-5 Level 1 routes an elevated depression domain to PHQ-9.
            app.start_screen("dsm_level1")
            root.update()
            level1 = get_instrument("dsm_level1")
            answers = {
                question.number: level1.question_options(question)[0].value
                for question in level1.questions
            }
            for number in (1, 2):
                options = level1.question_options(level1.question_by_number(number))
                answers[number] = max(option.value for option in options)
            for number, value in answers.items():
                app.select_answer(number, value)
            root.update()
            app.show_result()
            root.update()
            result = app.session.result
            self.assertIsNotNone(result)
            self.assertTrue(result.positive)
            link = next(link for link in result.escalations if link.target_id == "phq9")
            app.start_escalation(link, result)
            root.update()
            self.assertEqual(app.session.current_instrument_id, "phq9")

            # Complete, edit an answer, trigger the acute safety item, and
            # verify the crisis banner is non-bypassable until acknowledged.
            for number in range(1, 11):
                app.select_answer(number, 0)
            app.select_answer(1, 2)
            app.select_answer(2, 2)
            app.select_answer(9, 2)
            app.select_answer(1, 1)
            root.update()
            app.show_result()
            root.update()
            result = app.session.result
            self.assertEqual(result.instrument.id, "phq9")
            self.assertEqual(result.score, 5)
            self.assertTrue(result.crisis_triggered)
            self.assertTrue(app.crisis_reasons)
            self.assertIsNotNone(app.crisis_banner_frame)
            app.acknowledge_crisis()
            root.update()

            # A PHQ-2 result becomes a verified screener hint in the DSM
            # workbench; applying it stays explicit and editable.
            app.start_screen("phq2")
            root.update()
            app.select_answer(1, 2)
            app.select_answer(2, 1)
            app.show_result()
            root.update()
            app.open_disorder("mdd")
            root.update()
            self.assertEqual(app.screen, "workbench")
            self.assertIn("A", app.dsm_hints.get("mdd", {}))
            app.apply_dsm_hints()
            root.update()
            applied = set(app.dsm_work["mdd"]["answers"].get("A", []))
            self.assertEqual(applied, {"depressed_mood", "anhedonia"})
            app.add_dsm_to_summary()
            root.update()
            self.assertTrue(app.all_dsm_entries())

            # Cycle every theme and density while staying on the workbench.
            for theme_name in ("light", "high_contrast", "dark"):
                app.apply_theme(theme_name)
                root.update()
                self.assertEqual(app.palette.name, theme_name)
                self.assertEqual(app.screen, "workbench")
                self.assertTrue(app.shell.winfo_exists())
            for density in ("compact", "default"):
                app.apply_density(density)
                root.update()
                self.assertEqual(app.density_name, density)
                self.assertEqual(app.screen, "workbench")

            # Export Markdown and JSON with explicit footers.
            markdown_path = self.tmp / "chaos.md"
            json_path = self.tmp / "chaos.json"
            app.export_report_to("md", markdown_path)
            app.export_report_to("json", json_path)
            self.assertTrue(markdown_path.is_file())
            self.assertTrue(json_path.is_file())
            markdown = markdown_path.read_text(encoding="utf-8")
            self.assertIn("not a diagnosis", markdown.lower())
            self.assertIn("PHQ-9", markdown)
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertTrue(payload["screeners"])
            self.assertTrue(payload["dsm_entries"])
            self.assertIn("not a diagnosis", json.dumps(payload).lower())
            self.assertEqual(
                sorted(path.name for path in self.tmp.iterdir()),
                ["chaos.json", "chaos.md"],
            )
            self.assertFalse((self.tmp / "vault.json").exists())

            # Ctrl+Shift+W is bound and wipes everything in memory.
            self.assertTrue(root.bind("<Control-Shift-W>"))
            app.session_notes = "chaos note"
            self.assertEqual(app._on_panic_key(), "break")
            root.update()
            self.assertEqual(app.screen, "home")
            self.assertEqual(app.session.answers, {})
            self.assertIsNone(app.session.result)
            self.assertEqual(app.dsm_work, {})
            self.assertEqual(app.all_dsm_entries(), [])
            self.assertEqual(app.session_notes, "")
            self.assertEqual(app.crisis_reasons, ())
            self.assertNotIn("acknowledge_crisis", app.extra_buttons)
        self.assertEqual(before_files, _project_files())

    def test_every_crisis_instrument_raises_banner_and_recovers(self) -> None:
        app = self.app
        crisis_instruments = [i for i in list_instruments() if i.crisis_items]
        self.assertGreaterEqual(len(crisis_instruments), 7)
        for instrument in crisis_instruments:
            trigger_item = instrument.crisis_items[0]
            with self.subTest(instrument=instrument.id, trigger=trigger_item):
                app.start_screen(instrument.id)
                self.root.update()
                answers = _base_instrument_answers(instrument.id)
                if instrument.id == "cssrs":
                    answers = {number: 0 for number in range(1, 7)}
                options = instrument.question_options(instrument.question_by_number(trigger_item))
                answers[trigger_item] = next((o.value for o in options if o.value > 0), 1)
                for number, value in answers.items():
                    app.select_answer(number, value)
                self.root.update()
                app.show_result()
                self.root.update()
                self.assertEqual(app.screen, "result")
                result = app.session.result
                self.assertIn(trigger_item, result.crisis_triggers)
                self.assertTrue(result.crisis_triggered)
                self.assertTrue(app.crisis_reasons)
                self.assertIsNotNone(app.crisis_banner_frame)
                self.assertTrue(app.crisis_banner_frame.winfo_exists())
                self._clear_crisis_and_home()


class DocumentationParityTests(unittest.TestCase):
    def test_readme_catalog_matches_registered_instruments(self) -> None:
        instruments = list_instruments()
        by_name = {instrument.short_name: instrument for instrument in instruments}
        valid_categories = {instrument.category for instrument in instruments}
        readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
        rows: list[tuple[str, str, str]] = []
        for line in readme.splitlines():
            if not line.startswith("| ") or line.count("|") != 3:
                continue
            category, items = [cell.strip() for cell in line.strip("|").split("|")]
            if category not in valid_categories:
                continue
            matches = list(re.finditer(r"([^;()]+?) \(([^()]*)\)", items))
            if not matches:
                continue
            for match in matches:
                rows.append((category, match.group(1).strip(), match.group(2)))
        self.assertEqual(len(rows), len(instruments))
        seen: set[str] = set()
        for category, name, meta in rows:
            with self.subTest(instrument=name):
                instrument = by_name.get(name)
                self.assertIsNotNone(instrument, f"README names unknown instrument {name}")
                assert instrument is not None
                self.assertNotIn(name, seen, "README lists an instrument twice")
                seen.add(name)
                self.assertEqual(instrument.category, category)
                self.assertIn(f"{instrument.item_count} items", meta)
                self.assertIn(f"~{instrument.estimated_minutes:g} min", meta)
                self.assertIn(instrument.brief_or_full, meta)
                threshold = f"{instrument.threshold:g}"
                self.assertIn(f"threshold {threshold}", meta)
        self.assertEqual(seen, set(by_name))


class FuzzAndRecoveryTests(unittest.TestCase):
    def test_random_valid_answers_stay_in_bounds_for_all_instruments(self) -> None:
        rng = random.Random(0xA0D17)
        instruments = list_instruments()
        self.assertGreaterEqual(len(instruments), 45)
        for instrument in instruments:
            with self.subTest(instrument=instrument.id):
                for _ in range(6):
                    answers: dict[int, int] = {}
                    for question in instrument.questions:
                        options = instrument.question_options(question)
                        answers[question.number] = rng.choice(options).value
                    result = score_answers(instrument.id, answers)
                    self.assertGreaterEqual(result.score, 0)
                    self.assertLessEqual(result.score, result.max_score)
                    self.assertEqual(result.instrument.id, instrument.id)

    def test_invalid_answers_and_unknown_ids_raise_clean_errors(self) -> None:
        for instrument in list_instruments():
            with self.subTest(instrument=instrument.id):
                missing = {q.number: None for q in instrument.questions}
                with self.assertRaises(IncompleteScreenError):
                    score_answers(instrument.id, missing)
                bad_value = {
                    q.number: instrument.question_options(q)[0].value
                    for q in instrument.questions
                }
                first = instrument.questions[0]
                max_value = max(o.value for o in instrument.question_options(first))
                bad_value[first.number] = max_value + 97
                with self.assertRaises(InvalidAnswerError):
                    score_answers(instrument.id, bad_value)
                bad_value[first.number] = None
                with self.assertRaises((IncompleteScreenError, InvalidAnswerError)):
                    score_answers(instrument.id, bad_value)
                missing[999] = 1
                with self.assertRaises(InvalidAnswerError):
                    score_answers(instrument.id, missing)
        with self.assertRaises(UnknownInstrumentError):
            score_answers("PHQ9", (0, 0))
        with self.assertRaises(UnknownInstrumentError):
            score_answers("not-an-instrument", (0, 0))

    def test_rapid_answer_toggling_invalidates_cached_results(self) -> None:
        rng = random.Random(7)
        for instrument in list_instruments():
            with self.subTest(instrument=instrument.id):
                session = Session()
                session.start(instrument.id)
                for question in instrument.questions:
                    options = instrument.question_options(question)
                    session.answer(question.number, rng.choice(options).value)
                first_result = session.submit()
                self.assertIs(session.result, first_result)
                target = instrument.questions[0]
                options = instrument.question_options(target)
                for _ in range(8):
                    session.answer(target.number, rng.choice(options).value)
                    self.assertIsNone(session.result)
                    session.answer(target.number, None)
                    self.assertIsNone(session.result)
                session.answer(target.number, options[0].value)
                second = session.submit()
                self.assertIs(session.result, second)
                for index, question in enumerate(instrument.questions):
                    if question.number in second.skipped_items:
                        self.assertIsNone(second.answers[index])
                    else:
                        self.assertEqual(second.answers[index], session.answers[question.number])

    def test_pdf_index_and_corrupt_vault_recover_without_crashing(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            bad_index = root / "pdf-index.json"
            bad_index.write_text("{not valid json", encoding="utf-8")
            self.assertEqual(load_pdf_index(bad_index), {"pdf_path": "", "pages": {}})
            bogus_pdf = root / "bogus.pdf"
            bogus_pdf.write_bytes(b"not a pdf at all")
            with self.assertRaises(PDFIndexError):
                validate_pdf_path(bogus_pdf)
            with self.assertRaises(PDFIndexError):
                validate_pdf_path(root / "missing.pdf")

            vault_path = root / "vault.json"
            vault = Vault(vault_path)
            vault.create("long-enough-passphrase")
            original = vault_path.read_bytes()
            self.assertNotIn(b"long-enough-passphrase", original)
            for corrupted in (b"", b"not-json", b"{}", b'{"version": 999}', b"[]"):
                vault_path.write_bytes(corrupted)
                with self.assertRaises(VaultFormatError):
                    Vault(vault_path).unlock("long-enough-passphrase")
            # A malformed envelope must not destroy the user's data when the
            # valid envelope is restored.
            vault_path.write_bytes(original)
            reopened = Vault(vault_path)
            reopened.unlock("long-enough-passphrase")
            self.assertTrue(reopened.unlocked)

            # Malformed DSM schemas/data must not be silently accepted.
            self.assertEqual(validate_schema(), [])
            bundle = load_schema_bundle()
            self.assertGreaterEqual(len(bundle.disorders), 1)
            fuzz_values = (None, True, False, 0, 1, -5, 999, "x", [], ["A"], {"gate": False})
            rng = random.Random(99)
            for disorder in bundle.disorders:
                criteria = disorder.get("criteria") or []
                answers = {
                    str(criterion.get("id")): rng.choice(fuzz_values)
                    for criterion in criteria
                }
                result = evaluate_disorder(disorder, answers)
                self.assertIsInstance(result.meets_threshold, bool)
                if result.meets_threshold:
                    self.assertTrue(result.criteria)

    def test_fuzz_cross_cutting_whodas_and_stressor_inputs(self) -> None:
        items = [item_id for _domain, item_id, _text in adaptive_engine.cross_cutting_items()]
        rng = random.Random(1234)
        for _ in range(40):
            values = {item_id: rng.randrange(0, 5) for item_id in items}
            result = adaptive_engine.score_cross_cutting(values)
            self.assertEqual(result.total, len(items))
            self.assertEqual(result.answered, len(items))
            self.assertTrue(all(0 <= domain.score <= domain.max_score for domain in result.domains))
        with self.assertRaises(adaptive_engine.IncompleteAssessmentError):
            adaptive_engine.score_cross_cutting({items[0]: 1})
        for bad_value in (-1, 5, 99, None, True, "2", 1.5):
            answers = {item_id: 0 for item_id in items}
            answers[items[0]] = bad_value
            with self.assertRaises(
                (adaptive_engine.InvalidAssessmentAnswerError, adaptive_engine.IncompleteAssessmentError)
            ):
                adaptive_engine.score_cross_cutting(answers)

        whodas_items = [item_id for _domain, item_id, _text in adaptive_engine.whodas_items()]
        for _ in range(20):
            values = {item_id: rng.randrange(0, 5) for item_id in whodas_items}
            result = adaptive_engine.score_whodas(values)
            self.assertIsNotNone(result)
            self.assertGreaterEqual(result.score_100, 0)
            self.assertLessEqual(result.score_100, 100)

        for bad in (["unknown-tag"], ["", "x"], "housing"):
            with self.assertRaises(adaptive_engine.AssessmentError):
                adaptive_engine.validate_stressors(bad)


class EphemeralPrivacyGuardTests(unittest.TestCase):
    def test_zero_network_and_zero_filesystem_writes_in_ephemeral_flow(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            env = mock.patch.dict(
                os.environ,
                {
                    "MHC_VAULT_PATH": str(tmp / "vault.json"),
                    "XDG_DATA_HOME": str(tmp / "xdg-data"),
                    "XDG_CONFIG_HOME": str(tmp / "xdg-config"),
                    "XDG_CACHE_HOME": str(tmp / "xdg-cache"),
                },
            )
            before = _project_files()
            try:
                env.start()
                try:
                    root = tk.Tk()
                except tk.TclError as exc:  # pragma: no cover
                    self.skipTest(f"Tk cannot connect to a display: {exc}")
                root.withdraw()
                try:
                    with mock.patch.object(
                        socket.socket, "connect", side_effect=AssertionError("network call")
                    ), mock.patch.object(
                        socket.socket, "connect_ex", side_effect=AssertionError("network call")
                    ), mock.patch.object(
                        socket, "create_connection", side_effect=AssertionError("network call")
                    ), mock.patch.object(
                        socket, "getaddrinfo", side_effect=AssertionError("DNS lookup")
                    ), mock.patch.object(
                        urllib.request, "urlopen", side_effect=AssertionError("network call")
                    ):
                        app = create_app(root)
                        try:
                            app.start_screen("phq2")
                            root.update()
                            app.select_answer(1, 2)
                            app.select_answer(2, 1)
                            app.show_result()
                            root.update()
                            self.assertEqual(app.session.result.score, 3)
                            data = app.build_report()
                            preview = app.render_report_preview("md")
                            self.assertTrue(preview)
                            self.assertIn("screening", str(preview).lower())
                            self.assertIn("screeners", data)
                            self.assertTrue(data["screeners"])
                            app.panic_wipe()
                            root.update()
                            self.assertEqual(app.screen, "home")
                        finally:
                            if not app.closed:
                                app.close()
                finally:
                    try:
                        root.destroy()
                    except tk.TclError:
                        pass
            finally:
                env.stop()
            after = _project_files()
            self.assertEqual(before, after)
            self.assertFalse((tmp / "vault.json").exists())
            for sub in ("xdg-data", "xdg-config", "xdg-cache"):
                self.assertFalse((tmp / sub).exists(), sub)


if __name__ == "__main__":
    unittest.main()
