"""Declarative scoring engine for all screening instruments."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from .schema import (
    BranchSpec,
    CompoundSpec,
    Instrument,
    ResponseOption,
    ScoringSpec,
    ScreeningResult,
    SeverityBand,
    SubscaleResult,
    SubscaleSpec,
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
BELOW_DIRECTION_STATUS = "At or below the follow-up threshold."
LEGACY_IDS = {"phq2", "gad2"}


class UnknownInstrumentError(ValueError):
    """Raised when an instrument ID or object is not supported."""


class IncompleteScreenError(ValueError):
    """Raised when a required answer is missing.

    A skipped answer is never counted as zero.
    """


class InvalidAnswerError(ValueError):
    """Raised when an answer is outside the question's response choices."""


def _format_number(value: int | float) -> str:
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, float):
        return f"{value:.2f}".rstrip("0").rstrip(".")
    return str(value)


def _question_options(instrument: Instrument, question_number: int) -> tuple[ResponseOption, ...]:
    return instrument.question_options(instrument.question_by_number(question_number))


def _option_for(instrument: Instrument, question_number: int, value: int) -> ResponseOption:
    for option in _question_options(instrument, question_number):
        if option.value == value:
            return option
    raise InvalidAnswerError(
        f"Answer for item {question_number} must be one of the published choices."
    )


def validate_answer_value(
    instrument: Instrument, question_number: int, value: Any
) -> int:
    """Validate one answer against the question's published choices."""

    if isinstance(question_number, bool) or not isinstance(question_number, int):
        raise InvalidAnswerError("Question number must be a whole number.")
    try:
        instrument.question_by_number(question_number)
    except KeyError as exc:
        raise InvalidAnswerError(
            f"Unknown question number: {question_number}."
        ) from exc
    if value is None:
        raise InvalidAnswerError("Answer is required.")
    raw = _raw_value(value, question_number)
    _option_for(instrument, question_number, raw)
    return raw


