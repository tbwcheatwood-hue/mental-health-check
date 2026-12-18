"""Offline clinician summary export tests (no display needed)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from mental_health_check.reports import (
    FOOTER_LOCAL,
    FOOTER_SCOPE,
    ReportError,
    build_report_data,
    json_from_data,
    markdown_from_data,
    render_report,
    write_report,
)


def sample_context() -> dict:
    return {
        "generated_at": "2026-12-18T12:00:00+00:00",
        "privacy_mode": "ephemeral",
        "screeners": [
            {
                "instrument_id": "phq2",
                "name": "Depression screen (PHQ-2)",
                "completed_at": "2026-12-18T11:55:00+00:00",
                "score": 4,
                "max_score": 6,
                "threshold": 3,
                "at_or_above_threshold": True,
                "answers": [1, 3],
                "item_endorsements": [
                    "1. Little interest or pleasure in doing things — Several days = 1",
                    "2. Feeling down, depressed, or hopeless — Nearly every day = 3",
                    "Total = 1 + 3 = 4 out of 6.",
                ],
            }
        ],
        "cross_cutting": {
            "answered": 26,
            "total": 26,
            "acute_risk": False,
            "recommended_screeners": ["phq2"],
            "domains": [
                {"id": "depression", "name": "Depression", "score": 6, "max_score": 8, "elevated": True},
                {"id": "anxiety", "name": "Anxiety", "score": 1, "max_score": 8, "elevated": False},
            ],
        },
        "whodas": {
            "score_100": 50,
            "threshold": 25,
            "impaired": True,
            "domain_scores": {"cognition": 50, "mobility": 50},
        },
        "stressors": ["occupational", "bereavement"],
        "cultural_context": {"idioms": "feeling heavy in the chest", "supports": "sister and faith group"},
        "notes": "Worse since shift change.",
        "medication_or_routine_note": "Sleep routine changes; no medication advice.",
        "dsm_entries": [
            {
                "disorder_id": "mdd",
                "disorder_name": "Major Depressive Disorder",
                "status": "meets_threshold",
                "provisional": False,
                "modifier": "provisional",
                "icd10_code": "F32.9",
                "icd10_notes": "Code by episode severity and features.",
                "subtype_id": None,
                "specifiers": {"severity": ["moderate"]},
                "reason": None,
                "label": "Major Depressive Disorder — provisional evaluation",
                "criteria": [
                    {"id": "A", "status": "met", "detail": "5/5 needed; 5/9 checked"},
                    {"id": "B", "status": "met", "detail": "distress or impairment confirmed"},
                    {"id": "C", "status": "unchecked", "detail": "rule-outs not yet reviewed"},
                ],
                "differential_questions": [
                    "Compare Major Depressive Disorder with Bipolar II Disorder: ask about past hypomanic episodes."
                ],
            }
        ],
        "safety_plan": {"warning_signs": "withdrawing from friends", "coping_strategies": "call my sister"},
        "crisis_flags": ["An acute safety item was endorsed on the screening screen."],
    }


class ReportContentTests(unittest.TestCase):
    def test_build_report_data_adds_local_non_diagnostic_metadata(self) -> None:
        data = build_report_data(sample_context())
        meta = data["metadata"]
        self.assertEqual(meta["generated_at"], "2026-12-18T12:00:00+00:00")
        self.assertTrue(meta["local_only"])
        self.assertIn(FOOTER_LOCAL, meta["footer"])
        self.assertIn(FOOTER_SCOPE, meta["footer"])
        self.assertEqual(data["metadata"]["privacy_mode"], "ephemeral")
        self.assertEqual(data["differential_questions"], [
            "Compare Major Depressive Disorder with Bipolar II Disorder: ask about past hypomanic episodes."
        ])

    def test_markdown_contains_all_required_sections_and_footer(self) -> None:
        data = build_report_data(sample_context())
        md = markdown_from_data(data)
        for needle in (
            "# Clinician Prep Summary",
            "Depression screen (PHQ-2)",
            "Raw score: 4 / 6",
            "Answers: Q1=1, Q2=3",
            "Item endorsements",
            "13-Domain Cross-Cutting Profile",
            "Depression",
            "Functional Impact (WHODAS-style)",
            "50 out of 100",
            "Stressor tags: occupational, bereavement",
            "Cultural context prompts",
            "feeling heavy in the chest",
            "DSM-5-TR Reference Checkpoints (Not a Diagnosis)",
            "Major Depressive Disorder",
            "F32.9",
            "severity: moderate",
            "Criterion A: met",
            "Differential question:",
            "Personal Safety Plan",
            "Safety Flags",
            FOOTER_LOCAL,
            FOOTER_SCOPE,
        ):
            with self.subTest(needle=needle):
                self.assertIn(needle, md)

    def test_json_is_valid_and_carries_metadata_and_entries(self) -> None:
        data = build_report_data(sample_context())
        parsed = json.loads(json_from_data(data))
        self.assertEqual(parsed["report_version"], 1)
        self.assertTrue(parsed["metadata"]["local_only"])
        self.assertEqual(parsed["screeners"][0]["score"], 4)
        self.assertEqual(parsed["dsm_entries"][0]["icd10_code"], "F32.9")
        self.assertIn("screening", json_from_data(data).lower())

    def test_pdf_is_valid_minimal_pdf_with_footer(self) -> None:
        data = build_report_data(sample_context())
        pdf = render_report(data, "pdf")
        self.assertIsInstance(pdf, bytes)
        self.assertTrue(pdf.startswith(b"%PDF-"))
        self.assertTrue(pdf.rstrip().endswith(b"%%EOF"))
        self.assertIn(b"Generated locally on this device", pdf)
        self.assertIn(b"Not a diagnosis", pdf)
        self.assertIn(b"xref", pdf)
        self.assertIn(b"/Root 1 0 R", pdf)
        # Special characters in user text must not break PDF syntax.
        weird = build_report_data({"notes": "line with (parens) and \\ backslash — dash"})
        pdf2 = render_report(weird, "pdf")
        self.assertTrue(pdf2.startswith(b"%PDF-"))
        self.assertTrue(pdf2.rstrip().endswith(b"%%EOF"))

    def test_empty_report_renders_cleanly(self) -> None:
        data = build_report_data({})
        self.assertIn("No screening screen has been completed.", markdown_from_data(data))
        self.assertIn("No cross-cutting check has been completed.", markdown_from_data(data))
        self.assertIn("No functional impact check has been completed.", markdown_from_data(data))
        self.assertIn("No DSM-5-TR reference entries were added.", markdown_from_data(data))
        pdf = render_report(data, "pdf")
        self.assertTrue(pdf.startswith(b"%PDF-"))
        self.assertFalse(isinstance(render_report(data, "json"), bytes))


class ReportWriteTests(unittest.TestCase):
    def test_no_files_written_until_explicit_write(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            data = build_report_data(sample_context())
            render_report(data, "md")
            render_report(data, "json")
            render_report(data, "pdf")
            self.assertEqual(list(base.iterdir()), [])
            md_path = write_report(base / "summary", "md", data)
            json_path = write_report(base / "summary", "json", data)
            pdf_path = write_report(base / "summary", "pdf", data)
            self.assertEqual(md_path.suffix, ".md")
            self.assertEqual(json_path.suffix, ".json")
            self.assertEqual(pdf_path.suffix, ".pdf")
            self.assertIn("Clinician Prep Summary", md_path.read_text(encoding="utf-8"))
            self.assertEqual(json.loads(json_path.read_text(encoding="utf-8"))["report_version"], 1)
            self.assertTrue(pdf_path.read_bytes().startswith(b"%PDF-"))
            self.assertEqual(len(list(base.iterdir())), 3)

    def test_unsupported_format_raises(self) -> None:
        data = build_report_data({})
        with self.assertRaises(ReportError):
            render_report(data, "docx")
        with tempfile.TemporaryDirectory() as raw:
            with self.assertRaises(ReportError):
                write_report(Path(raw) / "x", "docx", data)
            self.assertEqual(list(Path(raw).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
