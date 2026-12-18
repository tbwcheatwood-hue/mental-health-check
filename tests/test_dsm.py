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
        self.assertEqual(no_impairment.status, "not_met")
        self.assertFalse(no_impairment.provisional)
        self.assertEqual(no_impairment.unmet, ("B",))
        self.assertEqual(no_impairment.pending, ())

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
        answers["C"] = ["home"]
        self.assertEqual(
            dsm.evaluate_disorder("adhd", answers, age=20).criterion("C").status,
            "partial",
        )
        answers["C"] = {"home": True, "school": True, "work": False}
        self.assertEqual(
            dsm.evaluate_disorder("adhd", answers, age=20).criterion("C").status,
            "met",
        )
        answers["C"] = "home, school"
        self.assertEqual(
            dsm.evaluate_disorder("adhd", answers, age=20).criterion("C").status,
            "met",
        )
        answers["C"] = True
        self.assertEqual(
            dsm.evaluate_disorder("adhd", answers, age=20).criterion("C").status,
            "met",
        )
        answers["C"] = None
        self.assertEqual(
            dsm.evaluate_disorder("adhd", answers, age=20).criterion("C").status,
            "unchecked",
        )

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

    def test_explicit_empty_symptom_answers_are_not_met_not_unchecked(self) -> None:
        self.assertEqual(
            dsm.evaluate_disorder("mdd", {"A": []}).criterion("A").status,
            "not_met",
        )
        self.assertEqual(
            dsm.evaluate_disorder("mdd", {"A": {}}).criterion("A").status,
            "not_met",
        )
        self.assertEqual(
            dsm.evaluate_disorder("mdd", {"A": {"depressed_mood": False}}).criterion("A").status,
            "not_met",
        )
        # Missing answers stay unchecked so untouched criteria are not marked absent.
        self.assertEqual(
            dsm.evaluate_disorder("mdd", {}).criterion("A").status,
            "unchecked",
        )
        adhd = _adhd_answers(0, age=20)
        adhd["A"] = []
        self.assertEqual(
            dsm.evaluate_disorder("adhd", adhd, age=20).criterion("A").status,
            "not_met",
        )

    def test_required_counts_are_whole_numbers_and_respect_min_age(self) -> None:
        custom = {
            "id": "custom_required",
            "name": "Custom required count",
            "icd10_code": "F00.0",
            "criteria": [
                {"id": "A", "kind": "required", "min_count": 2, "min_age": 6},
            ],
        }
        self.assertEqual(
            dsm.evaluate_disorder(custom, {"A": 3}, age=None).criterion("A").status,
            "unchecked",
        )
        self.assertEqual(
            dsm.evaluate_disorder(custom, {"A": 3}, age=5).criterion("A").status,
            "not_met",
        )
        self.assertEqual(
            dsm.evaluate_disorder(custom, {"A": 3}, age=6).criterion("A").status,
            "met",
        )
        for bad in (3.7, 1.5):
            with self.subTest(bad=bad):
                self.assertEqual(
                    dsm.evaluate_disorder(custom, {"A": bad}, age=6).criterion("A").status,
                    "unchecked",
                )
        base = {
            "B": 12,
            "C": ["home", "school"],
            "D": {"bipolar_disorder": False, "substance_or_medication": False, "another_medical_condition": False},
        }
        self.assertEqual(
            dsm.evaluate_disorder("disruptive_mood_dysregulation", dict(base, A=3.7)).criterion("A").status,
            "unchecked",
        )
        self.assertEqual(
            dsm.evaluate_disorder("disruptive_mood_dysregulation", dict(base, A=3.0)).criterion("A").status,
            "met",
        )
        with self.assertRaises(ValueError):
            dsm.evaluate_disorder(7, {})  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            dsm.screener_hints(7, "phq2", [])  # type: ignore[arg-type]

    def test_screener_hints_skip_malformed_rules_and_honor_max_value(self) -> None:
        disorder = {
            "id": "custom_hint",
            "screener_hints": {
                "A": {
                    "screener": "phq2",
                    "items": {
                        "a": {"question": 1, "min_value": 2},
                        "b": {"question": 2, "min_value": 1, "max_value": 2},
                        "bad": {"question": "not-a-number"},
                    },
                },
                "not_a_mapping": {"screener": "phq2"},
            },
        }
        self.assertEqual(dsm.screener_hints(disorder, "phq2", (2, 3)), {"A": {"screener": "phq2", "items": ["a"], "unverified": True, "source": "screener_carry_over", "note": "Unverified screener carry-over — verify clinically before using this hint."}})
        self.assertEqual(dsm.screener_hints(disorder, "phq2", (2, 2))["A"]["items"], ["a", "b"])
        self.assertEqual(dsm.screener_hints(disorder, "phq2", (0, 1))["A"]["items"], ["b"])

    def test_screener_hints_are_verified_not_auto_checked(self) -> None:
        hints = dsm.screener_hints("mdd", "phq2", (2, 0))
        self.assertIn("A", hints)
        self.assertEqual(hints["A"]["items"], ["anhedonia"])
        self.assertIn("verify clinically", hints["A"]["note"].lower())
        none = dsm.screener_hints("mdd", "phq2", (0, 0))
        self.assertEqual(none, {})
        result = dsm.evaluate_disorder("mdd", {})
        self.assertEqual(result.criterion("A").status, "unchecked")


