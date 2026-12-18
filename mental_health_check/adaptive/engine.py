"""Two-stage adaptive screening: cross-cutting check, routing, functioning and context."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


class AssessmentError(ValueError):
    """Base error for the adaptive assessment layer."""


class IncompleteAssessmentError(AssessmentError):
    """Raised when required assessment items are missing."""


class InvalidAssessmentAnswerError(AssessmentError):
    """Raised when an assessment answer is outside the allowed scale."""


@dataclass(frozen=True)
class DomainScore:
    id: str
    name: str
    score: int
    max_score: int
    elevated: bool
    risk: bool
    notice: str
    recommended_screeners: tuple[str, ...]
    answered: int
    total: int


@dataclass(frozen=True)
class CrossCuttingResult:
    domains: tuple[DomainScore, ...]
    answered: int
    total: int
    acute_risk: bool
    risk_domains: tuple[str, ...]
    elevated_domains: tuple[str, ...]
    recommended_screeners: tuple[str, ...]
    routing_notes: tuple[str, ...]

    @property
    def complete(self) -> bool:
        return self.answered == self.total

    def domain(self, domain_id: str) -> DomainScore:
        for item in self.domains:
            if item.id == domain_id:
                return item
        raise KeyError(domain_id)

    def as_dict(self) -> dict[str, Any]:
        return {
            "domains": [
                {
                    "id": item.id,
                    "name": item.name,
                    "score": item.score,
                    "max_score": item.max_score,
                    "elevated": item.elevated,
                    "risk": item.risk,
                    "notice": item.notice,
                    "recommended_screeners": list(item.recommended_screeners),
                    "answered": item.answered,
                    "total": item.total,
                }
                for item in self.domains
            ],
            "answered": self.answered,
            "total": self.total,
            "complete": self.complete,
            "acute_risk": self.acute_risk,
            "risk_domains": list(self.risk_domains),
            "elevated_domains": list(self.elevated_domains),
            "recommended_screeners": list(self.recommended_screeners),
            "routing_notes": list(self.routing_notes),
        }


@dataclass(frozen=True)
class WhodasResult:
    domain_scores: dict[str, int]
    score_100: int
    raw_score: int
    raw_max: int
    threshold: int
    impaired: bool
    answered: int
    total: int

    @property
    def complete(self) -> bool:
        return self.answered == self.total

    def as_dict(self) -> dict[str, Any]:
        return {
            "domain_scores": dict(self.domain_scores),
            "score_100": self.score_100,
            "raw_score": self.raw_score,
            "raw_max": self.raw_max,
            "threshold": self.threshold,
            "impaired": self.impaired,
            "answered": self.answered,
            "total": self.total,
            "complete": self.complete,
        }


_CACHE: dict[str, Any] | None = None


def load_assessment_data() -> dict[str, Any]:
    global _CACHE
    if _CACHE is None:
        target = DATA_DIR / "cross_cutting.json"
        _CACHE = json.loads(target.read_text(encoding="utf-8"))
    return _CACHE


def cross_cutting_domains() -> tuple[dict[str, Any], ...]:
    return tuple(load_assessment_data()["domains"])


def cross_cutting_items() -> tuple[tuple[str, str, str], ...]:
    """Return (domain_id, item_id, item_text) for every Stage 1 item."""

    rows: list[tuple[str, str, str]] = []
    for domain in cross_cutting_domains():
        for item in domain["items"]:
            rows.append((str(domain["id"]), str(item["id"]), str(item["text"])))
    return tuple(rows)


def cross_cutting_scale() -> tuple[str, ...]:
    return tuple(load_assessment_data()["meta"]["scale"])


def whodas_domains() -> tuple[dict[str, Any], ...]:
    return tuple(load_assessment_data()["whodas"]["domains"])


def whodas_items() -> tuple[tuple[str, str, str], ...]:
    rows: list[tuple[str, str, str]] = []
    for domain in whodas_domains():
        for item in domain["items"]:
            rows.append((str(domain["id"]), str(item["id"]), str(item["text"])))
    return tuple(rows)


def whodas_scale() -> tuple[str, ...]:
    return tuple(load_assessment_data()["whodas"]["scale"])


def stressor_tags() -> tuple[dict[str, str], ...]:
    return tuple(load_assessment_data()["stressors"])


def cultural_prompts() -> tuple[dict[str, str], ...]:
    return tuple(load_assessment_data()["cultural_prompts"])


def _validate_value(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidAssessmentAnswerError("Answer must be a whole number from 0 to 4.")
    if value < 0 or value > 4:
        raise InvalidAssessmentAnswerError("Answer must be a whole number from 0 to 4.")
    return value


def _normalize_answers(
    items: Sequence[tuple[str, str, str]],
    answers: Mapping[str, Any] | Sequence[Any],
) -> dict[str, Any]:
    if isinstance(answers, Mapping):
        return {str(key): value for key, value in answers.items()}
    if isinstance(answers, Sequence) and not isinstance(answers, (str, bytes, bytearray)):
        if len(answers) > len(items) or len(answers) < len(items):
            if len(answers) != len(items):
                raise IncompleteAssessmentError("Answer every item before viewing a result.")
        return {item_id: value for (_domain, item_id, _text), value in zip(items, answers)}
    raise InvalidAssessmentAnswerError("Answers must be a mapping or a sequence.")


def score_cross_cutting(answers: Mapping[str, Any] | Sequence[Any]) -> CrossCuttingResult:
    """Score the 13-domain Stage 1 check. Every item is required."""

    data = load_assessment_data()
    items = cross_cutting_items()
    normalized = _normalize_answers(items, answers)
    missing = [item_id for (_domain, item_id, _text) in items if normalized.get(item_id) is None]
    if missing:
        raise IncompleteAssessmentError(
            "Answer every item before viewing a result. A skipped item is not counted as zero."
        )
    values: dict[str, int] = {}
    for (_domain, item_id, _text) in items:
        values[item_id] = _validate_value(normalized[item_id])

    default_threshold = int(data["meta"].get("elevated_item_threshold", 2))
    domains: list[DomainScore] = []
    elevated: list[str] = []
    risk_domains: list[str] = []
    screeners: list[str] = []
    notes: list[str] = []
    for domain in data["domains"]:
        domain_id = str(domain["id"])
        threshold = int(domain.get("threshold", default_threshold))
        risk = bool(domain.get("risk", False))
        item_values = [values[str(item["id"])] for item in domain["items"]]
        score = sum(item_values)
        max_score = 4 * len(item_values)
        if risk:
            is_elevated = any(value > 0 for value in item_values)
        else:
            is_elevated = any(value >= threshold for value in item_values)
        recommended = tuple(str(item) for item in domain.get("recommended_screeners", []) or [])
        domains.append(
            DomainScore(
                id=domain_id,
                name=str(domain["name"]),
                score=score,
                max_score=max_score,
                elevated=is_elevated,
                risk=risk,
                notice=str(domain.get("notice") or ""),
                recommended_screeners=recommended,
                answered=sum(1 for item in domain["items"] if str(item["id"]) in values),
                total=len(domain["items"]),
            )
        )
        if is_elevated:
            elevated.append(domain_id)
            if risk:
                risk_domains.append(domain_id)
            for screener in recommended:
                if screener not in screeners:
                    screeners.append(screener)
            if not recommended:
                notes.append(str(domain.get("notice") or ""))
    return CrossCuttingResult(
        domains=tuple(domains),
        answered=len(values),
        total=len(items),
        acute_risk=bool(risk_domains),
        risk_domains=tuple(risk_domains),
        elevated_domains=tuple(elevated),
        recommended_screeners=tuple(screeners),
        routing_notes=tuple(note for note in notes if note),
    )


def recommend_screeners(result: CrossCuttingResult) -> tuple[str, ...]:
    """Return validated screener ids recommended by elevated Stage 1 domains."""

    return tuple(result.recommended_screeners)


def score_whodas(answers: Mapping[str, Any] | Sequence[Any]) -> WhodasResult:
    """Score the 12-item screening-style daily functioning check."""

    data = load_assessment_data()["whodas"]
    items = whodas_items()
    normalized = _normalize_answers(items, answers)
    missing = [item_id for (_domain, item_id, _text) in items if normalized.get(item_id) is None]
    if missing:
        raise IncompleteAssessmentError(
            "Answer every functioning item before viewing a result."
        )
    values = {
        item_id: _validate_value(normalized[item_id])
        for (_domain, item_id, _text) in items
    }
    domain_scores: dict[str, int] = {}
    for domain in data["domains"]:
        item_values = [values[str(item["id"])] for item in domain["items"]]
        domain_scores[str(domain["id"])] = int(round(sum(item_values) * 100 / (4 * len(item_values))))
    raw_score = sum(values.values())
    raw_max = 4 * len(items)
    score_100 = int(round(raw_score * 100 / raw_max))
    threshold = int(data.get("impairment_threshold", 25))
    return WhodasResult(
        domain_scores=domain_scores,
        score_100=score_100,
        raw_score=raw_score,
        raw_max=raw_max,
        threshold=threshold,
        impaired=score_100 >= threshold,
        answered=len(values),
        total=len(items),
    )


def validate_stressors(tags: Sequence[str]) -> tuple[str, ...]:
    allowed = {str(item["id"]) for item in stressor_tags()}
    clean: list[str] = []
    for tag in tags:
        if tag not in allowed:
            raise AssessmentError(f"Unknown stressor tag: {tag!r}")
        if tag not in clean:
            clean.append(tag)
    return tuple(clean)


def stressor_details(tags: Sequence[str]) -> tuple[dict[str, str], ...]:
    clean = validate_stressors(tags)
    by_id = {str(item["id"]): item for item in stressor_tags()}
    return tuple(by_id[tag] for tag in clean)


def validate_cultural_context(responses: Mapping[str, str]) -> dict[str, str]:
    allowed = {str(item["id"]) for item in cultural_prompts()}
    clean: dict[str, str] = {}
    for key, value in responses.items():
        if key not in allowed:
            raise AssessmentError(f"Unknown cultural prompt: {key!r}")
        text = str(value or "").strip()
        if text:
            clean[str(key)] = text
    return clean


def acute_risk_signal(
    *,
    cross_cutting: CrossCuttingResult | None = None,
    explicit_flags: Sequence[str] = (),
    dsm_risk_ids: Sequence[str] = (),
) -> tuple[bool, tuple[str, ...]]:
    """Collect plain-language reasons that the crisis banner must be shown."""

    reasons: list[str] = []
    if cross_cutting is not None and cross_cutting.acute_risk:
        reasons.append("Suicidal ideation or acute safety items were endorsed.")
    for flag in explicit_flags:
        if str(flag).strip():
            reasons.append(str(flag).strip())
    for label in dsm_risk_ids:
        if str(label).strip():
            reasons.append(str(label).strip())
    deduped = tuple(dict.fromkeys(reasons))
    return (bool(deduped), deduped)
