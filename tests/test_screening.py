"""Deterministic scoring and session tests (no display or external packages)."""

from __future__ import annotations

import unittest

from mental_health_check.instruments import get_instrument
from mental_health_check.screening import (
    ABOVE_GUIDANCE,
    ABOVE_STATUS,
    BELOW_GUIDANCE,
    BELOW_STATUS,
    IncompleteScreenError,
    InvalidAnswerError,
    Session,
    UnknownInstrumentError,
    calculate_score,
    score_answers,
)

EXPECTED_ABOVE = (
    "{title}: {score}/6. At or above the follow-up threshold. Consider "
    "discussing this result with a healthcare professional for further "
    "assessment."
)
EXPECTED_BELOW = (
    "{title}: {score}/6. Below the follow-up threshold. This result doesn’t "
    "rule out a problem. If symptoms persist, worry you, or interfere with "
    "daily life, consider talking to a healthcare professional."
)


class ScoringCombinationTests(unittest.TestCase):
    def test_all_16_combinations_for_both_instruments(self) -> None:
        checked = 0
        for instrument_id in ("phq2", "gad2"):
            instrument = get_instrument(instrument_id)
            for first in range(4):
                for second in range(4):
                    with self.subTest(instrument=instrument_id, answers=(first, second)):
                        result = score_answers(instrument_id, (first, second))
                        expected_score = first + second
                        expected_above = expected_score >= 3
                        template = EXPECTED_ABOVE if expected_above else EXPECTED_BELOW
                        expected_text = template.format(
                            title=instrument.title, score=expected_score
                        )

                        self.assertEqual(result.score, expected_score)
                        self.assertEqual(result.answers, (first, second))
                        self.assertEqual(result.at_or_above_threshold, expected_above)
                        self.assertEqual(
                            result.status,
                            ABOVE_STATUS if expected_above else BELOW_STATUS,
                        )
                        self.assertEqual(
                            result.guidance,
                            ABOVE_GUIDANCE if expected_above else BELOW_GUIDANCE,
                        )
                        self.assertEqual(
                            result.headline,
                            f"{instrument.title}: {expected_score}/6.",
                        )
                        self.assertEqual(result.result_text, expected_text)
                        self.assertEqual(result.copy_text, expected_text)
                        self.assertEqual(result.copy_text, result.result_text)
                        self.assertNotIn("%", result.result_text)
                        self.assertNotIn("percent", result.result_text.lower())
                        for banned in (
                            "mild",
                            "moderate",
                            "severe",
                            "diagnosis",
                            "disorder",
                            "positive",
                            "negative",
                            "rank",
                        ):
                            self.assertNotIn(banned, result.result_text.lower())
                        checked += 1
        self.assertEqual(checked, 32)

    def test_threshold_boundary_is_two_below_and_three_above(self) -> None:
        for instrument_id in ("phq2", "gad2"):
            with self.subTest(instrument=instrument_id):
                below = score_answers(instrument_id, {1: 2, 2: 0})
                self.assertEqual(below.score, 2)
                self.assertFalse(below.at_or_above_threshold)
                self.assertEqual(below.status, BELOW_STATUS)

                above = score_answers(instrument_id, {1: 2, 2: 1})
                self.assertEqual(above.score, 3)
                self.assertTrue(above.at_or_above_threshold)
                self.assertEqual(above.status, ABOVE_STATUS)

    def test_zero_is_valid_and_not_missing(self) -> None:
        for instrument_id in ("phq2", "gad2"):
            result = score_answers(instrument_id, {1: 0, 2: 0})
            self.assertEqual(result.score, 0)
            self.assertEqual(result.answers, (0, 0))
            self.assertFalse(result.at_or_above_threshold)

    def test_mapping_sequence_and_instrument_object_forms(self) -> None:
        expected = score_answers("phq2", (1, 3))
        self.assertEqual(score_answers(get_instrument("phq2"), {2: 3, 1: 1}), expected)
        self.assertEqual(score_answers("phq2", [1, 3]), expected)
        self.assertIs(calculate_score, score_answers)

    def test_max_scores_use_instrument_bounds_and_exact_threshold(self) -> None:
        for instrument_id in ("phq2", "gad2"):
            instrument = get_instrument(instrument_id)
            result = score_answers(instrument_id, (3, 3))
            self.assertEqual(result.score, instrument.max_score)
            self.assertEqual(result.headline, f"{instrument.title}: 6/6.")
            self.assertTrue(result.at_or_above_threshold)
            self.assertEqual(
                result.calculation_lines[-1],
                "Total = 3 + 3 = 6 out of 6.",
            )
        for first, second, above in ((0, 0, False), (2, 0, False), (2, 1, True), (3, 0, True)):
            with self.subTest(answers=(first, second)):
                result = score_answers("phq2", (first, second))
                self.assertEqual(result.at_or_above_threshold, above)

    def test_mapping_keys_must_be_exact_integers_one_and_two(self) -> None:
        bad_mappings = (
            {0: 1, 2: 1},
            {1: 1, 3: 1},
            {True: 1, 2: 1},
            {False: 1, 2: 1},
            {1.0: 1, 2: 1},
            {"1": 1, 2: 1},
            {1: 1, 2: 1, 3: 1},
        )
        for answers in bad_mappings:
            with self.subTest(answers=answers):
                with self.assertRaises(InvalidAnswerError):
                    score_answers("phq2", answers)  # type: ignore[arg-type]
        self.assertEqual(
            score_answers("gad2", {1: 1, 2: 2}),
            score_answers("gad2", (1, 2)),
        )

    def test_custom_or_modified_instrument_objects_are_rejected(self) -> None:
        from dataclasses import replace

        canonical = get_instrument("phq2")
        self.assertEqual(score_answers(replace(canonical), (1, 1)), score_answers("phq2", (1, 1)))
        modified = replace(canonical, threshold=0)
        with self.assertRaises(UnknownInstrumentError):
            score_answers(modified, (0, 0))
        custom = replace(canonical, id="custom")
        with self.assertRaises(UnknownInstrumentError):
            score_answers(custom, (1, 1))


