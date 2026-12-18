"""Tests for the DSM-5-TR structured reference engine (no display needed)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from mental_health_check import dsm
from mental_health_check.adaptive import cross_cutting_domains


def _adhd_answers(items: int, *, age: int | None) -> dict:
    answers = {
        "A": [f"a{index}" for index in range(1, items + 1)],
        "B": ["onset12"],
        "C": True,
        "D": True,
        "E": {"another_mental_disorder": False, "psychotic_episode": False},
    }
    return answers


class SchemaIntegrityTests(unittest.TestCase):
    def test_schema_has_22_chapters_and_clean_integrity(self) -> None:
        bundle = dsm.load_schema_bundle()
        self.assertEqual(len(bundle.chapters), 22)
        self.assertEqual(dsm.validate_schema(), [])
        self.assertEqual(
            [chapter["id"] for chapter in bundle.chapters],
            [
                "neurodevelopmental",
                "schizophrenia_spectrum",
                "bipolar_related",
                "depressive",
                "anxiety",
                "ocd_related",
                "trauma_stressor",
                "dissociative",
                "somatic_symptom",
                "feeding_eating",
                "elimination",
                "sleep_wake",
                "sexual_dysfunctions",
                "gender_dysphoria",
                "disruptive_impulse_conduct",
                "substance_addictive",
                "neurocognitive",
                "personality",
                "paraphilic",
                "other_mental",
                "medication_induced",
                "other_conditions",
            ],
        )
        self.assertGreaterEqual(len(bundle.disorders), 60)
        # Every chapter has at least one entry.
        for chapter in bundle.chapters:
            with self.subTest(chapter=chapter["id"]):
                self.assertTrue(bundle.disorders_in_chapter(chapter["id"]))

    def test_cross_cutting_domains_cover_13_core_domains(self) -> None:
        ids = [domain["id"] for domain in cross_cutting_domains()]
        self.assertEqual(
            ids,
            [
                "depression",
                "anger",
                "mania",
                "anxiety",
                "somatic",
                "suicidal_ideation",
                "psychosis",
                "sleep",
                "memory",
                "repetitive_thoughts",
                "dissociation",
                "personality",
                "substance",
            ],
        )

    def test_no_pdf_or_attachment_folder_is_shipped(self) -> None:
        root = Path(__file__).resolve().parents[1]
        self.assertFalse(any(root.rglob("*.pdf")))
        for path in root.rglob("*"):
            self.assertNotEqual(path.name, ".cloud-attachments")
        schemas = (root / "mental_health_check" / "data" / "dsm_schemas.json").read_text(
            encoding="utf-8"
        )
        self.assertIn("not a diagnostic authority", schemas)
        self.assertNotIn("diagnostic criteria", schemas.lower())

    def test_section_iii_reference_and_z_codes_exist(self) -> None:
        bundle = dsm.load_schema_bundle()
        self.assertTrue(bundle.disorder("alt_trait_model")["section_iii"])
        z_entries = [item for item in bundle.disorders if item.get("z_code")]
        self.assertGreaterEqual(len(z_entries), 5)
        for entry in z_entries:
            with self.subTest(entry=entry["id"]):
                self.assertEqual(entry["chapter"], "other_conditions")
        self.assertTrue(bundle.disorder("t_self_harm")["risk_signal"])
        self.assertTrue(bundle.disorder("r_suicidal_ideation")["risk_signal"])


class SearchTests(unittest.TestCase):
    def test_search_by_name_code_keyword_chapter_and_age(self) -> None:
        by_name = dsm.search_disorders("attention-deficit")
        self.assertIn("adhd", [item["id"] for item in by_name])
        by_code = dsm.search_disorders("F31.81")
        self.assertEqual([item["id"] for item in by_code], ["bipolar_ii"])
        by_keyword = dsm.search_disorders("worry")
        ids = {item["id"] for item in by_keyword}
        self.assertTrue({"gad", "social_anxiety"} <= ids or "gad" in ids)
        by_chapter = dsm.search_disorders("", chapter_id="depressive")
        self.assertTrue(by_chapter)
        self.assertTrue(all(item["chapter"] == "depressive" for item in by_chapter))
        older = dsm.search_disorders("", age_group="older_adult")
        self.assertTrue(older)
        self.assertTrue(all(item["age_group"] == "older_adult" for item in older))
        flagged = dsm.search_disorders("", flag_filter="flagged")
        self.assertTrue(flagged)
        self.assertTrue(all(item["flag"] for item in flagged))
        with_screener = dsm.search_disorders("", screener_match=True)
        self.assertIn("mdd", [item["id"] for item in with_screener])
        self.assertIn("gad", [item["id"] for item in with_screener])

    def test_chapter_tree_groups_disorders(self) -> None:
        tree = dsm.chapter_tree()
        self.assertEqual(len(tree), 22)
        neuro = next(item for item in tree if item["id"] == "neurodevelopmental")
        self.assertIn("adhd", [item["id"] for item in neuro["disorders"]])

    def test_multi_word_query_requires_all_terms(self) -> None:
        both = dsm.search_disorders("bipolar manic")
        self.assertIn("bipolar_i", [item["id"] for item in both])
        self.assertNotIn("gad", [item["id"] for item in both])


class CodeResolutionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.bundle = dsm.load_schema_bundle()
        self.adhd = self.bundle.disorder("adhd")
        self.mdd = self.bundle.disorder("mdd")
        self.anorexia = self.bundle.disorder("anorexia")

    def test_subtype_changes_icd_code(self) -> None:
        base = dsm.resolve_icd10(self.adhd)
        self.assertEqual(base["effective_code"], "F90.0")
        combined = dsm.resolve_icd10(self.adhd, subtype_id="combined")
        self.assertEqual(combined["effective_code"], "F90.2")
        hyper = dsm.resolve_icd10(self.adhd, subtype_id="hyperactive")
        self.assertEqual(hyper["effective_code"], "F90.1")
        with self.assertRaises(dsm.CodeResolutionError):
            dsm.resolve_icd10(self.adhd, subtype_id="not-a-subtype")
        self.assertEqual(
            dsm.resolve_icd10(self.anorexia, subtype_id="binge_purging")["effective_code"],
            "F50.02",
        )

    def test_other_specified_requires_reason_and_uses_code(self) -> None:
        with self.assertRaises(dsm.CodeResolutionError):
            dsm.resolve_icd10(self.mdd, modifier="other_specified")
        resolved = dsm.resolve_icd10(
            self.mdd, modifier="other_specified", reason="Recurrent brief depression-like episodes"
        )
        self.assertEqual(resolved["effective_code"], "F32.89")
        unspecified = dsm.resolve_icd10(self.mdd, modifier="unspecified")
        self.assertEqual(unspecified["effective_code"], "F32.9")
        with self.assertRaises(dsm.CodeResolutionError):
            dsm.resolve_icd10(self.mdd, modifier="made_up")

    def test_subtypes_are_single_and_specifiers_validate(self) -> None:
        self.assertEqual(dsm.resolve_subtype(self.adhd, "combined"), "combined")
        self.assertIsNone(dsm.resolve_subtype(self.adhd, None))
        spec = dsm.resolve_specifiers(
            self.mdd, {"features": ["anxious", "seasonal"], "severity": ["moderate"]}
        )
        self.assertEqual(spec["features"], ("anxious", "seasonal"))
        self.assertEqual(spec["severity"], ("moderate",))
        # A single-choice specifier group rejects two choices.
        with self.assertRaises(dsm.CodeResolutionError):
            dsm.resolve_specifiers(self.mdd, {"severity": ["mild", "severe"]})
        with self.assertRaises(dsm.CodeResolutionError):
            dsm.resolve_specifiers(self.mdd, {"unknown_group": ["x"]})
        with self.assertRaises(dsm.CodeResolutionError):
            dsm.resolve_specifiers(self.mdd, {"severity": ["not_an_option"]})
        # Flat lists also work and still enforce single-choice groups.
        flat = dsm.resolve_specifiers(self.mdd, ["anxious", "seasonal"])
        self.assertEqual(flat["features"], ("anxious", "seasonal"))


class EvaluatorTests(unittest.TestCase):
    def test_empty_answers_are_unchecked_never_counted_as_zero(self) -> None:
        result = dsm.evaluate_disorder("adhd", {})
        self.assertEqual(result.status, "unchecked")
        self.assertTrue(result.provisional)
        self.assertEqual(result.criterion("A").status, "unchecked")
        self.assertEqual(result.criterion("A").met_count, 0)
        self.assertEqual(result.criterion("A").min_count, 6)

    def test_age_adjusted_adhd_threshold(self) -> None:
        child_five = dsm.evaluate_disorder("adhd", _adhd_answers(5, age=16), age=16)
        self.assertEqual(child_five.criterion("A").status, "partial")
        self.assertEqual(child_five.criterion("A").min_count, 6)
        self.assertNotEqual(child_five.status, "meets_threshold")
        self.assertTrue(child_five.provisional)

        adult_five = dsm.evaluate_disorder("adhd", _adhd_answers(5, age=17), age=17)
        self.assertEqual(adult_five.criterion("A").status, "met")
        self.assertEqual(adult_five.criterion("A").min_count, 5)
        self.assertEqual(adult_five.status, "meets_threshold")
        self.assertFalse(adult_five.provisional)

        child_six = dsm.evaluate_disorder("adhd", _adhd_answers(6, age=16), age=16)
        self.assertEqual(child_six.status, "meets_threshold")

    def test_required_core_items_and_clinical_significance_gate(self) -> None:
        # MDD needs five of nine items and at least one core item.
        answers = {
            "A": ["weight", "sleep", "fatigue", "worthless", "concentration"],
            "B": True,
            "C": {
                "substance_or_medication": False,
                "another_medical_condition": False,
                "bipolar_or_psychotic": False,
            },
        }
        no_core = dsm.evaluate_disorder("mdd", answers)
        self.assertEqual(no_core.criterion("A").status, "partial")
        self.assertNotEqual(no_core.status, "meets_threshold")

        answers["A"] = ["depressed_mood", "sleep", "fatigue", "worthless", "concentration"]
        met = dsm.evaluate_disorder("mdd", answers)
        self.assertEqual(met.criterion("A").status, "met")
        self.assertEqual(met.status, "meets_threshold")

        answers["B"] = False
        no_impairment = dsm.evaluate_disorder("mdd", answers)
        self.assertEqual(no_impairment.criterion("B").status, "not_met")
        self.assertEqual(no_impairment.status, "partial")

    def test_duration_rule_partial_then_met(self) -> None:
        base = {
            "A": True,
            "B": True,
            "C": True,
            "D": {"bipolar_disorder": False, "substance_or_medication": False, "another_medical_condition": False},
        }
        # Use a disorder with an explicit duration criterion: generalized anxiety.
        gad_answers = {
            "A": 3,
            "B": ["restless", "fatigue", "concentration"],
            "C": True,
            "D": {"substance_or_medication": False, "another_medical_condition": False},
        }
        short = dsm.evaluate_disorder("gad", gad_answers)
        self.assertEqual(short.criterion("A").status, "partial")
        self.assertTrue(short.provisional)
        gad_answers["A"] = 6
        long = dsm.evaluate_disorder("gad", gad_answers)
        self.assertEqual(long.criterion("A").status, "met")
        self.assertEqual(long.status, "meets_threshold")
        self.assertFalse(long.provisional)
        # Unrelated sanity check on generic required criteria.
        self.assertTrue(base["A"])

    def test_exclusion_gate_excludes_and_pending_gate_is_partial(self) -> None:
        answers = _adhd_answers(6, age=20)
        answers["E"] = {"another_mental_disorder": True, "psychotic_episode": False}
        excluded = dsm.evaluate_disorder("adhd", answers, age=20)
        self.assertEqual(excluded.status, "excluded")
        self.assertIn("E", excluded.excluded_by)
        self.assertFalse(excluded.provisional)

        answers["E"] = {"another_mental_disorder": False}
        pending = dsm.evaluate_disorder("adhd", answers, age=20)
        self.assertEqual(pending.criterion("E").status, "partial")
        self.assertEqual(pending.status, "partial")
        self.assertTrue(pending.provisional)

    def test_multi_setting_rule(self) -> None:
        answers = _adhd_answers(6, age=20)
        answers["C"] = False
        one_setting = dsm.evaluate_disorder("adhd", answers, age=20)
        self.assertEqual(one_setting.criterion("C").status, "not_met")
        answers["C"] = ["home", "school"]
        two_settings = dsm.evaluate_disorder("adhd", answers, age=20)
        self.assertEqual(two_settings.criterion("C").status, "met")

    def test_modifiers_and_recording_label(self) -> None:
        answers = _adhd_answers(6, age=20)
        provisional = dsm.evaluate_disorder("adhd", answers, age=20, modifier="provisional")
        self.assertTrue(provisional.provisional)
        self.assertIn("provisional", provisional.label.lower())

        other = dsm.evaluate_disorder(
            "mdd",
            {"A": ["depressed_mood", "sleep", "fatigue", "worthless", "concentration"], "B": True, "C": {"substance_or_medication": False, "another_medical_condition": False, "bipolar_or_psychotic": False}},
            modifier="other_specified",
            reason="Symptoms below duration threshold",
        )
        self.assertEqual(other.icd10_code, "F32.89")
        self.assertEqual(other.reason, "Symptoms below duration threshold")
        self.assertEqual(other.code_error, None)

        error = dsm.evaluate_disorder("mdd", {}, modifier="other_specified")
        self.assertIsNotNone(error.code_error)

        unspecified = dsm.evaluate_disorder("mdd", modifier="unspecified")
        self.assertEqual(unspecified.modifier, "unspecified")

    def test_screener_hints_are_verified_not_auto_checked(self) -> None:
        hints = dsm.screener_hints("mdd", "phq2", (2, 0))
        self.assertIn("A", hints)
        self.assertEqual(hints["A"]["items"], ["anhedonia"])
        self.assertIn("verify clinically", hints["A"]["note"].lower())
        none = dsm.screener_hints("mdd", "phq2", (0, 0))
        self.assertEqual(none, {})
        result = dsm.evaluate_disorder("mdd", {})
        self.assertEqual(result.criterion("A").status, "unchecked")


class DifferentialTests(unittest.TestCase):
    def test_required_comparison_matrix_pairs(self) -> None:
        groups = [
            ["adhd", "asd", "gad", "bipolar_i", "ptsd"],
            ["mdd", "bipolar_ii", "prolonged_grief"],
            ["ocd", "asd"],
            ["gad", "medication_induced_akathisia"],
        ]
        for ids in groups:
            with self.subTest(ids=ids):
                matrix = dsm.differential_matrix(ids)
                self.assertEqual(len(matrix["columns"]), len(ids))
                self.assertEqual(len(matrix["comparisons"]), len(ids) * (len(ids) - 1) // 2)
                for comparison in matrix["comparisons"]:
                    self.assertTrue(comparison["distinguish"])
                    self.assertNotIn("No direct comparison is mapped", comparison["distinguish"])

    def test_risk_and_context_reference_flags(self) -> None:
        flags = dsm.reference_flags(dsm.load_schema_bundle().disorder("schizophrenia"))
        self.assertTrue(flags["flag"])
        self.assertIn("suicid", flags["risk"].lower())
        self.assertTrue(flags["comorbidity"])
        self.assertTrue(flags["culture"])
        self.assertTrue(flags["sex_gender"])


class LocalPDFIndexTests(unittest.TestCase):
    def test_validate_pdf_path_rejects_bad_paths_and_accepts_pdf_header(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            missing = base / "missing.pdf"
            with self.assertRaises(dsm.PDFIndexError):
                dsm.validate_pdf_path(missing)
            text = base / "notes.txt"
            text.write_text("%PDF-1.4", encoding="utf-8")
            with self.assertRaises(dsm.PDFIndexError):
                dsm.validate_pdf_path(text)
            fake = base / "not-a-pdf.pdf"
            fake.write_text("hello", encoding="utf-8")
            with self.assertRaises(dsm.PDFIndexError):
                dsm.validate_pdf_path(fake)
            valid = base / "manual.pdf"
            valid.write_bytes(b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n")
            self.assertEqual(dsm.validate_pdf_path(valid), valid.resolve())
            with self.assertRaises(dsm.PDFIndexError):
                dsm.validate_pdf_path("")

    def test_save_load_index_and_page_lookup(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            target = Path(raw) / "dsm_pdf_index.json"
            dsm.save_pdf_index("/home/user/manual.pdf", {"adhd": 58, "mdd": 183}, path=target)
            loaded = dsm.load_pdf_index(target)
            self.assertEqual(loaded["pdf_path"], "/home/user/manual.pdf")
            self.assertEqual(dsm.page_for(loaded, "adhd"), 58)
            self.assertIsNone(dsm.page_for(loaded, "gad"))
            with self.assertRaises(dsm.PDFIndexError):
                dsm.save_pdf_index("/x.pdf", {"adhd": 0}, path=target)
            with self.assertRaises(dsm.PDFIndexError):
                dsm.save_pdf_index("/x.pdf", {"adhd": True}, path=target)
            self.assertFalse(dsm.load_pdf_index(Path(raw) / "absent.json")["pages"])

    def test_text_scan_sees_plain_stream_terms(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            pdf = Path(raw) / "sample.pdf"
            pdf.write_bytes(
                b"%PDF-1.4\n1 0 obj\n<< /Length 44 >>\nstream\nBT (Attention-Deficit Hyperactivity) Tj ET\nendstream\nendobj\n%%EOF\n"
            )
            found = dsm.find_terms_in_pdf(pdf, ["Attention-Deficit", "Schizophrenia"])
            self.assertTrue(found["Attention-Deficit"])
            self.assertFalse(found["Schizophrenia"])
            self.assertTrue(dsm.extract_pdf_text_chunks(pdf))


if __name__ == "__main__":
    unittest.main()
