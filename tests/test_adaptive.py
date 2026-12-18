"""Boundary and validation tests for the adaptive Stage 1 and functioning layer."""

from __future__ import annotations

import unittest

from mental_health_check.adaptive import (
    AssessmentError,
    IncompleteAssessmentError,
    InvalidAssessmentAnswerError,
    acute_risk_signal,
    cross_cutting_domains,
    cross_cutting_items,
    cross_cutting_scale,
    cultural_prompts,
    recommend_screeners,
    score_cross_cutting,
    score_whodas,
    stressor_details,
    stressor_tags,
    validate_cultural_context,
    validate_stressors,
    whodas_domains,
    whodas_items,
    whodas_scale,
)

CC_ITEMS = [item_id for _domain, item_id, _text in cross_cutting_items()]
WHODAS_ITEMS = [item_id for _domain, item_id, _text in whodas_items()]
NON_RISK_CC_DOMAINS = [
    domain["id"]
    for domain in cross_cutting_domains()
    if not domain.get("risk")
    and not any(item.get("risk") for item in domain["items"])
]


def cc_answers(**overrides: int) -> dict[str, int]:
    answers = {item_id: 0 for item_id in CC_ITEMS}
    answers.update(overrides)
    return answers


class CrossCuttingScoringTests(unittest.TestCase):
    def test_all_zero_and_max_scores(self) -> None:
        zero = score_cross_cutting(cc_answers())
        self.assertEqual(zero.answered, 26)
        self.assertEqual(zero.total, 26)
        self.assertTrue(zero.complete)
        self.assertEqual(len(zero.domains), 13)
        self.assertFalse(zero.acute_risk)
        self.assertEqual(zero.risk_domains, ())
        self.assertEqual(zero.elevated_domains, ())
        self.assertEqual(zero.recommended_screeners, ())
        self.assertEqual(zero.routing_notes, ())
        for domain in zero.domains:
            self.assertEqual(domain.score, 0)
            self.assertEqual(domain.max_score, 8)
            self.assertFalse(domain.elevated)
            self.assertEqual(domain.answered, 2)
            self.assertEqual(domain.total, 2)
        self.assertEqual(
            zero.domain("depression").recommended_screeners, ("phq2",)
        )
        self.assertEqual(zero.domain("anxiety").recommended_screeners, ("gad2",))

        maxed = score_cross_cutting({item: 4 for item in CC_ITEMS})
        self.assertEqual(len(maxed.elevated_domains), 13)
        self.assertTrue(maxed.acute_risk)
        self.assertEqual(
            maxed.risk_domains, ("suicidal_ideation", "psychosis")
        )
        self.assertEqual(maxed.domain("depression").score, 8)
        self.assertEqual(maxed.domain("anxiety").max_score, 8)
        self.assertEqual(
            maxed.recommended_screeners,
            ("phq2", "asrm", "gad2", "sss8", "pq_b", "oci_r", "des2", "msi_bpd", "audit_c"),
        )
        self.assertEqual(recommend_screeners(maxed), maxed.recommended_screeners)
        # Every elevated domain without a routed screener contributes one note.
        self.assertEqual(len(maxed.routing_notes), 4)
        self.assertEqual(len(set(maxed.routing_notes)), 4)
        self.assertTrue(all(maxed.routing_notes))
        self.assertEqual(maxed.as_dict()["risk_domains"], ["suicidal_ideation", "psychosis"])
        self.assertEqual(maxed.as_dict()["elevated_domains"], [d.id for d in maxed.domains])

    def test_non_risk_domain_threshold_is_any_item_at_two(self) -> None:
        domains = {domain["id"]: domain for domain in cross_cutting_domains()}
        two_threshold = [
            domain_id
            for domain_id in NON_RISK_CC_DOMAINS
            if domains[domain_id].get("threshold", 2) == 2
        ]
        self.assertNotIn("substance", two_threshold)
        for domain_id in two_threshold:
            item_a, item_b = [item["id"] for item in domains[domain_id]["items"]]
            with self.subTest(domain=domain_id, case="ones"):
                result = score_cross_cutting(cc_answers(**{item_a: 1, item_b: 1}))
                self.assertFalse(result.domain(domain_id).elevated)
                self.assertEqual(result.domain(domain_id).score, 2)
                self.assertNotIn(domain_id, result.elevated_domains)
            with self.subTest(domain=domain_id, case="one_at_two"):
                result = score_cross_cutting(cc_answers(**{item_a: 2}))
                self.assertTrue(result.domain(domain_id).elevated)
                self.assertEqual(result.domain(domain_id).score, 2)
                self.assertIn(domain_id, result.elevated_domains)
            with self.subTest(domain=domain_id, case="one_at_one"):
                result = score_cross_cutting(cc_answers(**{item_a: 1}))
                self.assertFalse(result.domain(domain_id).elevated)

    def test_suicidal_ideation_any_nonzero_is_acute_risk(self) -> None:
        for item_id in ("sui_1", "sui_2"):
            for value in (1, 2, 3, 4):
                with self.subTest(item=item_id, value=value):
                    result = score_cross_cutting(cc_answers(**{item_id: value}))
                    self.assertTrue(result.acute_risk)
                    self.assertEqual(result.risk_domains, ("suicidal_ideation",))
                    self.assertIn("suicidal_ideation", result.elevated_domains)
                    self.assertTrue(result.domain("suicidal_ideation").risk)
                    self.assertIn("safety", result.domain("suicidal_ideation").notice.lower())
                    flagged, reasons = acute_risk_signal(cross_cutting=result)
                    self.assertTrue(flagged)
                    self.assertTrue(reasons)

    def test_psychosis_item_and_domain_risk_flags(self) -> None:
        risky = score_cross_cutting(cc_answers(psy_1=1))
        self.assertTrue(risky.domain("psychosis").elevated)
        self.assertTrue(risky.domain("psychosis").risk)
        self.assertTrue(risky.acute_risk)
        self.assertEqual(risky.risk_domains, ("psychosis",))
        self.assertEqual(risky.recommended_screeners, ("pq_b",))

        non_acute = score_cross_cutting(cc_answers(psy_2=2))
        self.assertTrue(non_acute.domain("psychosis").elevated)
        self.assertFalse(non_acute.domain("psychosis").risk)
        self.assertFalse(non_acute.acute_risk)
        self.assertEqual(non_acute.risk_domains, ())
        self.assertIn("psychosis", non_acute.elevated_domains)

        # Psychosis and substance use are elevated at one on either item.
        for domain_id, item_id in (("psychosis", "psy_2"), ("substance", "sub_1"), ("substance", "sub_2")):
            with self.subTest(domain=domain_id, item=item_id):
                one = score_cross_cutting(cc_answers(**{item_id: 1}))
                self.assertTrue(one.domain(domain_id).elevated)
                self.assertIn(domain_id, one.elevated_domains)

    def test_routing_only_for_elevated_validated_screeners(self) -> None:
        depression = score_cross_cutting(cc_answers(dep_2=2))
        self.assertEqual(depression.recommended_screeners, ("phq2",))
        anxiety = score_cross_cutting(cc_answers(anx_2=2))
        self.assertEqual(anxiety.recommended_screeners, ("gad2",))
        both = score_cross_cutting(cc_answers(dep_1=2, anx_1=3))
        self.assertEqual(both.recommended_screeners, ("phq2", "gad2"))
        substance = score_cross_cutting(cc_answers(sub_1=1))
        self.assertEqual(substance.recommended_screeners, ("audit_c",))
        trauma = score_cross_cutting(cc_answers(rep_1=2))
        self.assertEqual(trauma.recommended_screeners, ("oci_r",))
        allowed = {
            "phq2", "gad2", "asrm", "sss8", "pq_b", "oci_r", "des2",
            "msi_bpd", "audit_c",
        }
        everything = score_cross_cutting({item: 4 for item in CC_ITEMS})
        self.assertTrue(set(everything.recommended_screeners) <= allowed)
        for domain in everything.domains:
            self.assertTrue(set(domain.recommended_screeners) <= allowed)

    def test_incomplete_and_unknown_answers_are_rejected(self) -> None:
        with self.assertRaises(IncompleteAssessmentError):
            score_cross_cutting({})
        partial = cc_answers()
        del partial["sui_2"]
        with self.assertRaises(IncompleteAssessmentError):
            score_cross_cutting(partial)
        with self.assertRaises(IncompleteAssessmentError):
            score_cross_cutting(cc_answers(dep_1=None))  # type: ignore[arg-type]
        with self.assertRaises(IncompleteAssessmentError):
            score_cross_cutting(CC_ITEMS[:-1])
        with self.assertRaises(InvalidAssessmentAnswerError):
            score_cross_cutting({**cc_answers(), "unknown_item": 1})
        with self.assertRaises(InvalidAssessmentAnswerError):
            score_cross_cutting({**cc_answers(), 1: 1})  # type: ignore[dict-item]
        with self.assertRaises(InvalidAssessmentAnswerError):
            score_cross_cutting({**cc_answers(), None: 1})  # type: ignore[dict-item]
        with self.assertRaises(InvalidAssessmentAnswerError):
            score_cross_cutting(cc_answers() | {"EXTRA": 0})
        with self.assertRaises(InvalidAssessmentAnswerError):
            score_cross_cutting(list(range(4)) + [0] * (len(CC_ITEMS) - 3))
        with self.assertRaises(InvalidAssessmentAnswerError):
            score_cross_cutting("not answers")  # type: ignore[arg-type]
        with self.assertRaises(InvalidAssessmentAnswerError):
            score_cross_cutting(None)  # type: ignore[arg-type]

    def test_invalid_answer_values_are_rejected(self) -> None:
        bad_values = (-1, 5, True, False, 1.0, 2.5, "2", [], {})
        for value in bad_values:
            with self.subTest(value=value):
                with self.assertRaises(InvalidAssessmentAnswerError):
                    score_cross_cutting(cc_answers(dep_1=value))  # type: ignore[arg-type]

    def test_mapping_and_sequence_forms_match_and_input_is_not_mutated(self) -> None:
        mapping = cc_answers(dep_1=2, anx_2=3, sui_2=1)
        original = dict(mapping)
        result_map = score_cross_cutting(mapping)
        self.assertEqual(mapping, original)
        sequence = [mapping[item_id] for item_id in CC_ITEMS]
        result_seq = score_cross_cutting(sequence)
        self.assertEqual(result_map.as_dict(), result_seq.as_dict())
        self.assertEqual(sequence, [mapping[item_id] for item_id in CC_ITEMS])

    def test_metadata_has_thirteen_domains_and_four_point_scale(self) -> None:
        self.assertEqual(len(cross_cutting_domains()), 13)
        self.assertEqual(len(cross_cutting_scale()), 5)
        self.assertEqual(cross_cutting_scale()[0], "Not at all")
        self.assertEqual(cross_cutting_scale()[-1], "Very much")
        ids = [item_id for _d, item_id, _t in cross_cutting_items()]
        self.assertEqual(len(ids), len(set(ids)))
        for domain in cross_cutting_domains():
            self.assertEqual(len(domain["items"]), 2)
            self.assertTrue(domain["id"])
            self.assertTrue(domain["name"])


