"""Expanded declarative catalog, scoring engine, and safety mechanics tests."""

from __future__ import annotations

import unittest

from mental_health_check.instruments import INSTRUMENT_IDS, get_instrument
from mental_health_check.screening import (
    IncompleteScreenError,
    InvalidAnswerError,
    Session,
    score_answers,
)
from mental_health_check.scales import active_question_numbers, score_with_engine


REQUIRED_IDS = (
    "phq2", "phq4", "phq8", "phq9", "cesd", "gds15", "qids_sr16", "gad2", "gad7",
    "phq_pd", "phq15", "sss8", "pc_ptsd5", "pcl5", "iesr", "audit_c", "audit",
    "cage", "cage_aid", "taps1", "ftnd", "dass21", "k6", "k10", "who5", "asrm",
    "des2", "asq", "cssrs", "dsm_level1", "whodas12", "mdq", "epds", "dast10",
    "cudit_r", "pss10", "mini_spin", "oci_r", "scoff", "msi_bpd", "pq_b", "aq10",
    "asrs_a", "bbgs", "eat26",
)


def first_answers(instrument):
    return {q.number: instrument.question_options(q)[0].value for q in instrument.questions}


def max_answers(instrument):
    result = {}
    for q in instrument.questions:
        options = instrument.question_options(q)
        result[q.number] = max(options, key=lambda option: option.effective_score).value
    return result


def with_answer(base, updates):
    result = dict(base)
    result.update(updates)
    return result


class CatalogCoverageTests(unittest.TestCase):
    def test_every_required_instrument_is_registered(self) -> None:
        self.assertEqual(len(INSTRUMENT_IDS), len(set(INSTRUMENT_IDS)))
        for instrument_id in REQUIRED_IDS:
            with self.subTest(instrument=instrument_id):
                self.assertIn(instrument_id, INSTRUMENT_IDS)
                self.assertEqual(get_instrument(instrument_id).id, instrument_id)

    def test_every_instrument_scores_minimum_and_maximum_answers(self) -> None:
        for instrument in (get_instrument(i) for i in INSTRUMENT_IDS):
            with self.subTest(instrument=instrument.id):
                low = score_with_engine(instrument, first_answers(instrument))
                high = score_with_engine(instrument, max_answers(instrument))
                self.assertGreaterEqual(low.score, 0)
                self.assertLessEqual(low.score, instrument.max_score)
                self.assertGreaterEqual(high.score, 0)
                self.assertLessEqual(high.score, instrument.max_score)
                self.assertTrue(low.result_text.strip())
                if instrument.id not in ("phq2", "gad2"):
                    self.assertIn("not a diagnosis", low.guidance.lower())
                for line in low.calculation_lines:
                    self.assertTrue(str(line).strip())

    def test_missing_required_active_answers_raise_for_every_instrument(self) -> None:
        for instrument in (get_instrument(i) for i in INSTRUMENT_IDS):
            if instrument.id == "pss10":
                answers = max_answers(instrument)
            else:
                answers = first_answers(instrument)
            active = active_question_numbers(instrument, answers)
            required_active = [
                q.number
                for q in instrument.questions
                if q.number in active and q.required
            ]
            self.assertTrue(required_active, instrument.id)
            missing = dict(answers)
            missing.pop(required_active[0])
            with self.subTest(instrument=instrument.id):
                with self.assertRaises(IncompleteScreenError):
                    score_with_engine(instrument, missing)

    def test_invalid_option_values_raise_for_every_instrument(self) -> None:
        for instrument in (get_instrument(i) for i in INSTRUMENT_IDS):
            answers = first_answers(instrument)
            answers[1] = 999
            with self.subTest(instrument=instrument.id):
                with self.assertRaises(InvalidAnswerError):
                    score_with_engine(instrument, answers)

    def test_simple_sum_cutoff_boundaries(self) -> None:
        simple_ids = (
            "phq8", "phq9", "gad7", "phq15", "sss8", "mini_spin", "scoff",
            "k6", "k10", "asrm", "audit", "cage", "cage_aid", "taps1", "cudit_r",
            "bbgs", "msi_bpd", "epds",
        )
        for instrument_id in simple_ids:
            instrument = get_instrument(instrument_id)
            if instrument.scoring.reverse_items or instrument.scoring.compound:
                continue
            # Greedy fill to the threshold using item maximum scores.
            def answers_for(total_target):
                answers = {q.number: instrument.question_options(q)[0].value for q in instrument.questions}
                remaining = total_target
                for q in instrument.questions:
                    if not q.scored:
                        continue
                    options = sorted(
                        instrument.question_options(q),
                        key=lambda o: o.effective_score,
                    )
                    low = options[0]
                    high = options[-1]
                    if low.effective_score != 0 or high.effective_score <= 0:
                        continue
                    take = min(high.effective_score, remaining)
                    target_option = next(
                        (o for o in options if o.effective_score == take),
                        None,
                    )
                    if target_option is not None:
                        answers[q.number] = target_option.value
                        remaining -= take
                return answers, remaining

            below_answers, below_left = answers_for(instrument.threshold - 1)
            at_answers, at_left = answers_for(instrument.threshold)
            if below_left or at_left:
                continue
            with self.subTest(instrument=instrument.id):
                below = score_with_engine(instrument, below_answers)
                at = score_with_engine(instrument, at_answers)
                self.assertEqual(below.score, instrument.threshold - 1)
                self.assertFalse(below.at_or_above_threshold)
                self.assertEqual(at.score, instrument.threshold)
                self.assertTrue(at.at_or_above_threshold)