class ClinicalRuleEdgeCaseTests(unittest.TestCase):
    def test_adhd_requires_six_from_one_symptom_group(self) -> None:
        split = _adhd_answers(0, age=20)
        split["A"] = ["a1", "a2", "a3", "b1", "b2", "b3"]
        child = dsm.evaluate_disorder("adhd", split, age=16)
        self.assertEqual(child.criterion("A").status, "partial")
        self.assertNotEqual(child.status, "meets_threshold")
        adult = dsm.evaluate_disorder("adhd", split, age=17)
        self.assertEqual(adult.criterion("A").status, "partial")
        self.assertNotEqual(adult.status, "meets_threshold")

        five_in_one = _adhd_answers(0, age=20)
        five_in_one["A"] = ["a1", "a2", "a3", "a4", "a5"]
        self.assertEqual(
            dsm.evaluate_disorder("adhd", five_in_one, age=16).criterion("A").status,
            "partial",
        )
        self.assertEqual(
            dsm.evaluate_disorder("adhd", five_in_one, age=17).criterion("A").status,
            "met",
        )

        mixed_five_adult = _adhd_answers(0, age=20)
        mixed_five_adult["A"] = ["a1", "a2", "a3", "a4", "b1"]
        self.assertEqual(
            dsm.evaluate_disorder("adhd", mixed_five_adult, age=17).criterion("A").status,
            "partial",
        )

        nine_hyperactive = _adhd_answers(0, age=20)
        nine_hyperactive["A"] = [f"b{index}" for index in range(1, 10)]
        self.assertEqual(
            dsm.evaluate_disorder("adhd", nine_hyperactive, age=16).criterion("A").status,
            "met",
        )

    def test_duration_boundaries_bool_invalid_and_upper_limits(self) -> None:
        # GAD lower bound six months.
        gad = {"A": 6, "B": ["restless", "fatigue", "concentration"], "C": True, "D": {"substance_or_medication": False, "another_medical_condition": False}}
        self.assertEqual(dsm.evaluate_disorder("gad", gad).criterion("A").status, "met")
        gad["A"] = 5.9
        self.assertEqual(dsm.evaluate_disorder("gad", gad).criterion("A").status, "partial")
        gad["A"] = 0
        self.assertEqual(dsm.evaluate_disorder("gad", gad).criterion("A").status, "not_met")
        gad["A"] = False
        self.assertEqual(dsm.evaluate_disorder("gad", gad).criterion("A").status, "not_met")
        gad["A"] = True
        self.assertEqual(dsm.evaluate_disorder("gad", gad).criterion("A").status, "met")
        for bad in (-1, "nan", float("inf"), "not-a-number"):
            with self.subTest(bad=bad):
                gad["A"] = bad
                self.assertEqual(
                    dsm.evaluate_disorder("gad", gad).criterion("A").status,
                    "unchecked",
                )

        acute = dsm.evaluate_disorder("acute_stress", {"C": 1})
        self.assertEqual(acute.criterion("C").status, "met")
        self.assertEqual(dsm.evaluate_disorder("acute_stress", {"C": 0.1}).criterion("C").status, "met")
        self.assertEqual(dsm.evaluate_disorder("acute_stress", {"C": 0.05}).criterion("C").status, "partial")
        self.assertEqual(dsm.evaluate_disorder("acute_stress", {"C": 1.1}).criterion("C").status, "not_met")

        # Schizophreniform duration is one month up to but not including six months.
        self.assertEqual(dsm.evaluate_disorder("schizophreniform", {"B": 5.9}).criterion("B").status, "met")
        self.assertEqual(dsm.evaluate_disorder("schizophreniform", {"B": 6}).criterion("B").status, "not_met")
        self.assertEqual(dsm.evaluate_disorder("schizophreniform", {"B": 0.5}).criterion("B").status, "partial")

        self.assertEqual(dsm.evaluate_disorder("adjustment_disorder", {"C": 6}).criterion("C").status, "met")
        self.assertEqual(dsm.evaluate_disorder("adjustment_disorder", {"C": 7}).criterion("C").status, "not_met")

    def test_age_adjusted_duration_and_symptom_thresholds(self) -> None:
        # Persistent depressive disorder: one year under 18, two years at 18+.
        self.assertEqual(dsm.evaluate_disorder("persistent_depressive", {"B": 12}, age=16).criterion("B").status, "met")
        self.assertEqual(dsm.evaluate_disorder("persistent_depressive", {"B": 12}, age=18).criterion("B").status, "partial")
        self.assertEqual(dsm.evaluate_disorder("persistent_depressive", {"B": 24}, age=18).criterion("B").status, "met")
        # Cyclothymic: one year under 18, two years at 18+.
        self.assertEqual(dsm.evaluate_disorder("cyclothymic", {"A": 12}, age=17).criterion("A").status, "met")
        self.assertEqual(dsm.evaluate_disorder("cyclothymic", {"A": 12}, age=18).criterion("A").status, "partial")
        self.assertEqual(dsm.evaluate_disorder("cyclothymic", {"A": 24}, age=18).criterion("A").status, "met")
        # Prolonged grief: six months under 18, twelve months at 18+.
        self.assertEqual(dsm.evaluate_disorder("prolonged_grief", {"C": 6}, age=16).criterion("C").status, "met")
        self.assertEqual(dsm.evaluate_disorder("prolonged_grief", {"C": 6}, age=18).criterion("C").status, "partial")
        self.assertEqual(dsm.evaluate_disorder("prolonged_grief", {"C": 12}, age=18).criterion("C").status, "met")

        # GAD symptom threshold: one in children/adolescents, three in adults.
        one_symptom = {"B": ["restless"]}
        self.assertEqual(dsm.evaluate_disorder("gad", one_symptom, age=17).criterion("B").status, "met")
        self.assertEqual(dsm.evaluate_disorder("gad", one_symptom, age=18).criterion("B").status, "partial")
        three = {"B": ["restless", "fatigue", "concentration"]}
        self.assertEqual(dsm.evaluate_disorder("gad", three, age=18).criterion("B").status, "met")

    def test_required_core_items_and_cross_setting_impairment(self) -> None:
        # Persistent depressive disorder requires low mood plus two associated symptoms.
        without_core = {
            "A": ["appetite", "sleep", "energy"],
            "B": 24,
            "C": True,
            "D": {"substance_or_medication": False, "another_medical_condition": False, "psychotic_disorder": False},
        }
        self.assertEqual(dsm.evaluate_disorder("persistent_depressive", without_core).criterion("A").status, "partial")
        with_core = dict(without_core, A=["low_mood", "appetite", "sleep"])
        self.assertEqual(dsm.evaluate_disorder("persistent_depressive", with_core).status, "meets_threshold")
        self.assertEqual(
            dsm.screener_hints("persistent_depressive", "phq2", (0, 2))["A"]["items"],
            ["low_mood"],
        )

        # Premenstrual dysphoric disorder requires at least one mood symptom.
        no_mood = {
            "A": True,
            "B": ["interest", "concentration", "energy", "appetite", "sleep"],
            "C": True,
            "D": {"another_mental_disorder": False, "substance_or_medication": False},
        }
        self.assertEqual(dsm.evaluate_disorder("premenstrual_dysphoric", no_mood).criterion("B").status, "partial")
        with_mood = dict(no_mood, B=["mood_swings", "interest", "concentration", "energy", "appetite"])
        self.assertEqual(dsm.evaluate_disorder("premenstrual_dysphoric", with_mood).status, "meets_threshold")

        # Bipolar I requires mood elevation/irritability plus three associated symptoms.
        no_mood_bp = {"A": ["inflated", "sleep", "talkative"], "B": 1, "C": True, "D": {"substance_or_medication": False, "another_medical_condition": False}}
        self.assertEqual(dsm.evaluate_disorder("bipolar_i", no_mood_bp).criterion("A").status, "partial")
        with_mood_bp = dict(no_mood_bp, A=["mood", "inflated", "sleep", "talkative"])
        self.assertEqual(dsm.evaluate_disorder("bipolar_i", with_mood_bp).status, "meets_threshold")

        # DMDD outburst count and more-than-one-setting impairment.
        dmdd = {
            "A": 2,
            "B": 12,
            "C": ["home"],
            "D": {"bipolar_disorder": False, "substance_or_medication": False, "another_medical_condition": False},
        }
        partial = dsm.evaluate_disorder("disruptive_mood_dysregulation", dmdd)
        self.assertEqual(partial.criterion("A").status, "partial")
        self.assertEqual(partial.criterion("C").status, "partial")
        dmdd["A"] = 3
        dmdd["C"] = ["home", "school"]
        met = dsm.evaluate_disorder("disruptive_mood_dysregulation", dmdd)
        self.assertEqual(met.criterion("A").status, "met")
        self.assertEqual(met.criterion("C").status, "met")
        self.assertEqual(met.status, "meets_threshold")
        dmdd["C"] = True
        self.assertEqual(dsm.evaluate_disorder("disruptive_mood_dysregulation", dmdd).criterion("C").status, "met")
        dmdd["C"] = False
        self.assertEqual(dsm.evaluate_disorder("disruptive_mood_dysregulation", dmdd).criterion("C").status, "not_met")

    def test_age_minimum_required_criteria(self) -> None:
        enuresis = {"A": True, "B": True, "C": {"another_medical_condition": False, "substance_or_medication": False}}
        self.assertEqual(dsm.evaluate_disorder("enuresis", enuresis, age=4).criterion("B").status, "not_met")
        self.assertEqual(dsm.evaluate_disorder("enuresis", enuresis, age=5).criterion("B").status, "met")
        encopresis = {"A": True, "B": True, "C": {"another_medical_condition": False}}
        self.assertEqual(dsm.evaluate_disorder("encopresis", encopresis, age=3).criterion("B").status, "not_met")
        self.assertEqual(dsm.evaluate_disorder("encopresis", encopresis, age=4).criterion("B").status, "met")
        antisocial = {"A": ["law", "deceit", "impulsive"], "B": True, "C": True}
        self.assertEqual(dsm.evaluate_disorder("antisocial_pd", antisocial, age=17).criterion("B").status, "not_met")
        self.assertEqual(dsm.evaluate_disorder("antisocial_pd", antisocial, age=18).status, "meets_threshold")

    def test_invalid_answers_and_age_errors_are_explicit(self) -> None:
        with self.assertRaises(ValueError):
            dsm.evaluate_disorder("mdd", [])  # type: ignore[arg-type]
        for bad_age in (-1, True, 1.5, "18"):
            with self.subTest(age=bad_age):
                with self.assertRaises(ValueError):
                    dsm.evaluate_disorder("adhd", {}, age=bad_age)  # type: ignore[arg-type]

    def test_unknown_modifier_and_invalid_subtype_do_not_crash(self) -> None:
        unknown_modifier = dsm.evaluate_disorder("mdd", {}, modifier="made_up")
        self.assertIsNotNone(unknown_modifier.code_error)
        self.assertEqual(unknown_modifier.icd10_code, "F32.9")
        bad_subtype = dsm.evaluate_disorder("adhd", {}, subtype_id="not-a-subtype")
        self.assertIsNotNone(bad_subtype.code_error)
        self.assertEqual(bad_subtype.icd10_code, "F90.0")
        list_subtype = dsm.evaluate_disorder("adhd", {}, subtype_id=["inattentive", "combined"])  # type: ignore[arg-type]
        self.assertIsNotNone(list_subtype.code_error)
        self.assertEqual(list_subtype.icd10_code, "F90.0")
        bad_specifier = dsm.evaluate_disorder(
            "mdd", {}, specifiers={"severity": ["mild", "severe"]}
        )
        self.assertIsNotNone(bad_specifier.code_error)
        self.assertEqual(bad_specifier.specifiers, {})


