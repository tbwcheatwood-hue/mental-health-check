"""Storage, encryption, adaptive scoring, trends and ephemeral privacy tests."""

from __future__ import annotations

import builtins
import io
import json
import os
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest import mock

from mental_health_check.adaptive import (
    AssessmentError,
    IncompleteAssessmentError,
    InvalidAssessmentAnswerError,
    acute_risk_signal,
    cross_cutting_domains,
    cross_cutting_items,
    cultural_prompts,
    recommend_screeners,
    score_cross_cutting,
    score_whodas,
    stressor_tags,
    validate_cultural_context,
    validate_stressors,
    whodas_items,
)
from mental_health_check.storage import (
    EphemeralStore,
    InvalidPassphraseError,
    Vault,
    VaultError,
    VaultFormatError,
    VaultLockedError,
    default_vault_path,
    make_record,
    score_delta,
    trend_summary,
    all_trends,
    available_instruments,
)

ALL_CC_ITEMS = [item_id for _domain, item_id, _text in cross_cutting_items()]
ALL_WHODAS_ITEMS = [item_id for _domain, item_id, _text in whodas_items()]


def cc_answers(**overrides: int) -> dict[str, int]:
    answers = {item_id: 0 for item_id in ALL_CC_ITEMS}
    answers.update(overrides)
    return answers


class EphemeralStoreTests(unittest.TestCase):
    def test_ephemeral_store_never_opens_files(self) -> None:
        real_open = builtins.open
        real_os_open = os.open

        def guarded_open(file, mode="r", *args, **kwargs):
            mode_text = str(mode)
            if any(flag in mode_text for flag in ("w", "a", "x", "+")):
                raise AssertionError(f"Ephemeral store attempted write: {file!r} {mode!r}")
            return real_open(file, mode, *args, **kwargs)

        def guarded_os_open(path, flags, *args, **kwargs):
            if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND):
                raise AssertionError(f"Ephemeral store attempted os.open write: {path!r}")
            return real_os_open(path, flags, *args, **kwargs)

        def blocked(name):
            def _fail(*args, **kwargs):
                raise AssertionError(f"Ephemeral store attempted {name}")
            return _fail

        store = EphemeralStore()
        self.assertEqual(store.mode, "ephemeral")
        record = make_record(kind="screening", instrument_id="phq2", score=4, max_score=6)
        with mock.patch.object(builtins, "open", guarded_open), mock.patch.object(
            io, "open", guarded_open
        ), mock.patch.object(os, "open", guarded_os_open), mock.patch.object(
            Path, "write_text", blocked("Path.write_text")
        ), mock.patch.object(Path, "write_bytes", blocked("Path.write_bytes")), mock.patch.object(
            Path, "mkdir", blocked("Path.mkdir")
        ):
            store.add_record(record)
            store.add_dsm_entry({"disorder_id": "mdd", "status": "partial"})
            store.set_safety_plan({"warning_signs": "sleep loss"})
            store.set_cultural_context({"idioms": "heavy chest"})
            store.set_notes("private note")
            self.assertEqual(len(store.records()), 1)
            self.assertEqual(len(store.dsm_entries()), 1)
            self.assertEqual(store.notes(), "private note")
            store.clear()
        self.assertEqual(store.records(), [])
        self.assertEqual(store.dsm_entries(), [])
        self.assertEqual(store.safety_plan(), {})

    def test_ephemeral_records_are_copies(self) -> None:
        store = EphemeralStore()
        payload = {"score": 1, "stressors": ["health"]}
        store.add_record(payload)
        payload["score"] = 99
        records = store.records()
        records[0]["stressors"].append("legal")
        self.assertEqual(store.records()[0]["score"], 1)
        self.assertEqual(store.records()[0]["stressors"], ["health"])
        self.assertIn("id", store.records()[0])
        self.assertIn("timestamp", store.records()[0])


class VaultTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = Path(self._tmp.name) / "nested" / "vault.json"
        self.passphrase = "correct horse battery"

    def test_create_writes_encrypted_json_without_plaintext(self) -> None:
        vault = Vault(self.path)
        self.assertFalse(vault.exists)
        self.assertFalse(vault.unlocked)
        with self.assertRaises(VaultError):
            vault.create("short")
        vault.create(self.passphrase)
        self.assertTrue(vault.exists)
        self.assertTrue(vault.unlocked)
        self.assertEqual(vault.path.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(VaultError):
            vault.create(self.passphrase)  # existing vault not overwritten by default

        record = make_record(
            kind="screening",
            instrument_id="phq2",
            score=5,
            max_score=6,
            threshold=3,
            at_or_above_threshold=True,
            answers=[2, 3],
            stressors=["bereavement"],
            notes="private unique marker zzz-sentinel",
        )
        vault.add_record(record)
        vault.add_dsm_entry({"disorder_id": "mdd", "icd10_code": "F32.9", "reason": "marker-dsm"})
        vault.set_safety_plan({"warning_signs": "marker-plan"})
        vault.set_cultural_context({"idioms": "marker-culture"})
        vault.set_notes("marker-note")
        raw = self.path.read_text(encoding="utf-8")
        envelope = json.loads(raw)
        self.assertEqual(envelope["version"], 1)
        self.assertEqual(envelope["kdf"], "pbkdf2-sha256")
        self.assertGreaterEqual(envelope["iterations"], 10_000)
        self.assertIn("ciphertext", envelope)
        self.assertIn("tag", envelope)
        for secret in (
            "zzz-sentinel",
            "marker-dsm",
            "marker-plan",
            "marker-culture",
            "marker-note",
            "bereavement",
            "phq2",
        ):
            self.assertNotIn(secret, raw)
        # Each save uses a fresh salt and nonce.
        first_raw = raw
        vault.add_record(make_record(kind="screening", instrument_id="gad2", score=1, max_score=6))
        second_raw = self.path.read_text(encoding="utf-8")
        self.assertNotEqual(json.loads(first_raw)["salt"], json.loads(second_raw)["salt"])
        self.assertNotEqual(json.loads(first_raw)["nonce"], json.loads(second_raw)["nonce"])

    def test_unlock_lock_tamper_and_wipe(self) -> None:
        vault = Vault(self.path)
        vault.create(self.passphrase)
        vault.add_record({"kind": "screening", "instrument_id": "phq2", "score": 3})
        vault.lock()
        self.assertTrue(vault.locked)
        self.assertFalse(self.path.joinpath("x").exists())
        with self.assertRaises(VaultLockedError):
            vault.add_record({"score": 1})
        with self.assertRaises(VaultLockedError):
            vault.records()

        wrong = Vault(self.path)
        with self.assertRaises(InvalidPassphraseError):
            wrong.unlock("wrong passphrase")
        self.assertTrue(wrong.locked)

        reopened = Vault(self.path)
        reopened.unlock(self.passphrase)
        self.assertTrue(reopened.unlocked)
        self.assertEqual(reopened.records()[0]["score"], 3)

        # Tampered ciphertext fails authentication.
        envelope = json.loads(self.path.read_text(encoding="utf-8"))
        cipher = bytearray(__import__("base64").b64decode(envelope["ciphertext"]))
        cipher[0] ^= 0x01
        envelope["ciphertext"] = __import__("base64").b64encode(bytes(cipher)).decode("ascii")
        self.path.write_text(json.dumps(envelope), encoding="utf-8")
        tampered = Vault(self.path)
        with self.assertRaises(InvalidPassphraseError):
            tampered.unlock(self.passphrase)

        # Bad file format gives a clear error, not a traceback.
        self.path.write_text("{not json", encoding="utf-8")
        with self.assertRaises(VaultFormatError):
            Vault(self.path).unlock(self.passphrase)
        self.path.write_text(json.dumps({"version": 99}), encoding="utf-8")
        with self.assertRaises(VaultFormatError):
            Vault(self.path).unlock(self.passphrase)

        vault.wipe()
        self.assertFalse(self.path.exists())
        self.assertFalse(vault.unlocked)
        vault.wipe()  # idempotent

    def test_default_vault_path_env_override(self) -> None:
        with mock.patch.dict(os.environ, {"MHC_VAULT_PATH": "/tmp/custom-mhc-vault.json"}):
            self.assertEqual(default_vault_path(), Path("/tmp/custom-mhc-vault.json"))
        with mock.patch.dict(os.environ, {"XDG_DATA_HOME": "/tmp/mhc-xdg"}, clear=False):
            os.environ.pop("MHC_VAULT_PATH", None)
            self.assertEqual(
                default_vault_path(), Path("/tmp/mhc-xdg/mental-health-check/vault.json")
            )


class AdaptiveScoringTests(unittest.TestCase):
    def test_cross_cutting_scoring_and_routing(self) -> None:
        with self.assertRaises(IncompleteAssessmentError):
            score_cross_cutting({"dep_1": 2, "dep_2": 1})
        with self.assertRaises(InvalidAssessmentAnswerError):
            score_cross_cutting(cc_answers(dep_1=5))
        with self.assertRaises(InvalidAssessmentAnswerError):
            score_cross_cutting(cc_answers(dep_1=True))
        with self.assertRaises(InvalidAssessmentAnswerError):
            score_cross_cutting(cc_answers(dep_1=-1))

        baseline = score_cross_cutting(cc_answers())
        self.assertTrue(baseline.complete)
        self.assertEqual(baseline.answered, 26)
        self.assertEqual(baseline.total, 26)
        self.assertFalse(baseline.acute_risk)
        self.assertEqual(baseline.elevated_domains, ())
        self.assertEqual(baseline.recommended_screeners, ())

        result = score_cross_cutting(cc_answers(dep_2=3, anx_1=2, slp_1=1))
        self.assertTrue(result.domain("depression").elevated)
        self.assertEqual(result.domain("depression").score, 3)
        self.assertTrue(result.domain("anxiety").elevated)
        self.assertFalse(result.domain("sleep").elevated)
        self.assertNotIn("sleep", result.elevated_domains)
        self.assertIn("phq2", result.recommended_screeners)
        self.assertIn("gad2", result.recommended_screeners)
        self.assertFalse(result.acute_risk)
        self.assertEqual(recommend_screeners(result), result.recommended_screeners)
        data = result.as_dict()
        self.assertEqual(data["total"], 26)
        self.assertTrue(data["complete"])
        self.assertEqual(len(data["domains"]), 13)

    def test_cross_cutting_risk_domain_any_nonzero_triggers(self) -> None:
        result = score_cross_cutting(cc_answers(sui_1=1))
        self.assertTrue(result.acute_risk)
        self.assertEqual(result.risk_domains, ("suicidal_ideation",))
        self.assertIn("suicidal_ideation", result.elevated_domains)
        flagged, reasons = acute_risk_signal(cross_cutting=result)
        self.assertTrue(flagged)
        self.assertTrue(reasons)
        self.assertEqual(result.domain("suicidal_ideation").notice, result.domain("suicidal_ideation").notice)
        self.assertTrue(result.domain("suicidal_ideation").notice)

    def test_whodas_scoring_and_threshold(self) -> None:
        with self.assertRaises(IncompleteAssessmentError):
            score_whodas({"cog_1": 1})
        zero = score_whodas({item: 0 for item in ALL_WHODAS_ITEMS})
        self.assertEqual(zero.score_100, 0)
        self.assertFalse(zero.impaired)
        self.assertEqual(zero.answered, 12)
        self.assertEqual(len(zero.domain_scores), 6)

        half = score_whodas({item: 2 for item in ALL_WHODAS_ITEMS})
        self.assertEqual(half.score_100, 50)
        self.assertTrue(half.impaired)
        self.assertEqual(set(half.domain_scores.values()), {50})

        maxed = score_whodas({item: 4 for item in ALL_WHODAS_ITEMS})
        self.assertEqual(maxed.score_100, 100)
        self.assertEqual(maxed.raw_score, 48)
        with self.assertRaises(InvalidAssessmentAnswerError):
            score_whodas({**{item: 0 for item in ALL_WHODAS_ITEMS}, "cog_1": 7})

    def test_stressors_and_cultural_context_validation(self) -> None:
        tags = validate_stressors(["housing", "housing", "economic"])
        self.assertEqual(tags, ("housing", "economic"))
        with self.assertRaises(AssessmentError):
            validate_stressors(["not-a-tag"])
        allowed_tags = {item["id"] for item in stressor_tags()}
        self.assertEqual(len(allowed_tags), 8)
        context = validate_cultural_context(
            {"idioms": "  heaviness in chest  ", "supports": "", "norms": "family decides"}
        )
        self.assertEqual(context, {"idioms": "heaviness in chest", "norms": "family decides"})
        with self.assertRaises(AssessmentError):
            validate_cultural_context({"unknown": "x"})
        self.assertEqual(len(cultural_prompts()), 4)
        self.assertEqual(len(cross_cutting_domains()), 13)

    def test_acute_risk_signal_collects_and_dedupes(self) -> None:
        flagged, reasons = acute_risk_signal(
            explicit_flags=["Explicit safety flag", "Explicit safety flag"],
            dsm_risk_ids=["T-code self-harm risk check flagged"],
        )
        self.assertTrue(flagged)
        self.assertEqual(len(reasons), 2)
        empty_flag, empty_reasons = acute_risk_signal()
        self.assertFalse(empty_flag)
        self.assertEqual(empty_reasons, ())


class TrendTests(unittest.TestCase):
    def test_score_delta_directions_and_threshold(self) -> None:
        improving = score_delta(5, 3)
        self.assertEqual(improving["direction"], "improving")
        self.assertTrue(improving["meaningful"])
        self.assertEqual(improving["delta"], -2)
        self.assertIn("improvement", improving["wording"].lower())

        worsening = score_delta(2, 4)
        self.assertEqual(worsening["direction"], "worsening")
        self.assertIn("worsening", worsening["wording"].lower())

        stable = score_delta(3, 3)
        self.assertEqual(stable["direction"], "stable")
        self.assertFalse(stable["meaningful"])
        two_step = score_delta(3, 4, delta_threshold=2)
        self.assertFalse(two_step["meaningful"])

    def test_trend_summary_orders_baseline_latest_and_correlates_stressors(self) -> None:
        records = [
            make_record(kind="screening", timestamp="2026-01-03T10:00:00+00:00", instrument_id="phq2", score=3, max_score=6, stressors=["health"]),
            make_record(kind="screening", timestamp="2026-01-01T10:00:00+00:00", instrument_id="phq2", score=5, max_score=6, stressors=[]),
            make_record(kind="screening", timestamp="2026-01-02T10:00:00+00:00", instrument_id="phq2", score=4, max_score=6, stressors=["occupational"], notes="new shift"),
            make_record(kind="screening", timestamp="2026-01-04T10:00:00+00:00", instrument_id="gad2", score=1, max_score=6),
            {"instrument_id": "phq2", "score": "not-a-number"},
        ]
        summary = trend_summary(records, "phq2")
        self.assertEqual(summary["count"], 3)
        self.assertEqual([row["score"] for row in summary["series"]], [5, 4, 3])
        self.assertEqual(summary["baseline"]["score"], 5)
        self.assertEqual(summary["latest"]["score"], 3)
        self.assertEqual(len(summary["changes"]), 2)
        self.assertEqual(summary["overall"]["direction"], "improving")
        self.assertEqual(summary["overall"]["delta"], -2)
        correlations = summary["stressor_correlations"]
        self.assertTrue(any(item["stressor"] == "occupational" and item["direction"] == "improving" for item in correlations))
        self.assertTrue(any(item["stressor"] == "health" and item["direction"] == "improving" for item in correlations))

        stable_only = trend_summary(
            [
                make_record(kind="screening", timestamp="2026-02-01T00:00:00+00:00", instrument_id="phq2", score=2),
                make_record(kind="screening", timestamp="2026-02-02T00:00:00+00:00", instrument_id="phq2", score=2, stressors=["legal"]),
            ],
            "phq2",
        )
        self.assertFalse(stable_only["overall"]["meaningful"])
        self.assertEqual(stable_only["stressor_correlations"], [])

        self.assertEqual(summary["instrument_id"], "phq2")
        self.assertEqual(available_instruments(records), ("phq2", "gad2"))
        all_data = all_trends(records)
        self.assertEqual(set(all_data), {"phq2", "gad2"})
        empty = trend_summary([], "gad2")
        self.assertEqual(empty["count"], 0)
        self.assertIsNone(empty["overall"])


class EphemeralUIConstraintsTests(unittest.TestCase):
    def setUp(self) -> None:
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk cannot connect to a display: {exc}")
        self.root.withdraw()
        from mental_health_check.ui import create_app

        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self._tmp_vault = Path(self._tmp.name) / "vault.json"
        with mock.patch.dict(os.environ, {"MHC_VAULT_PATH": str(self._tmp_vault)}):
            self.app = create_app(self.root)
        self.root.update()

    def tearDown(self) -> None:
        if getattr(self, "app", None) is not None and not self.app.closed:
            self.app.close()

    def test_new_features_write_nothing_in_default_ephemeral_mode(self) -> None:
        app = self.app
        # Render screens before guarding because Tk itself may read resources.
        app.start_cross_cutting()
        self.root.update()
        for item_id in ALL_CC_ITEMS:
            app.set_cross_answer(item_id, 0)
        app.set_cross_answer("sui_2", 0)
        app.set_cross_answer("dep_1", 2)
        app.vault_path = str(Path(self._tmp_vault))
        self.root.update()

        real_open = builtins.open
        write_attempts: list[tuple[str, str]] = []

        def guarded_open(file, mode="r", *args, **kwargs):
            mode_text = str(mode)
            if any(flag in mode_text for flag in ("w", "a", "x", "+")):
                write_attempts.append((str(file), mode_text))
                raise AssertionError(f"Unexpected file write in ephemeral mode: {file!r}")
            return real_open(file, mode, *args, **kwargs)

        def blocked(name):
            def _fail(*args, **kwargs):
                raise AssertionError(f"Unexpected filesystem/network call in ephemeral mode: {name}")
            return _fail

        with mock.patch.object(builtins, "open", guarded_open), mock.patch.object(
            io, "open", guarded_open
        ), mock.patch.object(os, "mkdir", blocked("os.mkdir")), mock.patch.object(
            os, "makedirs", blocked("os.makedirs")
        ), mock.patch.object(Path, "write_text", blocked("Path.write_text")), mock.patch.object(
            Path, "write_bytes", blocked("Path.write_bytes")
        ):
            self.app.submit_cross_cutting()
            self.assertEqual(self.app.cc_result.elevated_domains, ("depression",))
            self.app.trigger_crisis("test reason")
            self.assertTrue(self.app.crisis_reasons)
            self.app.acknowledge_crisis()
            self.app.save_safety_plan()
        self.assertEqual(write_attempts, [])

        # Render the workbench outside the guard (Tk may read its own resources).
        app.open_disorder("adhd")
        self.root.update()
        for index in range(1, 7):
            app.toggle_dsm_item("A", f"a{index}", True)
        app.toggle_dsm_item("B", "onset12", True)
        app.set_dsm_value("C", True)
        app.set_dsm_value("D", True)
        app.set_dsm_gate("E", "another_mental_disorder", False, ["another_mental_disorder", "psychotic_episode"])
        app.set_dsm_gate("E", "psychotic_episode", False, ["another_mental_disorder", "psychotic_episode"])
        app.navigate("export")
        self.root.update()

        with mock.patch.object(builtins, "open", guarded_open), mock.patch.object(
            io, "open", guarded_open
        ), mock.patch.object(os, "mkdir", blocked("os.mkdir")), mock.patch.object(
            os, "makedirs", blocked("os.makedirs")
        ), mock.patch.object(Path, "write_text", blocked("Path.write_text")), mock.patch.object(
            Path, "write_bytes", blocked("Path.write_bytes")
        ):
            self.app.add_dsm_to_summary()
            data = self.app.build_report()
            self.assertEqual(data["metadata"]["privacy_mode"], "ephemeral")
            self.assertIn("ICD-10-CM code", self.app.render_report_preview("md"))
            self.app.render_report_preview("json")
            self.app.render_report_preview("pdf")
        self.assertEqual(write_attempts, [])
        self.assertEqual(app.store.mode, "ephemeral")
        self.assertGreaterEqual(len(app.store.records()), 1)
        self.assertEqual(len(app.all_dsm_entries()), 1)
        app.close()
        self.assertEqual(app.store.records(), [])
        self.assertFalse(Path(app.vault_path).exists())


if __name__ == "__main__":
    unittest.main()