class ReverseAndWeightedTests(unittest.TestCase):
    def test_reverse_scored_items(self) -> None:
        cesd = get_instrument("cesd")
        base = first_answers(cesd)
        low = score_answers("cesd", base)
        self.assertEqual(low.score, 12)  # four reverse items contribute 3 each
        changed = score_answers("cesd", with_answer(base, {4: 3}))
        self.assertEqual(low.score - changed.score, 3)

        gds = get_instrument("gds15")
        gds_answers = first_answers(gds)
        self.assertEqual(score_answers("gds15", gds_answers).score, 5)
        positive_q1 = score_answers("gds15", with_answer(gds_answers, {1: 1}))
        self.assertEqual(score_answers("gds15", gds_answers).score - positive_q1.score, 1)

        pss = get_instrument("pss10")
        pss_answers = first_answers(pss)
        pss_base = score_answers("pss10", pss_answers)
        self.assertEqual(pss_base.score, 16)
        reverse_up = score_answers("pss10", with_answer(pss_answers, {4: 4}))
        self.assertEqual(pss_base.score - reverse_up.score, 4)

        dast = get_instrument("dast10")
        dast_answers = first_answers(dast)
        dast_base = score_answers("dast10", dast_answers)
        self.assertEqual(dast_base.score, 1)
        dast_yes = score_answers("dast10", with_answer(dast_answers, {3: 1}))
        self.assertEqual(dast_base.score - dast_yes.score, 1)

    def test_eat26_weighted_and_reverse_item(self) -> None:
        eat = get_instrument("eat26")
        zeros = first_answers(eat)
        result = score_answers("eat26", zeros)
        self.assertEqual(result.score, 3)  # item 26 reverse scored as Never
        never_26 = with_answer(zeros, {26: 0})
        always_26 = with_answer(zeros, {26: 5})
        self.assertEqual(score_answers("eat26", never_26).score, 3)
        self.assertEqual(score_answers("eat26", always_26).score, 0)
        full = max_answers(eat)
        self.assertEqual(score_answers("eat26", full).score, 75)

    def test_audit_weighted_items_9_and_10(self) -> None:
        audit = get_instrument("audit")
        base = first_answers(audit)
        self.assertEqual(score_answers("audit", base).score, 0)
        options9 = audit.question_options(audit.questions[8])
        highest9 = max(options9, key=lambda o: o.effective_score)
        self.assertEqual(highest9.effective_score, 4)
        result = score_answers("audit", with_answer(base, {9: highest9.value}))
        self.assertEqual(result.score, 4)
        highest10 = max(audit.question_options(audit.questions[9]), key=lambda o: o.effective_score)
        result2 = score_answers("audit", with_answer(base, {10: highest10.value}))
        self.assertEqual(result2.score, 4)

    def test_ftnd_weighted_maximum(self) -> None:
        ftnd = get_instrument("ftnd")
        result = score_answers("ftnd", max_answers(ftnd))
        self.assertEqual(result.score, 10)
        self.assertTrue(result.at_or_above_threshold)