class AuditRegressionTests(unittest.TestCase):
    def test_dmdd_outburst_count_treats_one_as_partial_not_met(self) -> None:
        base = {
            "B": 12,
            "C": ["home", "school"],
            "D": {"bipolar_disorder": False, "substance_or_medication": False, "another_medical_condition": False},
        }
        one = dsm.evaluate_disorder("disruptive_mood_dysregulation", dict(base, A=1))
        self.assertEqual(one.criterion("A").status, "partial")
        self.assertNotEqual(one.status, "meets_threshold")
        two = dsm.evaluate_disorder("disruptive_mood_dysregulation", dict(base, A=2))
        self.assertEqual(two.criterion("A").status, "partial")
        three = dsm.evaluate_disorder("disruptive_mood_dysregulation", dict(base, A=3))
        self.assertEqual(three.criterion("A").status, "met")
        self.assertEqual(three.status, "meets_threshold")
        for bad in (-1, True, float("nan"), float("inf")):
            with self.subTest(bad=bad):
                # True is a boolean presence answer; it must not bypass min_count.
                result = dsm.evaluate_disorder("disruptive_mood_dysregulation", dict(base, A=bad))
                self.assertNotEqual(result.criterion("A").status, "met")

    def test_missing_age_keeps_age_gated_criteria_unverified(self) -> None:
        enuresis = {"A": True, "B": True, "C": {"another_medical_condition": False, "substance_or_medication": False}}
        unknown_age = dsm.evaluate_disorder("enuresis", enuresis)
        self.assertEqual(unknown_age.criterion("B").status, "unchecked")
        self.assertNotEqual(unknown_age.status, "meets_threshold")
        self.assertTrue(unknown_age.provisional)
        self.assertEqual(
            dsm.evaluate_disorder("antisocial_pd", {}, age=None).status,
            "unchecked",
        )

        gad = {
            "A": 6,
            "B": ["restless"],
            "C": True,
            "D": {"substance_or_medication": False, "another_medical_condition": False},
        }
        unknown_gad = dsm.evaluate_disorder("gad", gad)
        self.assertEqual(unknown_gad.criterion("B").status, "partial")
        self.assertNotEqual(unknown_gad.status, "meets_threshold")
        self.assertEqual(
            dsm.evaluate_disorder("gad", dict(gad, B=["restless", "fatigue", "concentration"])).status,
            "meets_threshold",
        )
        pdd = {"A": ["low_mood", "appetite", "sleep"], "B": 12, "C": True, "D": {"substance_or_medication": False, "another_medical_condition": False, "psychotic_disorder": False}}
        self.assertEqual(
            dsm.evaluate_disorder("persistent_depressive", pdd).criterion("B").status,
            "partial",
        )
        self.assertEqual(
            dsm.evaluate_disorder("persistent_depressive", dict(pdd, B=24)).criterion("B").status,
            "met",
        )

    def test_ptsd_duration_requires_more_than_one_month(self) -> None:
        self.assertEqual(
            dsm.evaluate_disorder("ptsd", {"F": 1}).criterion("F").status,
            "partial",
        )
        self.assertEqual(
            dsm.evaluate_disorder("ptsd", {"F": 1.01}).criterion("F").status,
            "met",
        )
        self.assertEqual(
            dsm.evaluate_disorder("ptsd", {"F": 0}).criterion("F").status,
            "not_met",
        )

    def test_malformed_answers_and_screener_inputs_are_rejected_safely(self) -> None:
        self.assertEqual(
            dsm.evaluate_disorder("mdd", {"A": {"depressed_mood": "false", "anhedonia": None, "sleep": 2}}).criterion("A").checked_count,
            0,
        )
        self.assertEqual(
            dsm.evaluate_disorder("mdd", {"A": {"depressed_mood": True, "sleep": 1}}).criterion("A").checked_count,
            2,
        )
        self.assertEqual(
            dsm.evaluate_disorder("mdd", {"A": [None, 1, "depressed_mood", ""]}).criterion("A").checked_count,
            1,
        )
        self.assertEqual(
            dsm.evaluate_disorder("adhd", {"C": {"home": "no", "school": "yes"}}).criterion("C").status,
            "partial",
        )
        for bad_answers in (None, "12", 4, (2, True), (2, -1), (2, "3"), (2, 1.0)):
            with self.subTest(answers=bad_answers):
                with self.assertRaises(ValueError):
                    dsm.screener_hints("mdd", "phq2", bad_answers)  # type: ignore[arg-type]
        self.assertEqual(dsm.screener_hints("mdd", "phq2", (None, None)), {})
        hints = dsm.screener_hints("mdd", "phq2", (2, 0))
        self.assertTrue(hints["A"]["unverified"])
        self.assertEqual(hints["A"]["source"], "screener_carry_over")
        with self.assertRaises(ValueError):
            dsm.differential_matrix(7)  # type: ignore[arg-type]

    def test_unknown_modifier_is_normalized_and_other_reason_is_recorded(self) -> None:
        unknown = dsm.evaluate_disorder("mdd", {}, modifier="made_up")
        self.assertEqual(unknown.modifier, "none")
        self.assertIsNotNone(unknown.code_error)
        other = dsm.evaluate_disorder(
            "mdd",
            {},
            modifier="other_specified",
            reason="Brief recurrent episodes",
        )
        self.assertIn("Brief recurrent episodes", other.label)
        self.assertIn("Brief recurrent episodes", other.icd10_notes)
        excluded = dsm.evaluate_disorder(
            "adhd",
            {**_adhd_answers(6, age=20), "E": {"another_mental_disorder": True, "psychotic_episode": False}},
            age=20,
            modifier="provisional",
        )
        self.assertEqual(excluded.status, "excluded")
        self.assertFalse(excluded.provisional)

    def test_schema_mappings_cover_expanded_catalog_and_operational_data(self) -> None:
        bundle = dsm.load_schema_bundle()
        self.assertEqual(
            dsm.disorders_for_screener("phq9")[0]["id"],
            "mdd",
        )
        self.assertIn("audit_c", dsm.screeners_for_disorder(bundle.disorder("alcohol_use")))
        self.assertIn("pc_ptsd5", dsm.screeners_for_disorder(bundle.disorder("ptsd")))
        self.assertIn("msi_bpd", dsm.screeners_for_disorder(bundle.disorder("borderline_pd")))
        self.assertTrue(bundle.disorder("mild_ncd")["icd10_notes"])
        self.assertTrue(bundle.disorder("delirium")["icd10_notes"])
        # Data must stay operational and short, not copied book prose.
        for disorder in bundle.disorders:
            for criterion in disorder.get("criteria", []):
                self.assertLess(len(str(criterion.get("text") or "")), 500)
                self.assertNotIn("©", str(criterion))
                for item in criterion.get("items", []) or []:
                    self.assertLess(len(str(item.get("text") or "")), 300)