class IncompleteAndInvalidAnswerTests(unittest.TestCase):
    def test_missing_answers_raise_and_never_count_as_zero(self) -> None:
        missing_cases = (
            {},
            {1: 3},
            {2: 3},
            {1: None, 2: 3},
            {1: 3, 2: None},
            {1: None, 2: None},
            [],
            [3],
            [None, 3],
            [3, None],
        )
        for instrument_id in ("phq2", "gad2"):
            for answers in missing_cases:
                with self.subTest(instrument=instrument_id, answers=answers):
                    with self.assertRaises(IncompleteScreenError):
                        score_answers(instrument_id, answers)
        # Explicit 0 is valid, but None next to 0 is still incomplete.
        with self.assertRaises(IncompleteScreenError):
            score_answers("phq2", {1: 0, 2: None})
        with self.assertRaises(IncompleteScreenError):
            score_answers("gad2", [None, 0])

    def test_invalid_answer_values_are_rejected(self) -> None:
        invalid_values = (-1, 4, 99, True, False, 1.0, 2.5, "1", [], {})
        for instrument_id in ("phq2", "gad2"):
            for value in invalid_values:
                with self.subTest(instrument=instrument_id, value=value):
                    with self.assertRaises(InvalidAnswerError):
                        score_answers(instrument_id, {1: value, 2: 1})
                    with self.assertRaises(InvalidAnswerError):
                        score_answers(instrument_id, {1: 1, 2: value})

    def test_bad_answer_container_or_length_is_rejected(self) -> None:
        for answers in ("12", b"12", 12, None, [1, 2, 3]):
            with self.subTest(answers=answers):
                with self.assertRaises(InvalidAnswerError):
                    score_answers("phq2", answers)  # type: ignore[arg-type]

    def test_unknown_instrument(self) -> None:
        for bad in ("not_a_screener", "PHQ9", "", None, 7, object()):
            with self.subTest(bad=bad):
                with self.assertRaises(UnknownInstrumentError):
                    score_answers(bad, (1, 1))  # type: ignore[arg-type]


class CalculationExplanationTests(unittest.TestCase):
    def test_phq2_calculation_lines_show_answers_and_sum(self) -> None:
        result = score_answers("phq2", {1: 1, 2: 3})
        instrument = get_instrument("phq2")
        self.assertEqual(
            result.calculation_lines,
            (
                f"1. {instrument.questions[0].text} — Several days = 1",
                f"2. {instrument.questions[1].text} — Nearly every day = 3",
                "Total = 1 + 3 = 4 out of 6.",
            ),
        )

    def test_gad2_calculation_lines_use_its_own_wording(self) -> None:
        result = score_answers("gad2", [2, 0])
        instrument = get_instrument("gad2")
        self.assertEqual(
            result.calculation_lines,
            (
                f"1. {instrument.questions[0].text} — More than half the days = 2",
                f"2. {instrument.questions[1].text} — Not at all = 0",
                "Total = 2 + 0 = 2 out of 6.",
            ),
        )
        self.assertNotIn("Depression", " ".join(result.calculation_lines))
        self.assertNotIn("%", " ".join(result.calculation_lines))