class SubscaleAndDomainTests(unittest.TestCase):
    def test_dass21_doubles_subscales(self) -> None:
        instrument = get_instrument("dass21")
        base = first_answers(instrument)
        depression_items = instrument.scoring.subscales[0].item_numbers
        answers = with_answer(base, {n: 3 for n in depression_items})
        result = score_answers("dass21", answers)
        sub = result.subscale("depression")
        self.assertIsNotNone(sub)
        self.assertEqual(sub.raw_score, 21)
        self.assertEqual(sub.score, 42)
        self.assertEqual(sub.max_score, 42)
        self.assertEqual(result.score, 42)
        self.assertTrue(result.at_or_above_threshold)

    def test_who5_raw_times_four_percentage_and_low_direction(self) -> None:
        instrument = get_instrument("who5")
        low = score_answers("who5", {n: 0 for n in range(1, 6)})
        self.assertEqual(low.score, 0)
        self.assertTrue(low.at_or_above_threshold)  # <= 50 is the poor-well-being flag
        mid = score_answers("who5", {n: 2 for n in range(1, 6)})
        self.assertEqual(mid.score, 40)
        self.assertTrue(mid.at_or_above_threshold)
        high = score_answers("who5", {n: 5 for n in range(1, 6)})
        self.assertEqual(high.score, 100)
        self.assertFalse(high.at_or_above_threshold)

    def test_iesr_and_ocir_subscales_populate_without_changing_total(self) -> None:
        ies = get_instrument("iesr")
        answers = first_answers(ies)
        answers = with_answer(answers, {1: 4, 4: 3, 10: 2})
        result = score_answers("iesr", answers)
        self.assertEqual(result.score, 9)
        self.assertEqual(len(result.subscale_scores), 3)
        self.assertEqual(result.subscale("intrusion").raw_score, 4)
        self.assertAlmostEqual(result.subscale("intrusion").score, 0.5)
        # Standard IES-R subscales: item 4 is hyperarousal, item 22 is avoidance.
        self.assertEqual(result.subscale("avoidance").score, 0.0)
        self.assertEqual(result.subscale("hyperarousal").score, 5 / 6)
        self.assertEqual(result.subscale("intrusion").max_score, 4)
        self.assertIn(22, ies.scoring.subscales[1].item_numbers)
        self.assertIn(4, ies.scoring.subscales[2].item_numbers)

        oci = get_instrument("oci_r")
        oci_answers = with_answer(first_answers(oci), {1: 4, 2: 4, 3: 4})
        oci_result = score_answers("oci_r", oci_answers)
        self.assertEqual(oci_result.score, 12)
        self.assertEqual(len(oci_result.subscale_scores), 6)

    def test_qids_domain_max_scoring(self) -> None:
        qids = get_instrument("qids_sr16")
        base = first_answers(qids)
        all_max = score_answers("qids_sr16", max_answers(qids))
        self.assertEqual(all_max.score, 27)
        sleep_max = with_answer(base, {1: 3, 2: 3, 3: 3, 4: 3})
        result = score_answers("qids_sr16", sleep_max)
        self.assertEqual(result.score, 3)  # max within sleep domain, not 12
        self.assertEqual(result.max_score, 27)

    def test_whodas_percentage_scoring_and_domains(self) -> None:
        whodas = get_instrument("whodas12")
        zero = score_answers("whodas12", first_answers(whodas))
        self.assertEqual(zero.score, 0)
        all_one = score_answers("whodas12", {n: 1 for n in range(1, 13)})
        self.assertEqual(all_one.score, 25)
        self.assertTrue(all_one.at_or_above_threshold)
        self.assertEqual(len(all_one.domain_scores), 6)
        all_max = score_answers("whodas12", {n: 4 for n in range(1, 13)})
        self.assertEqual(all_max.score, 100)

    def test_des2_mean_percentage_steps(self) -> None:
        instrument = get_instrument("des2")
        self.assertEqual(len(instrument.question_options(instrument.questions[0])), 11)
        zero = score_answers("des2", {n: 0 for n in range(1, 29)})
        self.assertEqual(zero.score, 0)
        self.assertFalse(zero.at_or_above_threshold)
        at_threshold = score_answers("des2", {n: 30 for n in range(1, 29)})
        self.assertEqual(at_threshold.score, 30)
        self.assertTrue(at_threshold.at_or_above_threshold)
        below = score_answers("des2", {n: 20 for n in range(1, 29)})
        self.assertEqual(below.score, 20)
        self.assertFalse(below.at_or_above_threshold)

    def test_dsm_level1_domain_flags_and_crisis_item(self) -> None:
        instrument = get_instrument("dsm_level1")
        base = first_answers(instrument)
        zero = score_answers("dsm_level1", base)
        self.assertFalse(zero.at_or_above_threshold)
        depression_items = dict(instrument.scoring.domain_max_groups)["depression"]
        elevated = with_answer(base, {number: 2 for number in depression_items})
        result = score_answers("dsm_level1", elevated)
        self.assertTrue(result.at_or_above_threshold)
        self.assertTrue(result.domain("depression").positive)
        self.assertIn("domain elevated: depression", result.flags)
        suicide_items = dict(instrument.scoring.domain_max_groups)["suicidal_ideation"]
        crisis = with_answer(base, {suicide_items[0]: 1})
        crisis_result = score_answers("dsm_level1", crisis)
        self.assertTrue(crisis_result.crisis_triggers)
        self.assertIn(suicide_items[0], crisis_result.crisis_triggers)