class SpecifierAndCodeEdgeTests(unittest.TestCase):
    def test_specifier_input_validation(self) -> None:
        mdd = dsm.load_schema_bundle().disorder("mdd")
        with self.assertRaises(dsm.CodeResolutionError):
            dsm.resolve_specifiers(mdd, {"severity": "mild"})  # type: ignore[dict-item]
        with self.assertRaises(dsm.CodeResolutionError):
            dsm.resolve_specifiers(mdd, {"severity": 3})  # type: ignore[dict-item]
        with self.assertRaises(dsm.CodeResolutionError):
            dsm.resolve_specifiers(mdd, {"severity": [1]})  # type: ignore[list-item]
        with self.assertRaises(dsm.CodeResolutionError):
            dsm.resolve_specifiers(mdd, "anxious")  # type: ignore[arg-type]
        with self.assertRaises(dsm.CodeResolutionError):
            dsm.resolve_specifiers(mdd, 7)  # type: ignore[arg-type]
        self.assertEqual(dsm.resolve_specifiers(mdd, {"severity": None}), {})
        self.assertEqual(
            dsm.resolve_specifiers(mdd, {"severity": ["mild", "mild"]}),
            {"severity": ("mild",)},
        )
        # A flat list rejects two options from a single-choice group.
        with self.assertRaises(dsm.CodeResolutionError):
            dsm.resolve_specifiers(mdd, ["mild", "moderate"])
        flat_multi = dsm.resolve_specifiers(mdd, ["anxious", "seasonal", "mild"])
        self.assertEqual(flat_multi["severity"], ("mild",))
        self.assertEqual(flat_multi["features"], ("anxious", "seasonal"))
        as_set = dsm.resolve_specifiers(mdd, {"anxious", "mild"})
        self.assertEqual(as_set["severity"], ("mild",))
        self.assertEqual(as_set["features"], ("anxious",))

    def test_ambiguous_flat_specifier_and_subtype_exclusivity(self) -> None:
        custom = {
            "id": "custom",
            "subtypes": [{"id": "one"}, {"id": "two"}],
            "specifiers": [
                {"id": "alpha", "multiple": True, "options": [{"id": "shared"}, {"id": "a"}]},
                {"id": "beta", "multiple": True, "options": [{"id": "shared"}, {"id": "b"}]},
            ],
            "criteria": [],
        }
        with self.assertRaises(dsm.CodeResolutionError):
            dsm.resolve_specifiers(custom, ["shared"])
        self.assertEqual(
            dsm.resolve_specifiers(custom, {"alpha": ["shared"], "beta": ["shared"]}),
            {"alpha": ("shared",), "beta": ("shared",)},
        )
        with self.assertRaises(dsm.CodeResolutionError):
            dsm.resolve_subtype(custom, ["one", "two"])  # type: ignore[arg-type]
        with self.assertRaises(dsm.CodeResolutionError):
            dsm.resolve_subtype(custom, "three")
        self.assertEqual(dsm.resolve_subtype(custom, "one"), "one")

    def test_dynamic_codes_and_notes(self) -> None:
        bundle = dsm.load_schema_bundle()
        social = bundle.disorder("social_anxiety")
        base = dsm.resolve_icd10(social)
        self.assertEqual(base["effective_code"], "F40.10")
        performance = dsm.resolve_icd10(social, specifiers={"performance": ["performance_only"]})
        self.assertEqual(performance["effective_code"], "F40.11")
        self.assertIn("Performance only", performance["notes"])
        conflict = {
            "id": "conflict",
            "icd10_code": "F00.0",
            "specifiers": [
                {"id": "a", "multiple": False, "options": [{"id": "x", "icd10_code": "F00.1"}]},
                {"id": "b", "multiple": False, "options": [{"id": "y", "icd10_code": "F00.2"}]},
            ],
        }
        with self.assertRaises(dsm.CodeResolutionError):
            dsm.resolve_icd10(conflict, specifiers={"a": ["x"], "b": ["y"]})
        with self.assertRaises(dsm.CodeResolutionError):
            dsm.resolve_icd10(bundle.disorder("mdd"), modifier="other_specified", reason="   ")
        with self.assertRaises(dsm.CodeResolutionError):
            dsm.resolve_icd10(bundle.disorder("mdd"), modifier="other_specified", reason=123)  # type: ignore[arg-type]
        self.assertIn(
            "Other specified status",
            dsm.resolve_icd10(bundle.disorder("mdd"), modifier="other_specified", reason="brief episodes")["notes"],
        )
        self.assertEqual(
            dsm.resolve_icd10(bundle.disorder("adjustment_disorder"), subtype_id="mixed")["effective_code"],
            "F43.23",
        )


