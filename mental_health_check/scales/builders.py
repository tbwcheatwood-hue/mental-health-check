"""Small declarative helpers used by the instrument definition modules."""

from __future__ import annotations

from typing import Iterable, Sequence

from .schema import (
    CATEGORY_ORDER,
    BranchSpec,
    CompoundSpec,
    DemographicCutoff,
    EscalationLink,
    Instrument,
    Question,
    ResponseOption,
    ScoringSpec,
    SourceDetails,
    SubscaleSpec,
    validate_instrument_definition,
)

YES_NO: tuple[ResponseOption, ...] = (
    ResponseOption(0, "No"),
    ResponseOption(1, "Yes"),
)
YES_NO_YES_FIRST: tuple[ResponseOption, ...] = (
    ResponseOption(1, "Yes"),
    ResponseOption(0, "No"),
)
FREQ_0_3: tuple[ResponseOption, ...] = (
    ResponseOption(0, "Not at all"),
    ResponseOption(1, "Several days"),
    ResponseOption(2, "More than half the days"),
    ResponseOption(3, "Nearly every day"),
)
FREQ_0_2_PHQ2: tuple[ResponseOption, ...] = (
    ResponseOption(0, "Not at all"),
    ResponseOption(1, "Several days"),
    ResponseOption(2, "More than 1/2 the days"),
    ResponseOption(3, "Nearly every day"),
)
NEVER_0_3: tuple[ResponseOption, ...] = (
    ResponseOption(0, "Never"),
    ResponseOption(1, "Rarely"),
    ResponseOption(2, "Sometimes"),
    ResponseOption(3, "Often"),
)

STANDARD_REUSE_PUBLIC = (
    "Public-domain or open-access instrument. Reproduced for screening use with "
    "attribution to the original authors and source."
)


def freq_options(labels: Sequence[str]) -> tuple[ResponseOption, ...]:
    return tuple(ResponseOption(index, label) for index, label in enumerate(labels))


def options_with_scores(
    pairs: Sequence[tuple[int, str, int]],
) -> tuple[ResponseOption, ...]:
    return tuple(ResponseOption(value, label, score) for value, label, score in pairs)


def make_items(
    texts: Sequence[str],
    *,
    options: tuple[ResponseOption, ...] | None = None,
    scored_numbers: Iterable[int] | None = None,
    optional_numbers: Iterable[int] | None = None,
) -> tuple[Question, ...]:
    scored_set = set(scored_numbers) if scored_numbers is not None else None
    optional_set = set(optional_numbers or ())
    questions: list[Question] = []
    for index, text in enumerate(texts, start=1):
        questions.append(
            Question(
                number=index,
                text=text,
                options=options,
                scored=True if scored_set is None else index in scored_set,
                required=index not in optional_set,
            )
        )
    return tuple(questions)


def standard_about(short_name: str, *, crisis: bool = False) -> str:
    extra = (
        " Some items ask about acute safety; a positive answer opens the crisis "
        "support banner immediately."
        if crisis
        else ""
    )
    return (
        f"The {short_name} is a screening aid, not a diagnosis, and it does not "
        f"assess immediate safety.{extra}"
    )


def standard_explainer(short_name: str, threshold_note: str = "") -> str:
    tail = f" {threshold_note}" if threshold_note else ""
    return (
        f"{short_name} responses are added or scored by the published rule. "
        f"Use the stated follow-up threshold only as a prompt for further "
        f"discussion. This screen does not diagnose any condition.{tail}"
    )


def make_instrument(
    *,
    id: str,
    short_name: str,
    title: str,
    screen_name: str,
    home_description: str,
    question_stem: str,
    items: Sequence[str],
    options: tuple[ResponseOption, ...] = YES_NO,
    threshold: int | float,
    max_score: int | float,
    source: SourceDetails,
    category: str,
    question_options: dict[int, tuple[ResponseOption, ...]] | None = None,
    scored_numbers: Iterable[int] | None = None,
    optional_numbers: Iterable[int] | None = None,
    scoring: ScoringSpec | None = None,
    crisis_items: tuple[int, ...] = (),
    escalations: tuple[EscalationLink, ...] = (),
    keywords: tuple[str, ...] = (),
    estimated_minutes: float | None = None,
    brief_or_full: str = "Brief",
    about: str | None = None,
    threshold_explainer: str | None = None,
    min_score: int | float = 0,
) -> Instrument:
    questions = make_items(
        items,
        options=None,
        scored_numbers=scored_numbers,
        optional_numbers=optional_numbers,
    )
    if question_options:
        questions = tuple(
            Question(
                number=q.number,
                text=q.text,
                options=question_options.get(q.number),
                scored=q.scored,
                required=q.required,
                section=q.section,
                hint=q.hint,
            )
            for q in questions
        )
    if category not in CATEGORY_ORDER:
        raise ValueError(f"Unknown category: {category}")
    if estimated_minutes is None:
        minutes = max(1.0, round(len(items) * 0.18 * 2) / 2)
        estimated_minutes = min(15.0, minutes)
    crisis = bool(crisis_items)
    instrument = Instrument(
        id=id,
        short_name=short_name,
        screen_name=screen_name,
        title=title,
        home_description=home_description,
        question_stem=question_stem,
        questions=questions,
        options=options,
        threshold=threshold,
        min_score=min_score,
        max_score=max_score,
        source=source,
        about=about or standard_about(short_name, crisis=crisis),
        threshold_explainer=threshold_explainer
        or standard_explainer(short_name),
        category=category,
        keywords=tuple(dict.fromkeys((short_name.lower(), id, *keywords))),
        estimated_minutes=estimated_minutes,
        brief_or_full=brief_or_full,
        scoring=scoring or ScoringSpec(),
        crisis_items=crisis_items,
        escalations=escalations,
    )
    validate_instrument_definition(instrument)
    return instrument


def source_details(
    *,
    instrument_name: str,
    version: str,
    form_citation: str,
    form_url: str,
    validation_citation: str,
    validation_url: str,
    attribution: str,
    reuse_terms: str = STANDARD_REUSE_PUBLIC,
    reuse_terms_source: str = "Official form and open-access publication.",
    scoring_note: str,
    wording_note: str = "",
    license_status: str = "Public domain / free to reproduce with attribution",
    recall_period: str = "",
    authors: str = "",
    year: str = "",
) -> SourceDetails:
    return SourceDetails(
        instrument_name=instrument_name,
        version=version,
        form_citation=form_citation,
        form_url=form_url,
        validation_citation=validation_citation,
        validation_url=validation_url,
        attribution=attribution,
        reuse_terms=reuse_terms,
        reuse_terms_source=reuse_terms_source,
        scoring_note=scoring_note,
        wording_note=wording_note,
        license_status=license_status,
        recall_period=recall_period,
        authors=authors,
        year=year,
    )
