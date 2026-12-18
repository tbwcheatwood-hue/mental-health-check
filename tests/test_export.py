"""Offline clinician summary export tests (no display needed)."""

from __future__ import annotations

import builtins
import io
import json
import logging
import os
import re
import socket
import stat
import subprocess
import tempfile
import unittest
import urllib.request
import webbrowser
from pathlib import Path
from unittest import mock

from mental_health_check.reports import (
    FOOTER_LOCAL,
    FOOTER_SCOPE,
    ReportError,
    build_report_data,
    json_from_data,
    markdown_from_data,
    preview_lines,
    render_report,
    write_report,
)
from mental_health_check.reports.report import _wrap_lines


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

    def test_empty_and_invalid_paths_raise_report_error(self) -> None:
        data = build_report_data({})
        for bad in ("", "   ", None, "."):
            with self.subTest(path=bad):
                with self.assertRaises(ReportError):
                    write_report(bad, "md", data)

    def test_build_and_render_make_no_file_or_network_calls(self) -> None:
        real_open = builtins.open
        real_os_open = os.open
        writes: list[str] = []

        def guarded_open(file, mode="r", *args, **kwargs):
            mode_text = str(mode)
            if any(flag in mode_text for flag in ("w", "a", "x", "+")):
                writes.append(str(file))
                raise AssertionError(f"Unexpected report write: {file!r}")
            return real_open(file, mode, *args, **kwargs)

        def guarded_os_open(path, flags, *args, **kwargs):
            if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND):
                writes.append(str(path))
                raise AssertionError(f"Unexpected report os.open write: {path!r}")
            return real_os_open(path, flags, *args, **kwargs)

        def blocked(name):
            def _fail(*args, **kwargs):
                raise AssertionError(f"Unexpected report call: {name}")
            return _fail

        context = sample_context()
        with mock.patch.object(builtins, "open", guarded_open), mock.patch.object(
            io, "open", guarded_open
        ), mock.patch.object(os, "open", guarded_os_open), mock.patch.object(
            Path, "write_text", blocked("Path.write_text")
        ), mock.patch.object(
            Path, "write_bytes", blocked("Path.write_bytes")
        ), mock.patch.object(
            os, "mkdir", blocked("os.mkdir")
        ), mock.patch.object(
            os, "replace", blocked("os.replace")
        ), mock.patch.object(
            socket, "socket", blocked("socket.socket")
        ), mock.patch.object(
            socket, "create_connection", blocked("socket.create_connection")
        ), mock.patch.object(
            urllib.request, "urlopen", blocked("urllib.request.urlopen")
        ), mock.patch.object(
            webbrowser, "open", blocked("webbrowser.open")
        ), mock.patch.object(
            subprocess, "Popen", blocked("subprocess.Popen")
        ), mock.patch.object(
            logging.Logger, "_log", blocked("logging.Logger._log")
        ):
            data = build_report_data(context)
            markdown_from_data(data)
            json_from_data(data)
            render_report(data, "md")
            render_report(data, "json")
            render_report(data, "pdf")
        self.assertEqual(writes, [])

    def test_written_files_are_private_and_temp_removed_on_failure(self) -> None:
        data = build_report_data(sample_context())
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            target = write_report(base / "summary.md", "md", data)
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)
            self.assertEqual([item.name for item in base.iterdir()], ["summary.md"])
            with mock.patch.object(os, "replace", side_effect=OSError("disk full")):
                with self.assertRaises(ReportError):
                    write_report(base / "failed.md", "md", data)
            self.assertEqual([item.name for item in base.iterdir()], ["summary.md"])

    def test_long_words_are_wrapped_without_loss(self) -> None:
        word = "q" * 250
        lines = _wrap_lines("prefix " + word + " suffix", width=40)
        self.assertTrue(all(len(line) <= 40 for line in lines))
        self.assertEqual("".join(lines).replace(" ", ""), "prefix" + word + "suffix")
        self.assertEqual("".join(lines).count("q"), 250)

    def test_markdown_neutralizes_html_links_formulas_and_structure_injection(self) -> None:
        context = {
            "notes": '=HYPERLINK("http://evil","click")\n# Injected heading\n## Another\n- fake bullet\n<script>alert(1)</script>',
            "screeners": [
                {
                    "instrument_id": "phq2",
                    "name": "Dep ### injected\n## Heading",
                    "score": 1,
                    "max_score": 6,
                    "item_endorsements": ["[link](http://evil) *bold* _under_ `code`"],
                }
            ],
            "cross_cutting": {
                "answered": 1,
                "total": 1,
                "domains": [
                    {"name": "Dep | <b>x</b> | [y](z)", "score": 1, "max_score": 2, "elevated": False}
                ],
            },
            "cultural_context": {"idioms": "<img src=x onerror=alert(1)>", "empty": "  "},
        }
        data = build_report_data(context)
        md = markdown_from_data(data)
        self.assertNotIn("<script>", md)
        self.assertNotIn("<b>", md)
        self.assertIn("\\<img src=x onerror=alert(1)\\>", md)
        self.assertIsNone(re.search(r"(?<!\\)<(?:img|script|b)\b", md))
        self.assertNotIn("\n# Injected heading", md)
        self.assertNotIn("\n## Another", md)
        self.assertIn("\\# Injected heading", md)
        self.assertIn("'=HYPERLINK", md)
        self.assertIn("\\[link\\]", md)
        self.assertIn("Dep \\| \\<b\\>x\\</b\\> \\| \\[y\\]", md)
        self.assertNotIn("empty", data["cultural_context"])
        # Structural headings from the report itself are unchanged.
        self.assertTrue(md.startswith("# Clinician Prep Summary"))
        self.assertIn("\n## Completed Screening Screens\n", md)
        self.assertIn("Not a diagnosis.", "\n".join(md.splitlines()[:8]))

    def test_json_escapes_html_and_survives_weird_values(self) -> None:
        context = {
            "notes": '<script>alert("x")</script> & "quoted"',
            "screeners": [
                {
                    "instrument_id": "phq2",
                    "score": float("nan"),
                    "inf": float("inf"),
                    "object": {1, 2},
                    "nested": {"bad": float("-inf")},
                }
            ],
            "stressors": "not-a-list",
            "cultural_context": "not-a-mapping",
        }
        data = build_report_data(context)
        raw = json_from_data(data)
        self.assertNotIn("<script>", raw)
        self.assertNotIn("</script>", raw)
        self.assertIn("\\u003cscript\\u003e", raw)
        parsed = json.loads(raw)
        self.assertEqual(parsed["notes"], '<script>alert("x")</script> & "quoted"')
        self.assertIsNone(parsed["screeners"][0]["score"])
        self.assertIsNone(parsed["screeners"][0]["inf"])
        self.assertIsNone(parsed["screeners"][0]["nested"]["bad"])
        self.assertEqual(parsed["stressors"], [])
        self.assertEqual(parsed["cultural_context"], {})
        # Rendering raw data with NaN still produces valid strict JSON.
        self.assertEqual(json_from_data({"value": float("nan")}) is not None, True)
        json.loads(json_from_data({"value": float("nan")}))

    def test_pdf_escapes_controls_and_parentheses_in_user_content(self) -> None:
        data = build_report_data(
            {
                "notes": "close ) open ( backslash \\ newline\x00null\x07bell </script>",
                "screeners": [{"instrument_id": "phq2", "name": "bad ) ( name", "score": 1}],
            }
        )
        pdf = render_report(data, "pdf")
        self.assertTrue(pdf.startswith(b"%PDF-"))
        self.assertTrue(pdf.rstrip().endswith(b"%%EOF"))
        self.assertNotIn(b"\x00", pdf)
        self.assertNotIn(b"\x07", pdf)
        self.assertIn(b"\\)", pdf)
        self.assertIn(b"\\(", pdf)
        self.assertIn(b"Not a diagnosis", pdf)

    def test_malformed_context_types_and_formats_do_not_crash(self) -> None:
        data = build_report_data(
            {
                "cross_cutting": "bad",
                "whodas": [1, 2],
                "safety_plan": 42,
                "screeners": "bad",
                "dsm_entries": {"x": 1},
                "generated_at": None,
            }
        )
        self.assertIsNone(data["cross_cutting"])
        self.assertIsNone(data["whodas"])
        self.assertIsNone(data["safety_plan"])
        for fmt in ("md", "markdown", "json", "pdf"):
            self.assertTrue(render_report(data, fmt))
        for bad_format in (None, 123, "", "exe"):
            with self.assertRaises(ReportError):
                render_report(data, bad_format)  # type: ignore[arg-type]
        with self.assertRaises(ReportError):
            preview_lines(data, None)  # type: ignore[arg-type]

    def test_markdown_escapes_metadata_fields(self) -> None:
        data = build_report_data({})
        data["metadata"]["notice"] = "<b>bad</b>"
        data["metadata"]["scope"] = "[link](http://evil)"
        md = markdown_from_data(data)
        self.assertNotIn("<b>bad</b>", md)
        self.assertNotIn("[link](http://evil)", md)
        self.assertIn("\\<b\\>bad\\</b\\>", md)

    def test_nul_path_is_rejected_without_side_effects(self) -> None:
        data = build_report_data({})
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            for bad in ("bad\x00name.md", Path(str(base / "x\x00y.md"))):
                with self.subTest(bad=bad):
                    with self.assertRaises(ReportError):
                        write_report(bad, "md", data)
            self.assertEqual(list(base.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
