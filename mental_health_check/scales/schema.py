"""Declarative instrument schema for the screening library.

This module has no UI or I/O dependencies.  Definitions are immutable tuples so
the same catalog can be presented by Tk, a test harness, or another front end.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping


@dataclass(frozen=True)
class ResponseOption:
    """One response choice. ``score`` overrides ``value`` when present."""

    value: int
    label: str
    score: int | None = None

    @property
    def effective_score(self) -> int:
        return self.value if self.score is None else self.score


@dataclass(frozen=True)
class Question:
    """One item. ``options`` overrides the instrument-level default."""

    number: int
    text: str
    options: tuple[ResponseOption, ...] | None = None
    scored: bool = True
    required: bool = True
    section: str = ""
    hint: str = ""


@dataclass(frozen=True)
class SourceDetails:
    """Source, attribution, licensing, and reuse information."""

    instrument_name: str
    version: str
    form_citation: str
    form_url: str
    validation_citation: str
    validation_url: str
    attribution: str
    reuse_terms: str
    reuse_terms_source: str
    scoring_note: str
    wording_note: str
    license_status: str = ""
    recall_period: str = ""
    authors: str = ""
    year: str = ""

    def display_lines(self) -> tuple[str, ...]:
        lines = [
            f"Instrument: {self.instrument_name}",
            f"Version: {self.version}",
            f"Form source: {self.form_citation}",
            f"Form URL: {self.form_url}",
            f"Validation: {self.validation_citation}",
            f"Validation URL: {self.validation_url}",
            f"Attribution: {self.attribution}",
            f"Reuse terms: {self.reuse_terms}",
            f"Reuse terms source: {self.reuse_terms_source}",
            f"Scoring: {self.scoring_note}",
            f"Wording: {self.wording_note}",
        ]
        if self.license_status:
            lines.append(f"License: {self.license_status}")
        if self.recall_period:
            lines.append(f"Recall period: {self.recall_period}")
        if self.authors:
            lines.append(f"Authors: {self.authors}")
        if self.year:
            lines.append(f"Year: {self.year}")
        return tuple(lines)


@dataclass(frozen=True)
class SeverityBand:
    """A score range label, used for display only (never a diagnosis)."""

    min_score: int | float
    max_score: int | float | None
    label: str


@dataclass(frozen=True)
class SubscaleSpec:
    """Declarative subscale or domain mapping."""

    id: str
    name: str
    item_numbers: tuple[int, ...]
    multiplier: int = 1
    reverse_items: tuple[int, ...] = ()
    bands: tuple[SeverityBand, ...] = ()
    threshold: int | float | None = None
    max_score: int | float | None = None
    mean_items: bool = False


@dataclass(frozen=True)
class BranchSpec:
    """Optional gating rule for skipping downstream items."""

    gate_question: int | None = None
    stop_value: int = 0
    gate_questions: tuple[int, ...] = ()
    downstream: tuple[int, ...] = ()


@dataclass(frozen=True)
class CompoundSpec:
    """Rules that require several conditions at once (for example MDQ/PCL-5)."""

    min_total: int | float | None = None
    yes_count_items: tuple[int, ...] = ()
    min_yes_count: int | None = None
    cooccurrence_item: int | None = None
    impairment_item: int | None = None
    impairment_min: int = 2
    require_all_positive: tuple[int, ...] = ()
    require_any_positive: tuple[int, ...] = ()
    cluster_min_counts: tuple[tuple[str, tuple[int, ...], int], ...] = ()
    yes_value: int = 1


@dataclass(frozen=True)
class DemographicCutoff:
    """Optional group-specific cutoff shown without forcing personal data."""

    group: str
    label: str
    threshold: int | float


@dataclass(frozen=True)
class EscalationLink:
    """A brief-to-full follow-up prompt shown when the brief screen is positive."""

    target_id: str
    label: str
    prefill: tuple[tuple[int, int], ...] = ()
    domain: str = ""


@dataclass(frozen=True)
class ScoringSpec:
    """Declarative scoring mechanics handled by scales.engine."""

    kind: str = "sum"
    reverse_items: tuple[int, ...] = ()
    subscales: tuple[SubscaleSpec, ...] = ()
    domain_max_groups: tuple[tuple[str, tuple[int, ...]], ...] = ()
    domain_thresholds: tuple[tuple[str, int | float], ...] = ()
    branch: BranchSpec | None = None
    compound: CompoundSpec | None = None
    bands: tuple[SeverityBand, ...] = ()
    threshold_direction: str = "above"
    item_cutoffs: tuple[tuple[int, int | float], ...] = ()
    min_items_meeting_cutoff: int | None = None
    demographic_cutoffs: tuple[DemographicCutoff, ...] = ()


@dataclass(frozen=True)
class Instrument:
    """Everything a front end needs to present and score one screen."""

    id: str
    short_name: str
    screen_name: str
    title: str
    home_description: str
    question_stem: str
    questions: tuple[Question, ...]
    options: tuple[ResponseOption, ...]
    threshold: int | float
    min_score: int | float
    max_score: int | float
    source: SourceDetails
    about: str
    threshold_explainer: str
    category: str = "Other"
    keywords: tuple[str, ...] = ()
    estimated_minutes: float = 1.0
    brief_or_full: str = "Brief"
    scoring: ScoringSpec = field(default_factory=ScoringSpec)
    crisis_items: tuple[int, ...] = ()
    escalations: tuple[EscalationLink, ...] = ()

    @property
    def item_count(self) -> int:
        return len(self.questions)

    @property
    def scoring_item_count(self) -> int:
        return sum(1 for q in self.questions if q.scored)

    @property
    def subscales(self) -> tuple[SubscaleSpec, ...]:
        return self.scoring.subscales

    @property
    def reverse_items(self) -> tuple[int, ...]:
        return self.scoring.reverse_items

    def question_options(self, question: Question) -> tuple[ResponseOption, ...]:
        return question.options if question.options is not None else self.options

    def question_by_number(self, number: int) -> Question:
        for question in self.questions:
            if question.number == number:
                return question
        raise KeyError(number)

    def search_text(self) -> str:
        parts = [
            self.id,
            self.short_name,
            self.screen_name,
            self.title,
            self.home_description,
            self.category,
            self.brief_or_full,
            " ".join(self.keywords),
        ]
        parts.extend(q.text for q in self.questions)
        return " ".join(parts).lower()


@dataclass(frozen=True)
class SubscaleResult:
    id: str
    name: str
    raw_score: int | float
    score: int | float
    max_score: int | float
    band: str = ""
    positive: bool = False


@dataclass(frozen=True)
class ScreeningResult:
    """The complete, display-ready result for one instrument."""

    instrument: Instrument
    answers: tuple[int | None, ...]
    score: int | float
    at_or_above_threshold: bool
    headline: str
    status: str
    guidance: str
    max_score: int | float | None = None
    severity_label: str | None = None
    subscale_scores: tuple[SubscaleResult, ...] = ()
    domain_scores: tuple[SubscaleResult, ...] = ()
    flags: tuple[str, ...] = ()
    crisis_triggers: tuple[int, ...] = ()
    escalations: tuple[EscalationLink, ...] = ()
    notes: tuple[str, ...] = ()
    calculation_lines: tuple[str, ...] = ()
    skipped_items: tuple[int, ...] = ()

    @property
    def positive(self) -> bool:
        return self.at_or_above_threshold

    @property
    def escalation_links(self) -> tuple[EscalationLink, ...]:
        return self.escalations

    @property
    def subscales(self) -> tuple[SubscaleResult, ...]:
        return self.subscale_scores

    @property
    def domains(self) -> tuple[SubscaleResult, ...]:
        return self.domain_scores

    @property
    def crisis_triggered(self) -> bool:
        return bool(self.crisis_triggers)

    @property
    def result_text(self) -> str:
        return f"{self.headline} {self.status} {self.guidance}"

    @property
    def copy_text(self) -> str:
        return self.result_text

    def subscale(self, subscale_id: str) -> SubscaleResult | None:
        needle = str(subscale_id).strip().lower().removeprefix("cluster_")
        for item in self.subscale_scores:
            if item.id == subscale_id or item.id.lower().removeprefix("cluster_") == needle:
                return item
            if item.name.lower() == f"cluster {needle}":
                return item
        return None

    def domain(self, domain_id: str) -> SubscaleResult | None:
        needle = str(domain_id).strip().lower()
        for item in self.domain_scores:
            if item.id == domain_id or item.id.lower() == needle:
                return item
        return None


CATEGORY_ORDER: tuple[str, ...] = (
    "Quick Triage",
    "Depression",
    "Anxiety & Panic",
    "Trauma & PTSD",
    "Bipolar",
    "Substance Use",
    "OCD & Personality",
    "Neurodevelopmental",
    "Eating & Somatic",
    "Stress & Functioning",
    "Safety",
)


VALID_SCORING_KINDS = frozenset(
    {
        "sum",
        "subscales",
        "domain_max",
        "mean_percentage",
        "percentage",
        "cutoff_count",
        "domain_flags",
        "cssrs",
        "compound",
    }
)


def _validate_bands(
    instrument_id: str,
    label: str,
    bands: tuple[SeverityBand, ...],
    expected_max: int | float | None,
) -> None:
    if not bands:
        return
    expected_start: int | float = 0
    for band in bands:
        if band.min_score != expected_start:
            raise ValueError(
                f"{instrument_id}: {label} bands must be contiguous from 0"
            )
        if band.max_score is None:
            if band is not bands[-1]:
                raise ValueError(
                    f"{instrument_id}: {label} only the last band may be open-ended"
                )
            break
        if band.max_score < band.min_score:
            raise ValueError(f"{instrument_id}: {label} band range is reversed")
        expected_start = band.max_score + 1
    if expected_max is not None and bands[-1].max_score is not None:
        if bands[-1].max_score != expected_max:
            raise ValueError(
                f"{instrument_id}: {label} bands must end at {expected_max}"
            )


def validate_instrument_definition(instrument: Instrument) -> None:
    """Raise ValueError if an instrument definition is malformed."""

    if not instrument.id or not instrument.id.replace("_", "").isalnum():
        raise ValueError(f"Invalid instrument id: {instrument.id!r}")
    numbers = [q.number for q in instrument.questions]
    if numbers != list(range(1, len(numbers) + 1)):
        raise ValueError(f"{instrument.id}: question numbers must run 1..n")
    if not isinstance(instrument.min_score, (int, float)) or isinstance(
        instrument.min_score, bool
    ):
        raise ValueError(f"{instrument.id}: min_score must be a number")
    if not isinstance(instrument.max_score, (int, float)) or isinstance(
        instrument.max_score, bool
    ):
        raise ValueError(f"{instrument.id}: max_score must be a number")
    if instrument.max_score <= instrument.min_score:
        raise ValueError(f"{instrument.id}: max_score must exceed min_score")
    if not isinstance(instrument.threshold, (int, float)) or isinstance(
        instrument.threshold, bool
    ):
        raise ValueError(f"{instrument.id}: threshold must be a number")
    if not (instrument.min_score <= instrument.threshold <= instrument.max_score):
        raise ValueError(f"{instrument.id}: threshold must be inside score range")
    if not instrument.options and not all(q.options for q in instrument.questions):
        raise ValueError(f"{instrument.id}: missing response options")
    for q in instrument.questions:
        if not str(q.text).strip():
            raise ValueError(f"{instrument.id}: empty question text for item {q.number}")
        options = instrument.question_options(q)
        if not options:
            raise ValueError(f"{instrument.id}: missing response options for item {q.number}")
        values = [opt.value for opt in options]
        if any(isinstance(value, bool) or not isinstance(value, int) for value in values):
            raise ValueError(f"{instrument.id}: option value must be an int on item {q.number}")
        if len(set(values)) != len(values):
            raise ValueError(f"{instrument.id}: duplicate option value on item {q.number}")
        for opt in options:
            if not str(opt.label).strip():
                raise ValueError(f"{instrument.id}: empty option label on item {q.number}")
            if opt.score is not None and (
                isinstance(opt.score, bool) or not isinstance(opt.score, int)
            ):
                raise ValueError(f"{instrument.id}: option score must be an int on item {q.number}")
    if instrument.category not in CATEGORY_ORDER:
        raise ValueError(f"{instrument.id}: unknown category {instrument.category!r}")
    if instrument.brief_or_full not in ("Brief", "Full"):
        raise ValueError(f"{instrument.id}: brief_or_full must be Brief or Full")
    for item_number in instrument.crisis_items:
        if item_number not in numbers:
            raise ValueError(f"{instrument.id}: crisis item {item_number} not found")
    scoring = instrument.scoring
    if scoring.kind not in VALID_SCORING_KINDS:
        raise ValueError(f"{instrument.id}: unknown scoring kind {scoring.kind!r}")
    if scoring.threshold_direction not in ("above", "below"):
        raise ValueError(f"{instrument.id}: invalid threshold direction")
    for item_number in scoring.reverse_items:
        if item_number not in numbers:
            raise ValueError(f"{instrument.id}: reverse item {item_number} not found")
    if scoring.kind == "subscales" and not scoring.subscales:
        raise ValueError(f"{instrument.id}: subscales scoring requires subscales")
    if scoring.kind in ("domain_max", "domain_flags") and not scoring.domain_max_groups:
        raise ValueError(
            f"{instrument.id}: {scoring.kind} scoring requires domain groups"
        )
    if scoring.kind == "cutoff_count" and not scoring.item_cutoffs:
        raise ValueError(f"{instrument.id}: cutoff_count scoring requires item cutoffs")
    if scoring.kind == "mean_percentage" and not scoring.reverse_items and not numbers:
        raise ValueError(f"{instrument.id}: mean_percentage requires items")
    _validate_bands(instrument.id, "main", scoring.bands, instrument.max_score)
    domain_ids = {group_id for group_id, _items in scoring.domain_max_groups} | {
        sub.id for sub in scoring.subscales
    }
    if len(domain_ids) != len(scoring.domain_max_groups) + len(scoring.subscales):
        raise ValueError(f"{instrument.id}: duplicate subscale or domain id")
    for link in instrument.escalations:
        if not link.target_id or not link.label.strip():
            raise ValueError(f"{instrument.id}: escalation needs target and label")
        if link.domain and link.domain not in domain_ids:
            raise ValueError(f"{instrument.id}: escalation domain {link.domain} not found")
        for source_item, target_item in link.prefill:
            if source_item not in numbers:
                raise ValueError(f"{instrument.id}: escalation prefill item {source_item} not found")
            if isinstance(target_item, bool) or not isinstance(target_item, int) or target_item < 1:
                raise ValueError(f"{instrument.id}: invalid escalation target item")
    for sub in scoring.subscales:
        if sub.multiplier <= 0:
            raise ValueError(f"{instrument.id}: subscale multiplier must be positive")
        for item_number in sub.item_numbers:
            if item_number not in numbers:
                raise ValueError(f"{instrument.id}: subscale item {item_number} not found")
        for item_number in sub.reverse_items:
            if item_number not in numbers:
                raise ValueError(f"{instrument.id}: subscale reverse item {item_number} not found")
        sub_max = sub.max_score
        if sub_max is None:
            sub_max = 0
            count = 0
            for item_number in sub.item_numbers:
                q = instrument.question_by_number(item_number)
                if q.scored:
                    opts = instrument.question_options(q)
                    sub_max += max(o.effective_score for o in opts)
                    count += 1
            if sub.mean_items:
                sub_max = sub_max / count if count else 0
            else:
                sub_max *= sub.multiplier
        _validate_bands(instrument.id, f"subscale {sub.id}", sub.bands, sub_max)
    for group_id, items in scoring.domain_max_groups:
        if not group_id or not items:
            raise ValueError(f"{instrument.id}: empty domain group")
        for item_number in items:
            if item_number not in numbers:
                raise ValueError(f"{instrument.id}: domain {group_id} item {item_number} not found")
    for group_id, _threshold in scoring.domain_thresholds:
        if group_id not in domain_ids:
            raise ValueError(f"{instrument.id}: threshold for unknown domain {group_id}")
    for item_number, _cutoff in scoring.item_cutoffs:
        if item_number not in numbers:
            raise ValueError(f"{instrument.id}: cutoff for unknown item {item_number}")
    branch = scoring.branch
    if branch is not None:
        if branch.gate_question is not None and branch.gate_question not in numbers:
            raise ValueError(f"{instrument.id}: branch gate question not found")
        for item_number in branch.gate_questions:
            if item_number not in numbers:
                raise ValueError(f"{instrument.id}: branch gate item {item_number} not found")
        for item_number in branch.downstream:
            if item_number not in numbers:
                raise ValueError(f"{instrument.id}: branch downstream item {item_number} not found")
        if set(branch.gate_questions) & set(branch.downstream):
            raise ValueError(f"{instrument.id}: branch gates and downstream overlap")
    compound = scoring.compound
    if compound is not None:
        referenced = list(compound.yes_count_items)
        referenced.extend(compound.require_all_positive)
        referenced.extend(compound.require_any_positive)
        for _label, items, minimum in compound.cluster_min_counts:
            if minimum <= 0 or minimum > len(items):
                raise ValueError(f"{instrument.id}: invalid compound cluster minimum")
            referenced.extend(items)
        for item_number in referenced:
            if item_number not in numbers:
                raise ValueError(f"{instrument.id}: compound item {item_number} not found")
        for item_number in (
            compound.cooccurrence_item,
            compound.impairment_item,
        ):
            if item_number is not None and item_number not in numbers:
                raise ValueError(f"{instrument.id}: compound item {item_number} not found")
    for cutoff in scoring.demographic_cutoffs:
        if not cutoff.group.strip() or not cutoff.label.strip():
            raise ValueError(f"{instrument.id}: demographic cutoff needs group and label")
        if not (instrument.min_score <= cutoff.threshold <= instrument.max_score):
            raise ValueError(f"{instrument.id}: demographic cutoff outside score range")