class SessionTests(unittest.TestCase):
    def test_initial_state_is_empty_home(self) -> None:
        session = Session()
        self.assertIsNone(session.current_instrument_id)
        self.assertIsNone(session.instrument)
        self.assertEqual(session.answers, {})
        self.assertIsNone(session.result)

    def test_start_sets_two_empty_answers_not_zero(self) -> None:
        session = Session()
        instrument = session.start("phq2")
        self.assertEqual(instrument.id, "phq2")
        self.assertEqual(session.current_instrument_id, "phq2")
        self.assertEqual(session.answers, {1: None, 2: None})
        self.assertIsNone(session.result)

        with self.assertRaises(IncompleteScreenError):
            session.submit()
        self.assertIsNone(session.result)

    def test_one_missing_answer_cannot_submit_or_show_partial_score(self) -> None:
        for first, second in ((2, None), (None, 0)):
            with self.subTest(first=first, second=second):
                session = Session()
                session.start("gad2")
                if first is not None:
                    session.answer(1, first)
                if second is not None:
                    session.answer(2, second)
                with self.assertRaises(IncompleteScreenError):
                    session.submit()
                self.assertIsNone(session.result)

    def test_submit_returns_and_caches_exact_result(self) -> None:
        session = Session()
        session.start("phq2")
        session.answer(1, 1)
        session.answer(2, 3)
        result = session.submit()
        self.assertEqual(result.score, 4)
        self.assertTrue(result.at_or_above_threshold)
        self.assertEqual(
            result.result_text,
            "Depression screen (PHQ-2): 4/6. At or above the follow-up "
            "threshold. Consider discussing this result with a healthcare "
            "professional for further assessment.",
        )
        self.assertIs(session.result, result)

    def test_changing_an_answer_invalidates_cache_and_changes_result(self) -> None:
        session = Session()
        session.start("gad2")
        session.answer(1, 2)
        session.answer(2, 1)
        first = session.submit()
        self.assertEqual(first.score, 3)
        self.assertTrue(first.at_or_above_threshold)

        session.answer(2, 0)
        self.assertIsNone(session.result)
        changed_to_zero = session.submit()
        self.assertEqual(changed_to_zero.score, 2)
        self.assertFalse(changed_to_zero.at_or_above_threshold)

        session.answer(2, None)
        self.assertIsNone(session.result)
        with self.assertRaises(IncompleteScreenError):
            session.submit()

        session.answer(2, 2)
        second = session.submit()
        self.assertEqual(second.score, 4)
        self.assertEqual(second.answers, (2, 2))
        self.assertIsNot(first, second)

        session.answer(1, 0)
        self.assertIsNone(session.result)
        third = session.submit()
        self.assertEqual(third.score, 2)
        self.assertFalse(third.at_or_above_threshold)

    def test_setting_an_answer_back_to_missing_is_safe(self) -> None:
        session = Session()
        session.start("phq2")
        session.answer(1, 3)
        session.answer(2, 3)
        session.submit()
        session.answer(2, None)
        self.assertIsNone(session.result)
        self.assertEqual(session.answers, {1: 3, 2: None})
        with self.assertRaises(IncompleteScreenError):
            session.submit()

    def test_editing_same_value_still_invalidates_cached_result(self) -> None:
        session = Session()
        session.start("gad2")
        session.answer(1, 2)
        session.answer(2, 1)
        first = session.submit()
        self.assertIs(session.result, first)
        session.answer(1, 2)
        self.assertIsNone(session.result)
        second = session.submit()
        self.assertEqual(second, first)
        self.assertIsNot(second, first)
        self.assertIs(session.result, second)

    def test_retaking_after_edits_clears_answers_and_result(self) -> None:
        session = Session()
        session.start("phq2")
        session.answer(1, 0)
        session.answer(2, 3)
        session.submit()
        session.answer(1, 3)
        session.answer(2, 3)
        session.retake()
        self.assertEqual(session.answers, {1: None, 2: None})
        self.assertIsNone(session.result)
        with self.assertRaises(IncompleteScreenError):
            session.submit()

    def test_answers_property_returns_a_defensive_copy(self) -> None:
        session = Session()
        session.start("phq2")
        session.answer(1, 2)
        snapshot = session.answers
        snapshot[1] = 3
        snapshot[2] = 3
        self.assertEqual(session.answers, {1: 2, 2: None})

    def test_retake_clears_answers_and_stays_on_screen(self) -> None:
        session = Session()
        session.start("phq2")
        session.answer(1, 2)
        session.answer(2, 2)
        session.submit()

        session.retake()
        self.assertEqual(session.current_instrument_id, "phq2")
        self.assertEqual(session.answers, {1: None, 2: None})
        self.assertIsNone(session.result)
        with self.assertRaises(IncompleteScreenError):
            session.submit()

    def test_return_home_and_go_home_clear_everything(self) -> None:
        for method_name in ("return_home", "go_home", "reset"):
            with self.subTest(method=method_name):
                session = Session()
                session.start("phq2")
                session.answer(1, 1)
                session.answer(2, 1)
                session.submit()
                getattr(session, method_name)()
                self.assertIsNone(session.current_instrument_id)
                self.assertIsNone(session.instrument)
                self.assertEqual(session.answers, {})
                self.assertIsNone(session.result)

    def test_retake_on_home_is_harmless(self) -> None:
        session = Session()
        session.retake()
        self.assertIsNone(session.current_instrument_id)
        self.assertEqual(session.answers, {})
        self.assertIsNone(session.result)

    def test_screens_stay_independent_and_scores_are_never_combined(self) -> None:
        session = Session()
        session.start("phq2")
        session.answer(1, 3)
        session.answer(2, 3)
        phq_result = session.submit()
        self.assertEqual(phq_result.score, 6)

        # Choosing Anxiety discards the PHQ-2 answers completely.
        session.start("gad2")
        self.assertEqual(session.current_instrument_id, "gad2")
        self.assertEqual(session.answers, {1: None, 2: None})
        self.assertIsNone(session.result)
        with self.assertRaises(IncompleteScreenError):
            session.submit()

        session.answer(1, 0)
        session.answer(2, 0)
        gad_result = session.submit()
        self.assertEqual(gad_result.score, 0)
        self.assertEqual(gad_result.instrument.id, "gad2")
        self.assertFalse(gad_result.at_or_above_threshold)
        self.assertIn("Anxiety screen (GAD-2)", gad_result.result_text)
        self.assertNotIn("PHQ", gad_result.result_text)
        self.assertNotIn("Depression", gad_result.result_text)
        self.assertEqual(session.answers, {1: 0, 2: 0})

        # Returning to Depression starts clean and cannot reuse the 6.
        session.start("phq2")
        self.assertEqual(session.answers, {1: None, 2: None})
        self.assertIsNone(session.result)

    def test_starting_a_new_screen_discards_partial_answers(self) -> None:
        session = Session()
        session.start("phq2")
        session.answer(1, 3)
        session.start("gad2")
        self.assertEqual(session.answers, {1: None, 2: None})
        self.assertIsNone(session.result)

    def test_invalid_start_leaves_existing_session_unchanged(self) -> None:
        session = Session()
        session.start("phq2")
        session.answer(1, 1)
        with self.assertRaises(UnknownInstrumentError):
            session.start("not_a_screener")
        self.assertEqual(session.current_instrument_id, "phq2")
        self.assertEqual(session.answers, {1: 1, 2: None})

    def test_answer_validation_in_session(self) -> None:
        session = Session()
        with self.assertRaises(RuntimeError):
            session.answer(1, 0)
        with self.assertRaises(IncompleteScreenError):
            session.submit()

        session.start("phq2")
        session.answer(1, 2)
        for bad_question in (0, 3, True, "1", None):
            with self.subTest(question=bad_question):
                with self.assertRaises(ValueError):
                    session.answer(bad_question, 1)  # type: ignore[arg-type]
        for bad_value in (-1, 4, True, 1.5, "2"):
            with self.subTest(value=bad_value):
                with self.assertRaises(InvalidAnswerError):
                    session.answer(2, bad_value)  # type: ignore[arg-type]
        self.assertEqual(session.answers, {1: 2, 2: None})


if __name__ == "__main__":
    unittest.main()