class WhodasScoringTests(unittest.TestCase):
    def test_all_zero_and_max(self) -> None:
        zero = score_whodas({item: 0 for item in WHODAS_ITEMS})
        self.assertEqual(zero.raw_score, 0)
        self.assertEqual(zero.raw_max, 48)
        self.assertEqual(zero.score_100, 0)
        self.assertFalse(zero.impaired)
        self.assertEqual(zero.answered, 12)
        self.assertEqual(zero.total, 12)
        self.assertTrue(zero.complete)
        self.assertEqual(set(zero.domain_scores), {d["id"] for d in whodas_domains()})
        self.assertEqual(set(zero.domain_scores.values()), {0})

        maxed = score_whodas({item: 4 for item in WHODAS_ITEMS})
        self.assertEqual(maxed.raw_score, 48)
        self.assertEqual(maxed.score_100, 100)
        self.assertTrue(maxed.impaired)
        self.assertEqual(set(maxed.domain_scores.values()), {100})
        self.assertEqual(maxed.as_dict()["score_100"], 100)
        self.assertEqual(maxed.as_dict()["domain_scores"], maxed.domain_scores)

    def test_exact_impairment_threshold_and_rounding(self) -> None:
        # Raw 12 of 48 is exactly 25 of 100.
        exact = {item: 0 for item in WHODAS_ITEMS}
        for item in WHODAS_ITEMS[:6]:
            exact[item] = 2
        threshold = score_whodas(exact)
        self.assertEqual(threshold.raw_score, 12)
        self.assertEqual(threshold.score_100, 25)
        self.assertTrue(threshold.impaired)

        # Raw 11 of 48 rounds to 23, below the threshold.
        below = {item: 0 for item in WHODAS_ITEMS}
        below[WHODAS_ITEMS[0]] = 3
        for item in WHODAS_ITEMS[1:9]:
            below[item] = 1
        below_result = score_whodas(below)
        self.assertEqual(below_result.raw_score, 11)
        self.assertEqual(below_result.score_100, 23)
        self.assertFalse(below_result.impaired)

        # Raw 6 of 48 is 12.5 and rounds half up to 13.
        half = {item: 0 for item in WHODAS_ITEMS}
        for item in WHODAS_ITEMS[:3]:
            half[item] = 2
        half_result = score_whodas(half)
        self.assertEqual(half_result.raw_score, 6)
        self.assertEqual(half_result.score_100, 13)

    def test_domain_percentages_round_half_up(self) -> None:
        answers = {item: 0 for item in WHODAS_ITEMS}
        answers["cog_1"] = 1
        one_point = score_whodas(answers)
        # 1 of 8 is 12.5 -> 13.
        self.assertEqual(one_point.domain_scores["cognition"], 13)
        self.assertEqual(one_point.domain_scores["mobility"], 0)

        answers = {item: 0 for item in WHODAS_ITEMS}
        answers["cog_1"] = 1
        answers["cog_2"] = 1
        quarter = score_whodas(answers)
        self.assertEqual(quarter.domain_scores["cognition"], 25)
        self.assertEqual(quarter.score_100, 4)  # 2 of 48 = 4.166 -> 4

        answers = {item: 0 for item in WHODAS_ITEMS}
        answers["cog_1"] = 4
        answers["cog_2"] = 4
        full_domain = score_whodas(answers)
        self.assertEqual(full_domain.domain_scores["cognition"], 100)
        self.assertEqual(full_domain.score_100, 17)  # 8 of 48 = 16.667 -> 17

    def test_incomplete_invalid_and_unknown_whodas_answers(self) -> None:
        with self.assertRaises(IncompleteAssessmentError):
            score_whodas({})
        with self.assertRaises(IncompleteAssessmentError):
            score_whodas({"cog_1": 1})
        with self.assertRaises(IncompleteAssessmentError):
            score_whodas({**{item: 0 for item in WHODAS_ITEMS}, "cog_1": None})  # type: ignore[dict-item]
        with self.assertRaises(IncompleteAssessmentError):
            score_whodas(WHODAS_ITEMS[:-1])
        with self.assertRaises(InvalidAssessmentAnswerError):
            score_whodas({**{item: 0 for item in WHODAS_ITEMS}, "not_a_item": 1})
        with self.assertRaises(InvalidAssessmentAnswerError):
            score_whodas(WHODAS_ITEMS + ["extra"])
        for bad in (-1, 5, True, 1.5, "2"):
            with self.subTest(bad=bad):
                with self.assertRaises(InvalidAssessmentAnswerError):
                    score_whodas({**{item: 0 for item in WHODAS_ITEMS}, "cog_1": bad})

    def test_sequence_form_matches_mapping_and_metadata(self) -> None:
        mapping = {item: (index % 5) for index, item in enumerate(WHODAS_ITEMS)}
        sequence = [mapping[item] for item in WHODAS_ITEMS]
        self.assertEqual(score_whodas(mapping).as_dict(), score_whodas(sequence).as_dict())
        self.assertEqual(len(whodas_domains()), 6)
        self.assertEqual(len(whodas_scale()), 5)
        self.assertEqual(len(whodas_items()), 12)
        with self.assertRaises(AssessmentError):
            score_whodas("not answers")  # type: ignore[arg-type]