def _raw_value(value: Any, question_number: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidAnswerError(f"Answer for item {question_number} must be a whole number.")
    return value


def active_question_numbers(
    instrument: Instrument, answers: Mapping[int, Any] | Sequence[Any]
) -> tuple[int, ...]:
    """Return item numbers that are currently answerable under branch gates."""

    all_numbers = tuple(q.number for q in instrument.questions)
    branch: BranchSpec | None = instrument.scoring.branch
    if branch is None:
        return all_numbers
    answer_map = _mapping_for_branch(instrument, answers)
    if branch.gate_question is not None:
        gate = answer_map.get(branch.gate_question)
        if gate is None or gate == branch.stop_value:
            return tuple(n for n in all_numbers if n not in branch.downstream)
        return all_numbers
    if branch.gate_questions:
        gates = [answer_map.get(n) for n in branch.gate_questions]
        if any(value is None for value in gates):
            active = (
                (set(all_numbers) - set(branch.downstream))
                | set(branch.gate_questions)
            )
            return tuple(n for n in all_numbers if n in active)
        if all(value == 0 for value in gates):
            return tuple(n for n in all_numbers if n not in branch.downstream)
        return all_numbers
    return all_numbers


def _mapping_for_branch(
    instrument: Instrument, answers: Mapping[int, Any] | Sequence[Any]
) -> dict[int, Any]:
    if isinstance(answers, Mapping):
        return {
            key: value
            for key, value in answers.items()
            if isinstance(key, int) and not isinstance(key, bool)
        }
    if isinstance(answers, Sequence) and not isinstance(answers, (str, bytes, bytearray)):
        result: dict[int, Any] = {}
        for index, question in enumerate(instrument.questions):
            if index < len(answers):
                result[question.number] = answers[index]
        return result
    return {}


def _normalize_answers(
    instrument: Instrument, answers: Mapping[int, Any] | Sequence[Any]
) -> dict[int, Any]:
    valid = {q.number for q in instrument.questions}
    if isinstance(answers, Mapping):
        clean: dict[int, Any] = {}
        for key, value in answers.items():
            if isinstance(key, bool) or not isinstance(key, int) or key not in valid:
                raise InvalidAnswerError(
                    f"Answers may only use question numbers 1 to {len(valid)}."
                )
            clean[key] = value
        return clean
    if isinstance(answers, Sequence) and not isinstance(answers, (str, bytes, bytearray)):
        if len(answers) > len(valid):
            raise InvalidAnswerError(f"Provide at most {len(valid)} answers.")
        clean = {}
        for index, question in enumerate(instrument.questions):
            if index < len(answers):
                clean[question.number] = answers[index]
        return clean
    raise InvalidAnswerError(
        "Answers must be a mapping keyed by question number or a sequence of answers."
    )


def _score_value(
    instrument: Instrument,
    question_number: int,
    value: int,
    reverse_items: tuple[int, ...],
) -> int:
    option = _option_for(instrument, question_number, value)
    raw = option.effective_score
    if question_number in reverse_items:
        options = instrument.question_options(instrument.question_by_number(question_number))
        highest = max(opt.effective_score for opt in options)
        raw = highest - raw
    return raw


def _band_for(score: int | float, bands: tuple[SeverityBand, ...]) -> str | None:
    for band in bands:
        if score >= band.min_score and (band.max_score is None or score <= band.max_score):
            return band.label
    return None


def _make_result(
    instrument: Instrument,
    answers: dict[int, Any],
    score: int | float,
    max_score: int | float,
    positive: bool,
    *,
    severity_label: str | None = None,
    subscale_scores: tuple[SubscaleResult, ...] = (),
    domain_scores: tuple[SubscaleResult, ...] = (),
    flags: tuple[str, ...] = (),
    notes: tuple[str, ...] = (),
    calculation_lines: tuple[str, ...] = (),
    skipped_items: tuple[int, ...] = (),
    guidance_suffix: str = "",
) -> ScreeningResult:
    is_legacy = instrument.id in LEGACY_IDS
    direction = instrument.scoring.threshold_direction
    if positive:
        status = BELOW_DIRECTION_STATUS if direction == "below" else ABOVE_STATUS
        guidance = ABOVE_GUIDANCE
    else:
        status = ABOVE_STATUS if direction == "below" else BELOW_STATUS
        guidance = BELOW_GUIDANCE
    if not is_legacy and not guidance_suffix:
        guidance_suffix = " This screen is not a diagnosis."
    guidance = guidance + guidance_suffix
    score_text = _format_number(score)
    max_text = _format_number(max_score)
    if is_legacy:
        headline = f"{instrument.title}: {score_text}/{max_text}."
    elif severity_label:
        headline = f"{instrument.title}: {score_text}/{max_text} ({severity_label})."
    else:
        headline = f"{instrument.title}: {score_text}/{max_text}."
    answer_tuple = tuple(
        answers.get(q.number) if q.number not in skipped_items else None
        for q in instrument.questions
    )
    triggers = tuple(
        n
        for n in instrument.crisis_items
        if n not in skipped_items and answers.get(n) is not None and answers.get(n) > 0
    )
    positive_domains = {
        item.id for item in (*subscale_scores, *domain_scores) if item.positive
    }
    escalations = (
        tuple(
            link
            for link in instrument.escalations
            if not link.domain or link.domain in positive_domains
        )
        if positive
        else ()
    )
    return ScreeningResult(
        instrument=instrument,
        answers=answer_tuple,
        score=score,
        at_or_above_threshold=positive,
        headline=headline,
        status=status,
        guidance=guidance,
        max_score=max_score,
        severity_label=severity_label,
        subscale_scores=subscale_scores,
        domain_scores=domain_scores,
        flags=flags,
        crisis_triggers=triggers,
        escalations=escalations,
        notes=notes,
        calculation_lines=calculation_lines,
        skipped_items=skipped_items,
    )


def _item_lines(
    instrument: Instrument,
    answers: dict[int, Any],
    active: tuple[int, ...],
    scoring: ScoringSpec,
    reverse_items: tuple[int, ...],
) -> tuple[str, ...]:
    lines: list[str] = []
    for question in instrument.questions:
        if question.number not in active or not question.scored:
            continue
        value = answers.get(question.number)
        if value is None:
            continue
        option = _option_for(instrument, question.number, value)
        effective = _score_value(instrument, question.number, value, reverse_items)
        suffix = ""
        if question.number in reverse_items:
            suffix = " (reverse-scored)"
        lines.append(
            f"{question.number}. {question.text} — {option.label} = {effective}{suffix}"
        )
    return tuple(lines)


def _sum_values(
    instrument: Instrument,
    answers: dict[int, Any],
    active: tuple[int, ...],
    reverse_items: tuple[int, ...],
) -> tuple[int, list[int]]:
    values: list[int] = []
    total = 0
    for question in instrument.questions:
        if question.number not in active or not question.scored:
            continue
        value = answers.get(question.number)
        if value is None:
            continue
        effective = _score_value(instrument, question.number, value, reverse_items)
        values.append(effective)
        total += effective
    return total, values


def _active_required_questions(
    instrument: Instrument, answers: dict[int, Any], active: tuple[int, ...]
) -> list[int]:
    missing: list[int] = []
    for question in instrument.questions:
        if question.number not in active:
            continue
        if question.required and answers.get(question.number) is None:
            missing.append(question.number)
    return missing


def _band_label_from_spec(
    instrument: Instrument, scoring: ScoringSpec, score: int | float
) -> str | None:
    return _band_for(score, scoring.bands)


def _format_answer_label(instrument: Instrument, question_number: int, value: int) -> str:
    return _option_for(instrument, question_number, value).label


def _sum_error_message(instrument: Instrument) -> str:
    count = sum(1 for q in instrument.questions if q.required)
    if count == 2 and instrument.id in LEGACY_IDS:
        return (
            "Answer both questions before viewing a result. A skipped answer "
            "is not counted as zero."
        )
    return (
        "Answer every required question before viewing a result. A skipped "
        "answer is not counted as zero."
    )


def score_with_engine(
    instrument: Instrument,
    answers_input: Mapping[int, Any] | Sequence[Any],
    *,
    sex: str | None = None,
    age: int | None = None,
) -> ScreeningResult:
    """Score one complete instrument using its declarative scoring spec."""

    raw_answers = _normalize_answers(instrument, answers_input)
    active = active_question_numbers(instrument, raw_answers)
    skipped = tuple(q.number for q in instrument.questions if q.number not in active)

    # Validate provided values first, including optional and inactive values when present.
    clean_answers: dict[int, Any] = {}
    for question in instrument.questions:
        value = raw_answers.get(question.number)
        if value is None:
            clean_answers[question.number] = None
            continue
        value = _raw_value(value, question.number)
        _option_for(instrument, question.number, value)
        clean_answers[question.number] = value

    missing = _active_required_questions(instrument, clean_answers, active)
    if missing:
        raise IncompleteScreenError(_sum_error_message(instrument))

    scoring = instrument.scoring
    kind = scoring.kind
    reverse_items = scoring.reverse_items
    flags: list[str] = []
    notes: list[str] = []

    if kind == "subscales":
        subscale_results: list[SubscaleResult] = []
        total = 0
        max_total: int | float = 0
        any_positive = False
        for sub in scoring.subscales:
            raw_total = 0
            for number in sub.item_numbers:
                if number not in active:
                    continue
                question = instrument.question_by_number(number)
                if not question.scored:
                    continue
                value = clean_answers.get(number)
                if value is None:
                    continue
                raw_total += _score_value(
                    instrument, number, value, sub.reverse_items or reverse_items
                )
            count = sum(
                1
                for number in sub.item_numbers
                if number in active and instrument.question_by_number(number).scored
            )
            if sub.mean_items:
                scaled = raw_total / count if count else 0
            else:
                scaled = raw_total * sub.multiplier
            if sub.max_score is not None:
                sub_max = sub.max_score
            else:
                sub_max = 0
                for number in sub.item_numbers:
                    q = instrument.question_by_number(number)
                    if not q.scored:
                        continue
                    opt_scores = [
                        o.effective_score for o in instrument.question_options(q)
                    ]
                    sub_max += max(opt_scores) if opt_scores else 0
                if sub.mean_items:
                    sub_max = sub_max / count if count else 0
                else:
                    sub_max *= sub.multiplier
            band = _band_for(scaled, sub.bands)
            threshold = sub.threshold
            direction = scoring.threshold_direction
            if threshold is None:
                positive_sub = False
            elif direction == "below":
                positive_sub = scaled <= threshold
            else:
                positive_sub = scaled >= threshold
            any_positive = any_positive or positive_sub
            subscale_results.append(
                SubscaleResult(
                    id=sub.id,
                    name=sub.name,
                    raw_score=raw_total,
                    score=scaled,
                    max_score=sub_max,
                    band=band or "",
                    positive=positive_sub,
                )
            )
            total += scaled
            max_total += sub_max
        if len(scoring.subscales) == 1:
            single = subscale_results[0]
            total = single.score
            max_total = single.max_score
            any_positive = single.positive
            severity = single.band or None
        else:
            severity = None
        lines = list(_item_lines(instrument, clean_answers, active, scoring, reverse_items))
        for sub_result in subscale_results:
            sub_spec = next(s for s in scoring.subscales if s.id == sub_result.id)
            mult = sub_spec.multiplier
            if mult != 1:
                lines.append(
                    f"{sub_result.name}: raw {sub_result.raw_score} x {mult} = {_format_number(sub_result.score)}"
                )
            elif sub_spec.mean_items:
                lines.append(
                    f"{sub_result.name}: raw {sub_result.raw_score} mean = {_format_number(sub_result.score)}"
                )
            else:
                lines.append(f"{sub_result.name}: {_format_number(sub_result.score)}")
        lines.append(
            f"Total = {_format_number(total)} out of {_format_number(max_total)}."
        )
        return _make_result(
            instrument,
            clean_answers,
            total,
            max_total,
            any_positive,
            severity_label=severity,
            subscale_scores=tuple(subscale_results),
            flags=tuple(flags),
            notes=tuple(notes),
            calculation_lines=tuple(lines),
            skipped_items=skipped,
        )

    if kind == "domain_max":
        domain_results: list[SubscaleResult] = []
        total = 0
        max_total: int | float = 0
        group_lines: list[str] = []
        for group_id, item_numbers in scoring.domain_max_groups:
            group_values: list[int] = []
            group_max = 0
            for number in item_numbers:
                question = instrument.question_by_number(number)
                if number not in active or not question.scored:
                    continue
                value = clean_answers.get(number)
                if value is None:
                    continue
                group_values.append(
                    _score_value(instrument, number, value, reverse_items)
                )
                opts = instrument.question_options(question)
                group_max += max(o.effective_score for o in opts)
            domain_score = max(group_values) if group_values else 0
            total += domain_score
            domain_cap = 0
            for number in item_numbers:
                q = instrument.question_by_number(number)
                if q.scored:
                    opts = instrument.question_options(q)
                    domain_cap = max(domain_cap, max(o.effective_score for o in opts))
            max_total += domain_cap
            domain_results.append(
                SubscaleResult(
                    id=group_id,
                    name=group_id.replace("_", " ").title(),
                    raw_score=domain_score,
                    score=domain_score,
                    max_score=domain_cap,
                )
            )
            group_lines.append(
                f"{group_id.replace('_', ' ').title()}: max({', '.join(str(v) for v in group_values)}) = {domain_score}"
            )
        lines = list(_item_lines(instrument, clean_answers, active, scoring, reverse_items))
        lines.extend(group_lines)
        lines.append(
            f"Total = {_format_number(total)} of max possible out of {_format_number(max_total)}."
        )
        positive = total >= instrument.threshold if scoring.threshold_direction == "above" else total <= instrument.threshold
        severity = _band_label_from_spec(instrument, scoring, total)
        return _make_result(
            instrument,
            clean_answers,
            total,
            max_total,
            positive,
            severity_label=severity,
            domain_scores=tuple(domain_results),
            flags=tuple(flags),
            notes=tuple(notes),
            calculation_lines=tuple(lines),
            skipped_items=skipped,
        )

    if kind == "mean_percentage":
        values: list[int] = []
        for question in instrument.questions:
            if question.number not in active or not question.scored:
                continue
            value = clean_answers.get(question.number)
            if value is None:
                continue
            values.append(_score_value(instrument, question.number, value, reverse_items))
        mean = sum(values) / len(values) if values else 0.0
        max_score = 100
        positive = mean >= instrument.threshold
        severity = _band_label_from_spec(instrument, scoring, mean)
        lines = list(_item_lines(instrument, clean_answers, active, scoring, reverse_items))
        lines.append(
            f"Mean = {_format_number(sum(values))} / {len(values)} = {_format_number(mean)} out of {max_score}."
        )
        return _make_result(
            instrument,
            clean_answers,
            round(mean, 2),
            max_score,
            positive,
            severity_label=severity,
            flags=tuple(flags),
            notes=tuple(notes),
            calculation_lines=tuple(lines),
            skipped_items=skipped,
        )

    if kind == "percentage":
        total_raw, effective_values = _sum_values(
            instrument, clean_answers, active, reverse_items
        )
        max_raw = 0
        for q in instrument.questions:
            if q.scored:
                opts = instrument.question_options(q)
                max_raw += max(o.effective_score for o in opts)
        percent = int((total_raw * 100 * 2 + max_raw) // (2 * max_raw)) if max_raw else 0
        positive = percent >= instrument.threshold if scoring.threshold_direction == "above" else percent <= instrument.threshold
        domain_results = []
        for group_id, item_numbers in scoring.domain_max_groups:
            group_raw = 0
            group_max = 0
            for number in item_numbers:
                q = instrument.question_by_number(number)
                if not q.scored:
                    continue
                opts = instrument.question_options(q)
                group_max += max(o.effective_score for o in opts)
                value = clean_answers.get(number)
                if value is not None and number in active:
                    group_raw += _score_value(instrument, number, value, reverse_items)
            group_pct = int((group_raw * 100 * 2 + group_max) // (2 * group_max)) if group_max else 0
            domain_results.append(
                SubscaleResult(
                    id=group_id,
                    name=group_id.replace("_", " ").title(),
                    raw_score=group_raw,
                    score=group_pct,
                    max_score=100,
                )
            )
        lines = list(_item_lines(instrument, clean_answers, active, scoring, reverse_items))
        lines.append(
            f"Raw total = {total_raw} out of {max_raw}; percentage score = {percent} out of 100."
        )
        severity = _band_label_from_spec(instrument, scoring, percent)
        return _make_result(
            instrument,
            clean_answers,
            percent,
            100,
            positive,
            severity_label=severity,
            domain_scores=tuple(domain_results),
            flags=tuple(flags),
            notes=tuple(notes),
            calculation_lines=tuple(lines),
            skipped_items=skipped,
        )

    if kind == "cutoff_count":
        cutoffs = dict(scoring.item_cutoffs)
        qualifying = 0
        for question in instrument.questions:
            if question.number not in active or not question.scored:
                continue
            value = clean_answers.get(question.number)
            if value is None:
                continue
            cutoff = cutoffs.get(question.number, 0)
            if value >= cutoff:
                qualifying += 1
        max_score = sum(1 for q in instrument.questions if q.scored)
        positive = qualifying >= instrument.threshold
        lines = list(_item_lines(instrument, clean_answers, active, scoring, reverse_items))
        lines.append(
            f"Threshold items = {qualifying} out of {max_score} (follow-up threshold {_format_number(instrument.threshold)})."
        )
        severity = _band_label_from_spec(instrument, scoring, qualifying)
        return _make_result(
            instrument,
            clean_answers,
            qualifying,
            max_score,
            positive,
            severity_label=severity,
            flags=tuple(flags),
            notes=tuple(notes),
            calculation_lines=tuple(lines),
            skipped_items=skipped,
        )

    if kind == "domain_flags":
        thresholds = dict(scoring.domain_thresholds)
        domain_results = []
        any_elevated = False
        for group_id, item_numbers in scoring.domain_max_groups:
            values: list[int] = []
            for number in item_numbers:
                value = clean_answers.get(number)
                if value is not None and number in active:
                    values.append(_score_value(instrument, number, value, reverse_items))
            peak = max(values) if values else 0
            limit = thresholds.get(group_id, 2)
            elevated = peak >= limit
            any_elevated = any_elevated or elevated
            domain_results.append(
                SubscaleResult(
                    id=group_id,
                    name=group_id.replace("_", " ").title(),
                    raw_score=peak,
                    score=sum(values),
                    max_score=4 * len(item_numbers),
                    band="Elevated" if elevated else "Within range",
                    positive=elevated,
                )
            )
            if elevated:
                flags.append(f"domain elevated: {group_id}")
        total, _ = _sum_values(instrument, clean_answers, active, reverse_items)
        max_total = 0
        for q in instrument.questions:
            if q.scored:
                max_total += max(o.effective_score for o in instrument.question_options(q))
        lines = list(_item_lines(instrument, clean_answers, active, scoring, reverse_items))
        lines.append(
            f"Domain flags = {sum(1 for d in domain_results if d.positive)} elevated; total = {_format_number(total)} out of {_format_number(max_total)}."
        )
        severity = _band_for(1 if any_elevated else 0, scoring.bands)
        return _make_result(
            instrument,
            clean_answers,
            total,
            max_total,
            any_elevated,
            severity_label=severity,
            domain_scores=tuple(domain_results),
            flags=tuple(flags),
            notes=tuple(notes),
            calculation_lines=tuple(lines),
            skipped_items=skipped,
        )

    if kind == "cssrs":
        # Branching is already applied; any positive ideation/behavior is a positive screen.
        yes_numbers = [
            n
            for n in active
            if clean_answers.get(n) is not None and clean_answers.get(n) > 0
        ]
        score = len(yes_numbers)
        max_score = len([q for q in instrument.questions if q.scored])
        positive = bool(yes_numbers)
        if 6 in yes_numbers:
            triage = "High"
        elif any(n in yes_numbers for n in (3, 4, 5)):
            triage = "Moderate"
        elif any(n in yes_numbers for n in (1, 2)):
            triage = "Low"
        else:
            triage = None
        lines = list(_item_lines(instrument, clean_answers, active, scoring, reverse_items))
        lines.append(
            f"Positive items = {score}; triage = {triage or 'none'}."
        )
        return _make_result(
            instrument,
            clean_answers,
            score,
            max_score,
            positive,
            severity_label=triage,
            flags=(f"triage: {triage}" if triage else (),),
            notes=tuple(notes),
            calculation_lines=tuple(lines),
            skipped_items=skipped,
            guidance_suffix=" Contact local emergency services or a crisis line now if there is immediate danger. This screen is not a diagnosis.",
        )

    # sum, branch, compound
    total, effective_values = _sum_values(instrument, clean_answers, active, reverse_items)
    max_total = 0
    if scoring.kind == "compound" and scoring.compound is not None:
        for q in instrument.questions:
            if q.scored:
                opts = instrument.question_options(q)
                max_total += max(o.effective_score for o in opts)
    else:
        for q in instrument.questions:
            if q.scored:
                opts = instrument.question_options(q)
                max_total += max(o.effective_score for o in opts)
    positive = total >= instrument.threshold if scoring.threshold_direction == "above" else total <= instrument.threshold
    compound = scoring.compound
    if compound is not None:
        conditions: list[bool] = []
        if compound.min_total is not None:
            conditions.append(total >= compound.min_total)
        if compound.min_yes_count is not None:
            yes_count = sum(
                1
                for number in compound.yes_count_items
                if clean_answers.get(number) is not None
                and clean_answers.get(number) >= compound.yes_value
            )
            conditions.append(yes_count >= compound.min_yes_count)
            flags.append(
                f"items endorsed: {yes_count} (needs {compound.min_yes_count})"
            )
        if compound.cooccurrence_item is not None:
            value = clean_answers.get(compound.cooccurrence_item)
            met = value is not None and value >= compound.yes_value
            conditions.append(met)
            flags.append("co-occurrence confirmed" if met else "co-occurrence not confirmed")
        if compound.impairment_item is not None:
            value = clean_answers.get(compound.impairment_item)
            met = value is not None and value >= compound.impairment_min
            conditions.append(met)
            flags.append("impairment threshold met" if met else "impairment threshold not met")
        for number in compound.require_all_positive:
            value = clean_answers.get(number)
            conditions.append(value is not None and value > 0)
        if compound.require_any_positive:
            conditions.append(
                any(
                    clean_answers.get(number) is not None
                    and clean_answers.get(number) > 0
                    for number in compound.require_any_positive
                )
            )
        for label, item_numbers, minimum in compound.cluster_min_counts:
            count = sum(
                1
                for number in item_numbers
                if clean_answers.get(number) is not None and clean_answers.get(number) > 0
            )
            conditions.append(count >= minimum)
            flags.append(f"cluster {label}: {count} (needs {minimum})")
        positive = all(conditions) if conditions else positive
    if scoring.demographic_cutoffs:
        normalized_sex = None
        if isinstance(sex, str):
            key = sex.strip().lower()
            if key in {"female", "woman", "women", "f"}:
                normalized_sex = "female"
            elif key in {"male", "man", "men", "m"}:
                normalized_sex = "male"
        matched = next(
            (
                c
                for c in scoring.demographic_cutoffs
                if normalized_sex is not None and c.group == normalized_sex
            ),
            None,
        )
        if matched is not None:
            positive = total >= matched.threshold
            flags.append(f"cutoff used for {matched.label}: {matched.threshold}")
        else:
            cutoff_text = "; ".join(
                f"{c.label} {c.threshold}" for c in scoring.demographic_cutoffs
            )
            flags.append(f"cutoffs shown: {cutoff_text}")
    lines = list(_item_lines(instrument, clean_answers, active, scoring, reverse_items))
    if len(effective_values) == 2 and instrument.id in LEGACY_IDS:
        lines.append(
            f"Total = {effective_values[0]} + {effective_values[1]} = "
            f"{_format_number(total)} out of {_format_number(max_total)}."
        )
    elif effective_values:
        lines.append(
            "Total = "
            + " + ".join(str(v) for v in effective_values)
            + f" = {_format_number(total)} out of {_format_number(max_total)}."
        )
    else:
        lines.append(
            f"Total = {_format_number(total)} out of {_format_number(max_total)}."
        )
    if compound is not None:
        lines.extend(flags)
    severity = _band_label_from_spec(instrument, scoring, total)
    subscale_results: list[SubscaleResult] = []
    if scoring.subscales:
        for sub in scoring.subscales:
            raw_total = 0
            for number in sub.item_numbers:
                if number not in active:
                    continue
                question = instrument.question_by_number(number)
                if not question.scored:
                    continue
                value = clean_answers.get(number)
                if value is None:
                    continue
                raw_total += _score_value(
                    instrument, number, value, sub.reverse_items or reverse_items
                )
            count = sum(
                1
                for number in sub.item_numbers
                if number in active and instrument.question_by_number(number).scored
            )
            if sub.mean_items:
                scaled = raw_total / count if count else 0
            else:
                scaled = raw_total * sub.multiplier
            sub_max = sub.max_score
            if sub_max is None:
                sub_max = 0
                for number in sub.item_numbers:
                    q = instrument.question_by_number(number)
                    if q.scored:
                        sub_max += max(o.effective_score for o in instrument.question_options(q))
                if sub.mean_items:
                    sub_max = sub_max / count if count else 0
                else:
                    sub_max *= sub.multiplier
            band = _band_for(scaled, sub.bands)
            sub_positive = False
            if sub.threshold is not None:
                if scoring.threshold_direction == "below":
                    sub_positive = scaled <= sub.threshold
                else:
                    sub_positive = scaled >= sub.threshold
            subscale_results.append(
                SubscaleResult(
                    id=sub.id,
                    name=sub.name,
                    raw_score=raw_total,
                    score=scaled,
                    max_score=sub_max,
                    band=band or "",
                    positive=sub_positive,
                )
            )
            if sub.mean_items:
                lines.append(
                    f"{sub.name}: raw {raw_total} mean = {_format_number(scaled)} out of {_format_number(sub_max)}."
                )
            else:
                lines.append(
                    f"{sub.name}: {_format_number(scaled)} out of {_format_number(sub_max)}."
                )
    return _make_result(
        instrument,
        clean_answers,
        total,
        max_total,
        positive,
        severity_label=severity,
        subscale_scores=tuple(subscale_results),
        flags=tuple(flags),
        notes=tuple(notes),
        calculation_lines=tuple(lines),
        skipped_items=skipped,
    )


# Public alias used by the top-level screening facade.
calculate_score = score_with_engine