class BranchingAndCompoundTests(unittest.TestCase):
    def test_pc_ptsd5_branching_gate(self) -> None:
        instrument = get_instrument("pc_ptsd5")
        skipped = score_answers("pc_ptsd5", {1: 0})
        self.assertEqual(skipped.score, 0)
        self.assertFalse(skipped.at_or_above_threshold)
        self.assertEqual(skipped.skipped_items, (2, 3, 4, 5, 6))
        self.assertEqual(skipped.instrument.id, "pc_ptsd5")
        with self.assertRaises(IncompleteScreenError):
            score_answers("pc_ptsd5", {1: 1, 2: 1})
        positive = score_answers("pc_ptsd5", {1: 1, 2: 1, 3: 1, 4: 1, 5: 0, 6: 0})
        self.assertEqual(positive.score, 3)
        self.assertTrue(positive.at_or_above_threshold)
        self.assertIn("pcl5", [link.target_id for link in positive.escalations])

    def test_phq_panic_gate(self) -> None:
        skipped = score_answers("phq_pd", {1: 0})
        self.assertEqual(skipped.score, 0)
        self.assertFalse(skipped.at_or_above_threshold)
        self.assertEqual(skipped.skipped_items, tuple(range(2, 16)))
        instrument = get_instrument("phq_pd")
        self.assertEqual(len(instrument.questions), 15)
        # Items 2-4 are gate questions and items 5-15 are the 11 symptoms.
        all_four_gates = {1: 1, 2: 1, 3: 1, 4: 1}
        answers = {**all_four_gates, **{n: 1 for n in range(5, 9)}, **{n: 0 for n in range(9, 16)}}
        result = score_answers("phq_pd", answers)
        self.assertEqual(result.score, 4)
        self.assertTrue(result.at_or_above_threshold)
        # Four symptoms alone are not enough when a gate question is No.
        failed_gate = with_answer(answers, {3: 0})
        self.assertEqual(score_answers("phq_pd", failed_gate).score, 4)
        self.assertFalse(score_answers("phq_pd", failed_gate).at_or_above_threshold)
        # All four gates with only three symptoms is below threshold.
        three = with_answer(answers, {9: 0, 8: 0})
        self.assertEqual(score_answers("phq_pd", three).score, 3)
        self.assertFalse(score_answers("phq_pd", three).at_or_above_threshold)
        with self.assertRaises(IncompleteScreenError):
            score_answers("phq_pd", {1: 1, 2: 1, 3: 1, 4: 1})

    def test_pqb_distress_followup_branch(self) -> None:
        instrument = get_instrument("pq_b")
        zeros = {n: 0 for n in range(1, 22)}
        zero_result = score_answers("pq_b", zeros)
        self.assertEqual(zero_result.score, 0)
        self.assertEqual(zero_result.skipped_items, (22,))
        with self.assertRaises(IncompleteScreenError):
            score_answers("pq_b", {1: 1})
        eight = {**zeros, **{n: 1 for n in range(1, 9)}}
        below = score_answers("pq_b", eight)
        self.assertEqual(below.score, 8)
        self.assertFalse(below.at_or_above_threshold)
        nine = with_answer(eight, {9: 1, 22: 7})
        at = score_answers("pq_b", nine)
        self.assertEqual(at.score, 9)
        self.assertTrue(at.at_or_above_threshold)
        self.assertEqual(at.skipped_items, ())

    def test_cssrs_branching_and_triage(self) -> None:
        base = {n: 0 for n in range(1, 7)}
        low_skip = score_answers("cssrs", {1: 0, 2: 0, 6: 0})
        self.assertEqual(low_skip.score, 0)
        self.assertFalse(low_skip.at_or_above_threshold)
        self.assertEqual(low_skip.skipped_items, (3, 4, 5))
        with self.assertRaises(IncompleteScreenError):
            score_answers("cssrs", {1: 0, 2: 0})

        # Recent behavior (item 6) is asked even when items 1 and 2 are No.
        behavior_only = score_answers("cssrs", {1: 0, 2: 0, 6: 1})
        self.assertTrue(behavior_only.at_or_above_threshold)
        self.assertEqual(behavior_only.severity_label, "High")
        self.assertIn(6, behavior_only.crisis_triggers)
        self.assertEqual(behavior_only.skipped_items, (3, 4, 5))

        low = score_answers("cssrs", with_answer(base, {1: 1}))
        self.assertTrue(low.at_or_above_threshold)
        self.assertEqual(low.severity_label, "Low")
        self.assertIn(1, low.crisis_triggers)

        passive_only = score_answers("cssrs", with_answer(base, {1: 1, 2: 0}))
        self.assertEqual(passive_only.severity_label, "Low")
        self.assertEqual(passive_only.skipped_items, (3, 4, 5))
        moderate = score_answers("cssrs", with_answer(base, {1: 1, 2: 1, 3: 1}))
        self.assertEqual(moderate.severity_label, "Moderate")
        high = score_answers("cssrs", with_answer(base, {1: 0, 2: 1, 6: 1}))
        self.assertEqual(high.severity_label, "High")
        self.assertIn(6, high.crisis_triggers)

    def test_mdq_compound_rule(self) -> None:
        instrument = get_instrument("mdq")
        base = first_answers(instrument)
        co_item = 14
        impair_item = 15
        impairment_options = instrument.question_options(instrument.questions[14])
        moderate = next(
            (o.value for o in impairment_options if "moderate" in o.label.lower()),
            impairment_options[min(2, len(impairment_options) - 1)].value,
        )
        yes = {n: 1 for n in range(1, 14)}
        positive_answers = with_answer(base, {**yes, co_item: 1, impair_item: moderate})
        positive = score_answers("mdq", positive_answers)
        self.assertTrue(positive.at_or_above_threshold)

        six = with_answer(base, {**{n: 1 for n in range(1, 7)}, co_item: 1, impair_item: moderate})
        self.assertFalse(score_answers("mdq", six).at_or_above_threshold)
        no_co = with_answer(base, {**yes, co_item: 0, impair_item: moderate})
        self.assertFalse(score_answers("mdq", no_co).at_or_above_threshold)
        no_impair = with_answer(base, {**yes, co_item: 1, impair_item: 0})
        self.assertFalse(score_answers("mdq", no_impair).at_or_above_threshold)

    def test_pcl5_cluster_and_total_rule(self) -> None:
        instrument = get_instrument("pcl5")
        base = first_answers(instrument)
        # Total >= 31, cluster B met, D met, E only one item, C missing.
        partial = with_answer(base, {1: 4, 2: 4, 3: 4, 4: 4, 5: 4, 8: 4, 9: 4, 15: 4})
        partial_result = score_answers("pcl5", partial)
        self.assertGreaterEqual(partial_result.score, 31)
        self.assertFalse(partial_result.at_or_above_threshold)
        full = with_answer(partial, {6: 4, 16: 4})
        full_result = score_answers("pcl5", full)
        self.assertTrue(full_result.at_or_above_threshold)
        self.assertTrue(any("cluster B" in flag for flag in full_result.flags))
        self.assertEqual(set(item.id for item in full_result.subscale_scores), {"B", "C", "D", "E"})
        self.assertEqual(full_result.subscale("B").score, 20)
        self.assertEqual(full_result.subscale("cluster_c").score, 4)
        self.assertEqual(full_result.subscale("D").max_score, 28)

    def test_asq_acuity_item_alone_is_positive_and_triggers_crisis(self) -> None:
        base = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        self.assertFalse(score_answers("asq", base).at_or_above_threshold)
        acute = score_answers("asq", with_answer(base, {5: 1}))
        self.assertEqual(acute.score, 0)
        self.assertTrue(acute.at_or_above_threshold)
        self.assertIn(5, acute.crisis_triggers)
        screening = score_answers("asq", with_answer(base, {1: 1}))
        self.assertEqual(screening.score, 1)
        self.assertTrue(screening.at_or_above_threshold)