class ContextValidationTests(unittest.TestCase):
    def test_stressor_tags_accept_all_known_and_dedupe_in_order(self) -> None:
        all_ids = [item["id"] for item in stressor_tags()]
        self.assertEqual(len(all_ids), 8)
        self.assertEqual(
            validate_stressors(all_ids + list(reversed(all_ids))), tuple(all_ids)
        )
        self.assertEqual(validate_stressors([]), ())
        self.assertEqual(validate_stressors(("housing", "housing")), ("housing",))

    def test_stressor_tags_reject_bad_inputs(self) -> None:
        for bad in ("housing", None, {"housing"}, 7, ["housing", 1], ["Housing"]):
            with self.subTest(bad=bad):
                with self.assertRaises(AssessmentError):
                    validate_stressors(bad)  # type: ignore[arg-type]
        with self.assertRaises(AssessmentError):
            stressor_details(["not-a-tag"])

    def test_stressor_details_returns_copies(self) -> None:
        details = stressor_details(["housing"])
        self.assertEqual(details[0]["id"], "housing")
        details[0]["name"] = "Changed"
        self.assertNotEqual(stressor_details(["housing"])[0]["name"], "Changed")

    def test_cultural_context_normalizes_and_rejects_bad_types(self) -> None:
        prompts = [item["id"] for item in cultural_prompts()]
        self.assertEqual(len(prompts), 4)
        self.assertEqual(
            validate_cultural_context(
                {"idioms": "  heaviness  ", "causes": "", "norms": None, "supports": "family"}
            ),
            {"idioms": "heaviness", "supports": "family"},
        )
        self.assertEqual(validate_cultural_context({}), {})
        for bad in ({"unknown": "x"}, {1: "x"}, {"idioms": 5}, {"idioms": ["x"]}, [], "x", None):
            with self.subTest(bad=bad):
                with self.assertRaises(AssessmentError):
                    validate_cultural_context(bad)  # type: ignore[arg-type]


