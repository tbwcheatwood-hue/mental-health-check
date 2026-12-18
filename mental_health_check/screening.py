"""Scoring and in-memory session facade for Mental Health Check.

The generic declarative engine and instrument catalog live in
:mod:`mental_health_check.scales`.  This module preserves the original public
API and keeps the pure-Python, no-I/O contract.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from .instruments import Instrument, get_instrument
from .scales import (
    ABOVE_GUIDANCE,
    ABOVE_STATUS,
    BELOW_DIRECTION_STATUS,
    BELOW_GUIDANCE,
    BELOW_STATUS,
    IncompleteScreenError,
    InvalidAnswerError,
    ScreeningResult,
    UnknownInstrumentError,
    score_with_engine,
    validate_answer_value,
)


def _coerce_instrument(instrument_or_id: Instrument | str) -> Instrument:
    if isinstance(instrument_or_id, Instrument):
        try:
            canonical = get_instrument(instrument_or_id.id)
        except ValueError as exc:
            raise UnknownInstrumentError(str(exc)) from exc
        if instrument_or_id != canonical:
            raise UnknownInstrumentError(
                "Unsupported instrument definition: use a published instrument."
            )
        return canonical
    if isinstance(instrument_or_id, str):
        try:
            return get_instrument(instrument_or_id)
        except ValueError as exc:
            raise UnknownInstrumentError(str(exc)) from exc
    raise UnknownInstrumentError(f"Unknown instrument: {instrument_or_id!r}")


def score_answers(
    instrument_or_id: Instrument | str,
    answers: Mapping[int, Any] | Sequence[Any],
    *,
    sex: str | None = None,
    age: int | None = None,
) -> ScreeningResult:
    """Score one complete instrument using its declarative rules.

    ``answers`` may be a mapping keyed by question number or a sequence in
    question order.  Required answers are never invented or counted as zero.
    """

    instrument = _coerce_instrument(instrument_or_id)
    try:
        return score_with_engine(instrument, answers, sex=sex, age=age)
    except (IncompleteScreenError, InvalidAnswerError):
        raise


calculate_score = score_answers


class Session:
    """One in-memory screening session with no persistence."""

    def __init__(self) -> None:
        self._instrument: Instrument | None = None
        self._answers: dict[int, int | None] = {}
        self._result: ScreeningResult | None = None

    @property
    def current_instrument_id(self) -> str | None:
        return self._instrument.id if self._instrument is not None else None

    @property
    def instrument(self) -> Instrument | None:
        return self._instrument

    @property
    def answers(self) -> dict[int, int | None]:
        return dict(self._answers)

    @property
    def result(self) -> ScreeningResult | None:
        return self._result

    def start(
        self,
        instrument_id: str,
        *,
        prefill: Mapping[int, int] | None = None,
    ) -> Instrument:
        """Enter a screen with fresh answers, discarding any prior screen.

        ``prefill`` optionally carries validated answers from an overlapping
        brief screen into specific target question numbers.
        """

        instrument = _coerce_instrument(instrument_id)
        answers: dict[int, int | None] = {
            question.number: None for question in instrument.questions
        }
        if prefill is not None:
            if not isinstance(prefill, Mapping):
                raise InvalidAnswerError(
                    "Prefill answers must be a mapping keyed by question number."
                )
            for number, value in prefill.items():
                if (
                    isinstance(number, bool)
                    or not isinstance(number, int)
                    or number not in answers
                ):
                    raise InvalidAnswerError(
                        f"Unknown question number: {number!r}"
                    )
                if value is not None:
                    answers[number] = validate_answer_value(instrument, number, value)
        self._instrument = instrument
        self._answers = answers
        self._result = None
        return instrument

    def answer(self, question_number: int, value: int | None) -> None:
        """Set one answer and invalidate any cached result."""

        if self._instrument is None:
            raise RuntimeError("No screening screen is active.")
        valid_numbers = {question.number for question in self._instrument.questions}
        if (
            isinstance(question_number, bool)
            or not isinstance(question_number, int)
            or question_number not in valid_numbers
        ):
            raise ValueError(f"Unknown question number: {question_number!r}")
        if value is not None:
            value = validate_answer_value(
                self._instrument, question_number, value
            )
        self._answers[question_number] = value
        self._result = None

    def submit(self) -> ScreeningResult:
        """Score the current screen, or raise if a required answer is missing."""

        if self._instrument is None:
            raise IncompleteScreenError("No screening screen is active.")
        try:
            result = score_with_engine(self._instrument, self._answers)
        except IncompleteScreenError:
            raise
        self._result = result
        return result

    def retake(self) -> None:
        """Clear the current screen's answers and stay on that screen."""

        if self._instrument is None:
            self._answers = {}
        else:
            self._answers = {
                question.number: None for question in self._instrument.questions
            }
        self._result = None

    def return_home(self) -> None:
        """Discard all answers and return to the home state."""

        self._instrument = None
        self._answers = {}
        self._result = None

    go_home = return_home
    reset = return_home


# Adaptive two-stage screening entry points (unchanged public surface).
from .adaptive.engine import (  # noqa: E402
    AssessmentError,
    CrossCuttingResult,
    DomainScore,
    IncompleteAssessmentError,
    InvalidAssessmentAnswerError,
    WhodasResult,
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
    whodas_domains,
    whodas_items,
)

__all__ = [
    "ABOVE_GUIDANCE",
    "ABOVE_STATUS",
    "BELOW_DIRECTION_STATUS",
    "BELOW_GUIDANCE",
    "BELOW_STATUS",
    "AssessmentError",
    "CrossCuttingResult",
    "DomainScore",
    "IncompleteAssessmentError",
    "IncompleteScreenError",
    "InvalidAnswerError",
    "InvalidAssessmentAnswerError",
    "ScreeningResult",
    "Session",
    "UnknownInstrumentError",
    "WhodasResult",
    "acute_risk_signal",
    "calculate_score",
    "cross_cutting_domains",
    "cross_cutting_items",
    "cultural_prompts",
    "recommend_screeners",
    "score_answers",
    "score_cross_cutting",
    "score_whodas",
    "stressor_tags",
    "validate_cultural_context",
    "validate_stressors",
    "whodas_domains",
    "whodas_items",
]
