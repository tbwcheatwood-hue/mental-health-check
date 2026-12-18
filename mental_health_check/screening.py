"""Deterministic scoring and in-memory session state for Mental Health Check.

The module is pure Python and has no user-interface, storage, network, or
logging dependencies.  It scores one instrument at a time and never combines
answers or scores across instruments.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from .instruments import (
    MAX_SCORE,
    THRESHOLD,
    Instrument,
    ResponseOption,
    get_instrument,
)

ABOVE_STATUS = "At or above the follow-up threshold."
ABOVE_GUIDANCE = (
    "Consider discussing this result with a healthcare professional for "
    "further assessment."
)
BELOW_STATUS = "Below the follow-up threshold."
BELOW_GUIDANCE = (
    "This result doesn’t rule out a problem. If symptoms persist, worry you, "
    "or interfere with daily life, consider talking to a healthcare "
    "professional."
)


class UnknownInstrumentError(ValueError):
    """Raised when an instrument ID or object is not supported."""


class IncompleteScreenError(ValueError):
    """Raised when either of the two answers is missing.

    A skipped answer is never counted as zero and never produces a partial
    result.
    """


class InvalidAnswerError(ValueError):
    """Raised when an answer is not an integer from 0 to 3."""


@dataclass(frozen=True)
class ScreeningResult:
    """The complete, display-ready result for one instrument."""

    instrument: Instrument
    answers: tuple[int, int]
    score: int
    at_or_above_threshold: bool
    headline: str
    status: str
    guidance: str

    @property
    def result_text(self) -> str:
        """Return the result sentence shown first and copied verbatim."""

        return f"{self.headline} {self.status} {self.guidance}"

    @property
    def copy_text(self) -> str:
        """Return exactly what the optional copy action places on the clipboard."""

        return self.result_text

    @property
    def calculation_lines(self) -> tuple[str, ...]:
        """Explain the arithmetic without a severity label or percentage."""

        lines: list[str] = []
        for question, value in zip(self.instrument.questions, self.answers):
            option = _option_for_value(self.instrument, value)
            lines.append(f"{question.number}. {question.text} — {option.label} = {value}")
        left, right = self.answers
        lines.append(f"Total = {left} + {right} = {self.score} out of 6.")
        return tuple(lines)


def _option_for_value(instrument: Instrument, value: int) -> ResponseOption:
    for option in instrument.options:
        if option.value == value:
            return option
    raise InvalidAnswerError(
        f"Answer must be an integer from {instrument.min_score} to "
        f"{instrument.max_score}."
    )


def _coerce_instrument(instrument_or_id: Instrument | str) -> Instrument:
    if isinstance(instrument_or_id, Instrument):
        return instrument_or_id
    if isinstance(instrument_or_id, str):
        try:
            return get_instrument(instrument_or_id)
        except ValueError as exc:
            raise UnknownInstrumentError(str(exc)) from exc
    raise UnknownInstrumentError(
        f"Unknown instrument: {instrument_or_id!r}"
    )


def _validate_value(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidAnswerError("Answer must be an integer from 0 to 3.")
    if value < 0 or value > 3:
        raise InvalidAnswerError("Answer must be an integer from 0 to 3.")
    return value


def _extract_answers(
    instrument: Instrument,
    answers: Mapping[int, Any] | Sequence[Any],
) -> tuple[Any, Any]:
    """Extract questions 1 and 2 without inventing a value for a skip."""

    if isinstance(answers, Mapping):
        return answers.get(1), answers.get(2)
    if isinstance(answers, Sequence) and not isinstance(
        answers, (str, bytes, bytearray)
    ):
        if len(answers) > 2:
            raise InvalidAnswerError("Provide exactly two answers.")
        first = answers[0] if len(answers) >= 1 else None
        second = answers[1] if len(answers) >= 2 else None
        return first, second
    raise InvalidAnswerError(
        "Answers must be a mapping keyed by question number or a sequence of "
        "two answers."
    )


def score_answers(
    instrument_or_id: Instrument | str,
    answers: Mapping[int, Any] | Sequence[Any],
) -> ScreeningResult:
    """Score one complete instrument from 0 to 6.

    ``answers`` may be ``{1: value, 2: value}`` or a two-item sequence.  Both
    answers are required.  ``None`` or a missing answer raises
    :class:`IncompleteScreenError`; it is never treated as zero.
    """

    instrument = _coerce_instrument(instrument_or_id)
    first, second = _extract_answers(instrument, answers)

    if first is None or second is None:
        raise IncompleteScreenError(
            "Answer both questions before viewing a result. A skipped answer "
            "is not counted as zero."
        )

    first_value = _validate_value(first)
    second_value = _validate_value(second)
    _option_for_value(instrument, first_value)
    _option_for_value(instrument, second_value)

    score = first_value + second_value
    at_or_above = score >= instrument.threshold
    if at_or_above:
        status = ABOVE_STATUS
        guidance = ABOVE_GUIDANCE
    else:
        status = BELOW_STATUS
        guidance = BELOW_GUIDANCE

    return ScreeningResult(
        instrument=instrument,
        answers=(first_value, second_value),
        score=score,
        at_or_above_threshold=at_or_above,
        headline=f"{instrument.title}: {score}/{MAX_SCORE}.",
        status=status,
        guidance=guidance,
    )


# A readable alias for callers that prefer the shorter verb.
calculate_score = score_answers


class Session:
    """One in-memory screening session.

    The session holds answers for only the current screen.  Starting an
    instrument, returning home, resetting, retaking, or closing the app is
    represented by clearing these fields; nothing is persisted.
    """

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
        """Return a copy so callers cannot mutate session state directly."""

        return dict(self._answers)

    @property
    def result(self) -> ScreeningResult | None:
        return self._result

    def start(self, instrument_id: str) -> Instrument:
        """Enter a screen with fresh answers, discarding any prior screen."""

        instrument = _coerce_instrument(instrument_id)
        self._instrument = instrument
        self._answers = {question.number: None for question in instrument.questions}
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
            value = _validate_value(value)
        self._answers[question_number] = value
        self._result = None

    def submit(self) -> ScreeningResult:
        """Score the current screen, or raise if either answer is missing."""

        if self._instrument is None:
            raise IncompleteScreenError("No screening screen is active.")
        result = score_answers(self._instrument, self._answers)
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

    # A convenient synonym for event handlers.
    go_home = return_home

    def reset(self) -> None:
        """Discard all answers and return to the home state."""

        self.return_home()


# Adaptive two-stage screening entry points. The implementation lives in the
# UI-independent adaptive package; the core scoring contract above is unchanged.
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