class GenericBoundaryTests(unittest.TestCase):
    def _answers_for_total(self, instrument, target):
        questions = [q for q in instrument.questions if q.scored]
        choices = []
        for q in questions:
            opts = instrument.question_options(q)
            by_score = {}
            for opt in opts:
                score = opt.effective_score
                if q.number in instrument.scoring.reverse_items:
                    score = max(o.effective_score for o in opts) - score
                by_score.setdefault(score, opt.value)
            choices.append((q.number, sorted(by_score.items())))
        from functools import lru_cache

        @lru_cache(maxsize=None)
        def search(index, remaining):
            if index == len(choices):
                return () if remaining == 0 else None
            number, options = choices[index]
            for score, value in options:
                if score <= remaining:
                    rest = search(index + 1, remaining - score)
                    if rest is not None:
                        return ((number, value),) + rest
            return None

        found = search(0, target)
        self.assertIsNotNone(found, f"{instrument.id} cannot total {target}")
        return dict(found)

    def test_every_unbranched_sum_instrument_crosses_its_cutoff(self) -> None:
        skip = {
            "phq4", "dass21", "who5", "mdq", "pcl5", "asq", "dsm_level1",
            "phq_pd", "pc_ptsd5", "cssrs", "pq_b", "audit_c", "asrs_a",
            "whodas12", "des2", "qids_sr16",
        }
        for instrument in (get_instrument(i) for i in INSTRUMENT_IDS):
            if instrument.id in skip or instrument.scoring.kind != "sum":
                continue
            if instrument.scoring.branch or instrument.scoring.compound:
                continue
            with self.subTest(instrument=instrument.id):
                below = score_with_engine(
                    instrument, self._answers_for_total(instrument, instrument.threshold - 1)
                )
                at = score_with_engine(
                    instrument, self._answers_for_total(instrument, instrument.threshold)
                )
                self.assertEqual(below.score, instrument.threshold - 1)
                self.assertFalse(below.at_or_above_threshold)
                self.assertEqual(at.score, instrument.threshold)
                self.assertTrue(at.at_or_above_threshold)

    def test_dass21_subscale_cutoff_boundaries(self) -> None:
        instrument = get_instrument("dass21")
        base = first_answers(instrument)
        for sub in instrument.scoring.subscales:
            with self.subTest(subscale=sub.id):
                # Each subscale item is 0-3; raw threshold is scaled/2.
                raw_at = -(-int(sub.threshold) // sub.multiplier)
                raw_below = raw_at - 1
                below = dict(base)
                at = dict(base)
                for number in sub.item_numbers:
                    q = instrument.question_by_number(number)
                    opts = instrument.question_options(q)
                    below[number] = next(o.value for o in opts if o.effective_score == min(3, raw_below))
                    at[number] = next(o.value for o in opts if o.effective_score == min(3, raw_at))
                # Spread the raw total across items.
                for answers, target in ((below, raw_below), (at, raw_at)):
                    remaining = target
                    for number in sub.item_numbers:
                        q = instrument.question_by_number(number)
                        opts = instrument.question_options(q)
                        take = min(3, remaining)
                        answers[number] = next(o.value for o in opts if o.effective_score == take)
                        remaining -= take
                below_result = score_with_engine(instrument, below)
                self.assertFalse(below_result.subscale(sub.id).positive)
                at_result = score_with_engine(instrument, at)
                self.assertTrue(at_result.subscale(sub.id).positive)

    def test_qids_domain_max_scores_and_cutoff(self) -> None:
        instrument = get_instrument("qids_sr16")
        base = first_answers(instrument)
        self.assertEqual(score_answers("qids_sr16", base).score, 0)
        five = with_answer(base, {5: 3, 10: 2})
        self.assertEqual(score_answers("qids_sr16", five).score, 5)
        self.assertFalse(score_answers("qids_sr16", five).at_or_above_threshold)
        six = with_answer(base, {5: 3, 10: 2, 11: 1})
        result = score_answers("qids_sr16", six)
        self.assertEqual(result.score, 6)
        self.assertTrue(result.at_or_above_threshold)
        for domain in score_answers("qids_sr16", max_answers(instrument)).domain_scores:
            self.assertEqual(domain.max_score, 3)

    def test_who5_direction_boundary_and_whodas_percentage_boundary(self) -> None:
        who = get_instrument("who5")
        low = score_answers("who5", {1: 3, 2: 3, 3: 2, 4: 2, 5: 2})
        self.assertEqual(low.score, 48)
        self.assertTrue(low.at_or_above_threshold)
        high = score_answers("who5", {1: 3, 2: 3, 3: 3, 4: 2, 5: 2})
        self.assertEqual(high.score, 52)
        self.assertFalse(high.at_or_above_threshold)

        whodas = get_instrument("whodas12")
        below = {n: 0 for n in range(1, 13)}
        below[1] = 4; below[2] = 4; below[3] = 3  # raw 11 = 23%
        below_result = score_answers("whodas12", below)
        self.assertEqual(below_result.score, 23)
        self.assertFalse(below_result.at_or_above_threshold)
        at = dict(below); at[4] = 1  # raw 12 = 25%
        at_result = score_answers("whodas12", at)
        self.assertEqual(at_result.score, 25)
        self.assertTrue(at_result.at_or_above_threshold)

    def test_sex_synonyms_and_audit_c_boundary(self) -> None:
        answers = {1: 1, 2: 1, 3: 1}
        for sex in ("woman", "female", "F"):
            result = score_answers("audit_c", answers, sex=sex)
            self.assertTrue(result.at_or_above_threshold)
        for sex in ("man", "male", "M"):
            result = score_answers("audit_c", answers, sex=sex)
            self.assertFalse(result.at_or_above_threshold)
        four = score_answers("audit_c", {1: 2, 2: 1, 3: 1}, sex="male")
        self.assertTrue(four.at_or_above_threshold)

    def test_des2_fractional_mean_and_validation(self) -> None:
        below = {n: 30 for n in range(1, 29)}
        below[28] = 0
        result = score_answers("des2", below)
        self.assertEqual(result.score, 28.93)
        self.assertFalse(result.at_or_above_threshold)
        at = {n: 30 for n in range(1, 29)}
        result_at = score_answers("des2", at)
        self.assertEqual(result_at.score, 30)
        self.assertTrue(result_at.at_or_above_threshold)

    def test_published_item_scales_for_substance_and_somatic_screens(self) -> None:
        audit_c = get_instrument("audit_c")
        audit = get_instrument("audit")
        expected_audit_q2 = ["1 or 2", "3 or 4", "5 or 6", "7 to 9", "10 or more"]
        for instrument in (audit_c, audit):
            with self.subTest(instrument=instrument.id):
                self.assertEqual(
                    [o.label for o in instrument.question_options(instrument.questions[1])],
                    expected_audit_q2,
                )

        taps = get_instrument("taps1")
        self.assertEqual(
            [o.label for o in taps.options],
            ["Never", "Less than monthly", "Monthly", "Weekly", "Daily or almost daily"],
        )
        self.assertEqual(
            [o.effective_score for o in taps.options],
            [0, 1, 1, 1, 1],
        )
        zero = score_answers("taps1", {n: 0 for n in range(1, 5)})
        self.assertFalse(zero.at_or_above_threshold)
        use = score_answers("taps1", {1: 1, 2: 0, 3: 0, 4: 0})
        self.assertEqual(use.score, 1)
        self.assertTrue(use.at_or_above_threshold)
        self.assertEqual(score_answers("taps1", max_answers(taps)).score, 4)

        cudit = get_instrument("cudit_r")
        self.assertEqual(
            [q.text for q in cudit.questions][2],
            "How often during the past 6 months did you find that you were not able to stop using cannabis once you had started?",
        )
        self.assertEqual(
            [o.label for o in cudit.question_options(cudit.questions[1])],
            ["Less than 1", "1 or 2", "3 or 4", "5 or 6", "7 or more"],
        )
        q8_options = cudit.question_options(cudit.questions[7])
        self.assertEqual([(o.value, o.effective_score) for o in q8_options], [(0, 0), (2, 2), (4, 4)])
        self.assertEqual(q8_options[1].label, "Yes, but not in the past 6 months")
        q8_yes = {8: 2, **{n: 0 for n in range(1, 8)}}
        self.assertEqual(score_answers("cudit_r", q8_yes).score, 2)
        q8_recent = {8: 4, **{n: 0 for n in range(1, 8)}}
        self.assertEqual(score_answers("cudit_r", q8_recent).score, 4)
        # A total of 8 on item 8 alone is impossible; 4 + 4 across items reaches threshold.
        at = {8: 4, 1: 4, **{n: 0 for n in range(2, 8)}}
        self.assertEqual(score_answers("cudit_r", at).score, 8)
        self.assertTrue(score_answers("cudit_r", at).at_or_above_threshold)

        bbgs = get_instrument("bbgs")
        self.assertIn("restless, irritable or anxious", bbgs.questions[0].text)
        self.assertIn("family or friends from knowing", bbgs.questions[1].text)
        self.assertIn("financial trouble", bbgs.questions[2].text)

        phq15 = get_instrument("phq15")
        item4 = phq15.question_options(phq15.questions[3])
        self.assertEqual(item4[-1].label, "Does not apply")
        self.assertEqual(item4[-1].effective_score, 0)
        base15 = first_answers(phq15)
        self.assertEqual(score_answers("phq15", with_answer(base15, {4: 3})).score, 0)

    def test_dsm_level1_severity_label_follows_domain_flags(self) -> None:
        instrument = get_instrument("dsm_level1")
        base = first_answers(instrument)
        mild_only = with_answer(base, {1: 1})
        result = score_answers("dsm_level1", mild_only)
        self.assertEqual(result.score, 1)
        self.assertFalse(result.at_or_above_threshold)
        self.assertEqual(result.severity_label, "No domain flag")
        elevated = score_answers("dsm_level1", with_answer(base, {1: 2}))
        self.assertTrue(elevated.at_or_above_threshold)
        self.assertEqual(elevated.severity_label, "At or above follow-up threshold")

    def test_definition_validation_rejects_malformed_catalog_entries(self) -> None:
        from dataclasses import replace
        from mental_health_check.scales import validate_instrument_definition
        from mental_health_check.scales.schema import SeverityBand, ScoringSpec

        base = get_instrument("phq2")
        bad_kind = replace(base, scoring=ScoringSpec(kind="made_up"))
        with self.assertRaises(ValueError):
            validate_instrument_definition(bad_kind)
        bad_bands = replace(
            base,
            scoring=ScoringSpec(
                bands=(SeverityBand(0, 2, "Low"), SeverityBand(4, 6, "High"))
            ),
        )
        with self.assertRaises(ValueError):
            validate_instrument_definition(bad_bands)
        bad_threshold = replace(base, threshold=99)
        with self.assertRaises(ValueError):
            validate_instrument_definition(bad_threshold)
        bad_reverse = replace(base, scoring=ScoringSpec(reverse_items=(99,)))
        with self.assertRaises(ValueError):
            validate_instrument_definition(bad_reverse)

    def test_prefill_invalid_shapes(self) -> None:
        session = Session()
        with self.assertRaises(InvalidAnswerError):
            session.start("phq9", prefill=[1, 2])  # type: ignore[arg-type]
        with self.assertRaises(InvalidAnswerError):
            session.start("phq9", prefill={99: 1})
        with self.assertRaises(InvalidAnswerError):
            session.start("phq9", prefill={1: True})


class DemographicEscalationAndCrisisTests(unittest.TestCase):
    def test_audit_c_sex_specific_cutoffs(self) -> None:
        answers = {1: 1, 2: 1, 3: 1}
        unspecified = score_answers("audit_c", answers)
        self.assertEqual(unspecified.score, 3)
        self.assertTrue(unspecified.at_or_above_threshold)
        self.assertTrue(any("women" in flag.lower() and "men" in flag.lower() for flag in unspecified.flags))
        self.assertTrue(any(link.target_id == "audit" for link in unspecified.escalations))
        female = score_answers("audit_c", answers, sex="female")
        male = score_answers("audit_c", answers, sex="male")
        self.assertTrue(female.at_or_above_threshold)
        self.assertFalse(male.at_or_above_threshold)

    def test_brief_screen_escalation_cards_and_prefill(self) -> None:
        phq = score_answers("phq2", {1: 2, 2: 1})
        self.assertIn("phq9", [link.target_id for link in phq.escalations])
        self.assertEqual(phq.escalations[0].prefill, ((1, 1), (2, 2)))
        below = score_answers("phq2", {1: 0, 2: 0})
        self.assertEqual(below.escalations, ())

        gad = score_answers("gad2", {1: 2, 2: 1})
        self.assertIn("gad7", [link.target_id for link in gad.escalations])

        session = Session()
        session.start("phq9", prefill={1: 2, 2: 1})
        self.assertEqual(session.answers[1], 2)
        self.assertEqual(session.answers[2], 1)
        self.assertIsNone(session.answers[3])
        with self.assertRaises(InvalidAnswerError):
            session.start("phq9", prefill={1: 9})

    def test_phq4_subscales_and_escalations(self) -> None:
        # Published PHQ-4 order: GAD-2 anxiety items 1-2, then PHQ-2 items 3-4.
        instrument = get_instrument("phq4")
        self.assertEqual(
            [q.text for q in instrument.questions],
            [
                "Feeling nervous, anxious, or on edge",
                "Not being able to stop or control worrying",
                "Little interest or pleasure in doing things",
                "Feeling down, depressed, or hopeless",
            ],
        )
        anxiety = score_answers("phq4", {1: 2, 2: 1, 3: 0, 4: 0})
        self.assertEqual(anxiety.score, 3)
        self.assertTrue(anxiety.at_or_above_threshold)
        self.assertEqual(anxiety.subscale("anxiety").score, 3)
        self.assertEqual(anxiety.subscale("depression").score, 0)
        self.assertEqual({link.target_id for link in anxiety.escalations}, {"gad7"})
        self.assertEqual(anxiety.escalations[0].prefill, ((1, 1), (2, 2)))
        depression = score_answers("phq4", {1: 0, 2: 0, 3: 2, 4: 1})
        self.assertEqual(depression.subscale("depression").score, 3)
        self.assertEqual({link.target_id for link in depression.escalations}, {"phq9"})
        self.assertEqual(depression.escalations[0].prefill, ((3, 1), (4, 2)))
        total_only = score_answers("phq4", {1: 2, 2: 2, 3: 0, 4: 0})
        self.assertTrue(total_only.at_or_above_threshold)
        self.assertEqual(total_only.score, 4)

    def test_all_crisis_trigger_instruments(self) -> None:
        cases = [
            ("phq9", 9),
            ("qids_sr16", 12),
            ("epds", 10),
            ("dsm_level1", 11),
            ("asq", 1),
            ("asq", 5),
            ("cssrs", 1),
        ]
        for instrument_id, item in cases:
            instrument = get_instrument(instrument_id)
            answers = first_answers(instrument)
            if instrument_id == "cssrs":
                answers = {n: 0 for n in range(1, 7)}
            options = instrument.question_options(instrument.question_by_number(item))
            nonzero = next((o.value for o in options if o.value > 0), 1)
            answers[item] = nonzero
            with self.subTest(instrument=instrument_id, item=item):
                result = score_answers(instrument_id, answers)
                self.assertIn(item, result.crisis_triggers)
                self.assertTrue(result.crisis_triggers)
                if instrument_id in ("asq", "cssrs"):
                    self.assertTrue(result.at_or_above_threshold)

    def test_asrs_cutoff_count_and_aq10_sum(self) -> None:
        asrs = get_instrument("asrs_a")
        # Shaded-box cutoffs: items 1-3 need 2+, items 4-6 need 3+.
        answers = {1: 2, 2: 2, 3: 2, 4: 2, 5: 2, 6: 2}
        three = score_answers("asrs_a", answers)
        self.assertEqual(three.score, 3)
        self.assertFalse(three.at_or_above_threshold)
        four = score_answers("asrs_a", with_answer(answers, {4: 3}))
        self.assertEqual(four.score, 4)
        self.assertTrue(four.at_or_above_threshold)

        aq = get_instrument("aq10")
        base = first_answers(aq)
        self.assertGreaterEqual(base[1], 0)
        self.assertEqual(len(score_answers("aq10", base).calculation_lines), len(aq.questions) + 1)


if __name__ == "__main__":
    unittest.main()