class SchemaLoaderTests(unittest.TestCase):
    def test_loader_reports_bad_files_as_schema_errors(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            with self.assertRaises(dsm.SchemaError):
                dsm.load_schema_bundle(base / "missing.json")
            bad_chapter = base / "bad_chapter.json"
            bad_chapter.write_text('{"chapters": [{"name": "No id"}], "disorders": []}', encoding="utf-8")
            with self.assertRaises(dsm.SchemaError):
                dsm.load_schema_bundle(bad_chapter)
            bad_json = base / "bad_json.json"
            bad_json.write_text("not json", encoding="utf-8")
            with self.assertRaises(dsm.SchemaError):
                dsm.load_schema_bundle(bad_json)


class SchemaValidationTests(unittest.TestCase):
    def test_schema_validation_reports_no_problems_and_hints_resolve(self) -> None:
        self.assertEqual(dsm.validate_schema(), [])
        self.assertIn("low_mood", dsm.screener_hints("persistent_depressive", "phq2", (0, 2))["A"]["items"])
        self.assertIn("depressed_mood", dsm.screener_hints("mdd", "phq2", (0, 2))["A"]["items"])
        self.assertEqual(dsm.search_disorders(None)[0]["id"], "adhd")  # type: ignore[arg-type]
        self.assertEqual(dsm.search_disorders("", screener_match=False, z_code=True)[0]["chapter"], "other_conditions")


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
            self.assertTrue(dsm.find_terms_in_pdf(pdf, ["attention-deficit"])["attention-deficit"])
            self.assertEqual(dsm.find_terms_in_pdf(pdf, []), {})

    def test_corrupt_index_values_are_dropped_and_paths_validated(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            target = base / "dsm_pdf_index.json"
            target.write_text(
                '{"pdf_path": "  /tmp/manual.pdf  ", "pages": {"adhd": 12, "bad_bool": true, "bad_zero": 0, "bad_str": "7", "bad_neg": -2, "": 4}}',
                encoding="utf-8",
            )
            loaded = dsm.load_pdf_index(target)
            self.assertEqual(loaded["pdf_path"], "/tmp/manual.pdf")
            self.assertEqual(loaded["pages"], {"adhd": 12})
            target.write_text("not json", encoding="utf-8")
            self.assertEqual(dsm.load_pdf_index(target), {"pdf_path": "", "pages": {}})
            with self.assertRaises(dsm.PDFIndexError):
                dsm.save_pdf_index("/tmp/notes.txt", {"adhd": 1}, path=target)
            with self.assertRaises(dsm.PDFIndexError):
                dsm.save_pdf_index("/tmp/manual.pdf", {"  ": 1}, path=target)
            dsm.save_pdf_index("/tmp/manual.pdf", {"adhd": 1}, path=target)
            self.assertEqual(dsm.load_pdf_index(target)["pages"], {"adhd": 1})

    def test_corrupt_encrypted_and_unreadable_pdfs_never_crash(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            encrypted = base / "encrypted.pdf"
            encrypted.write_bytes(
                b"%PDF-1.7\n1 0 obj\n<< /Filter /Standard /V 5 /R 6 >>\nendobj\n"
                b"2 0 obj\n<< /Filter /FlateDecode >>\nstream\nnot-zlib-data\nendstream\nendobj\n%%EOF\n"
            )
            self.assertEqual(dsm.extract_pdf_text_chunks(encrypted), ())
            self.assertEqual(dsm.find_terms_in_pdf(encrypted, ["adhd"]), {"adhd": False})

            corrupt = base / "corrupt.pdf"
            corrupt.write_bytes(b"%PDF-1.4\nstream\n\x00\xffbroken")
            self.assertEqual(dsm.extract_pdf_text_chunks(corrupt), ())
            self.assertEqual(
                dsm.find_terms_in_pdf(corrupt, ["anything"]), {"anything": False}
            )

            target = base / "index.json"
            target.write_bytes(b"\xff\xfe\x00not utf8")
            self.assertEqual(dsm.load_pdf_index(target), {"pdf_path": "", "pages": {}})
            with self.assertRaises(dsm.PDFIndexError):
                dsm.extract_pdf_text_chunks(base / "missing.pdf")
            with self.assertRaises(dsm.PDFIndexError):
                dsm.extract_pdf_text_chunks(base)  # type: ignore[arg-type]
            plain = base / "plain.txt"
            plain.write_text("Attention-Deficit Hyperactivity", encoding="utf-8")
            with self.assertRaises(dsm.PDFIndexError):
                dsm.extract_pdf_text_chunks(plain)
            encrypted_marker = base / "locked.pdf"
            encrypted_marker.write_bytes(
                b"%PDF-1.4\n1 0 obj\n<< /Filter /Standard >>\n/Encrypt 2 0 R\nendobj\n"
                b"2 0 obj\n<<>>\nstream\nBT (Hidden plaintext) Tj ET\nendstream\nendobj\n"
            )
            self.assertEqual(dsm.extract_pdf_text_chunks(encrypted_marker), ())
            with self.assertRaises(dsm.PDFIndexError):
                dsm.save_pdf_index("/tmp/manual.pdf", {"adhd": 1}, path=base / "bad\x00name.json")

    def test_pdf_index_write_is_private_atomic_and_leaves_no_temp_files(self) -> None:
        import os
        import stat

        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            target = base / "index.json"
            dsm.save_pdf_index(str(base / "manual.pdf"), {"adhd": 10}, path=target)
            mode = stat.S_IMODE(os.stat(target).st_mode)
            self.assertEqual(mode & 0o077, 0)
            self.assertEqual(
                [item.name for item in base.iterdir() if ".tmp" in item.name],
                [],
            )
            self.assertEqual(dsm.load_pdf_index(target)["pages"], {"adhd": 10})

    def test_flate_stream_text_is_extracted(self) -> None:
        import zlib

        with tempfile.TemporaryDirectory() as raw:
            pdf = Path(raw) / "compressed.pdf"
            content = b"BT (Suicidal ideation check) Tj ET"
            compressed = zlib.compress(content)
            pdf.write_bytes(
                b"%PDF-1.4\n1 0 obj\n<< /Filter /FlateDecode /Length "
                + str(len(compressed)).encode("ascii")
                + b" >>\nstream\n"
                + compressed
                + b"\nendstream\nendobj\n%%EOF\n"
            )
            chunks = dsm.extract_pdf_text_chunks(pdf)
            self.assertTrue(any("Suicidal" in chunk for chunk in chunks))
            self.assertTrue(dsm.find_terms_in_pdf(pdf, ["suicidal"])["suicidal"])


if __name__ == "__main__":
    unittest.main()