class AcuteRiskSignalTests(unittest.TestCase):
    def test_reasons_are_cleaned_split_and_deduped(self) -> None:
        flagged, reasons = acute_risk_signal(
            explicit_flags=" Explicit safety flag ",
            dsm_risk_ids=["Check A", "Check A", "  Check B  "],
        )
        self.assertTrue(flagged)
        self.assertEqual(reasons, ("Explicit safety flag", "Check A", "Check B"))

        flagged, reasons = acute_risk_signal(
            explicit_flags=["Same", "Same", "  "],
            dsm_risk_ids=("Same",),
        )
        self.assertTrue(flagged)
        self.assertEqual(reasons, ("Same",))

        flagged, reasons = acute_risk_signal(
            explicit_flags=["", "  "], dsm_risk_ids=("",)
        )
        self.assertFalse(flagged)
        self.assertEqual(reasons, ())

    def test_cross_cutting_risk_and_invalid_reason_types(self) -> None:
        self.assertFalse(acute_risk_signal() [0])
        risky = score_cross_cutting(cc_answers(sui_2=1))
        flagged, reasons = acute_risk_signal(cross_cutting=risky)
        self.assertTrue(flagged)
        self.assertEqual(len(reasons), 1)
        self.assertIn("Suicidal ideation", reasons[0])

        for bad in (["ok", 4], [None], 4, {"reason"}):
            with self.subTest(bad=bad):
                with self.assertRaises(AssessmentError):
                    acute_risk_signal(explicit_flags=bad)  # type: ignore[arg-type]
        flagged, reasons = acute_risk_signal(explicit_flags=None, dsm_risk_ids=None)
        self.assertFalse(flagged)
        self.assertEqual(reasons, ())


if __name__ == "__main__":
    unittest.main()
