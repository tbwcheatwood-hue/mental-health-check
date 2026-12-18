"""Rule-based criteria evaluator for the structured clinical reference.

The evaluator performs explicit threshold, duration, impairment and rule-out
logic on the original schema data. It returns status information only. It
does not issue a diagnosis.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from .codes import (
    CodeResolutionError,
    resolve_icd10,
    resolve_specifiers,
    resolve_subtype,
    submission_label,
)
from .schema import load_schema_bundle

UNCHECKED = "unchecked"
PARTIAL = "partial"
MET = "met"
NOT_MET = "not_met"
EXCLUDED = "excluded"


@dataclass(frozen=True)
class CriterionStatus:
    id: str
    label: str
    kind: str
    status: str
    detail: str
    met_count: int | None = None
    min_count: int | None = None
    checked_count: int | None = None
    total_count: int | None = None


@dataclass(frozen=True)
class EvaluationResult:
    disorder_id: str
    disorder_name: str
    criteria: tuple[CriterionStatus, ...]
    status: str
    provisional: bool
    excluded_by: tuple[str, ...]
    pending: tuple[str, ...]
    unmet: tuple[str, ...]
    icd10_code: str
    icd10_base_code: str
    icd10_notes: str
    modifier: str
    subtype_id: str | None
    specifiers: dict[str, tuple[str, ...]]
    reason: str | None
    label: str
    code_error: str | None = None

    def criterion(self, criterion_id: str) -> CriterionStatus:
        for item in self.criteria:
            if item.id == criterion_id:
                return item
        raise KeyError(criterion_id)

    @property
    def meets_threshold(self) -> bool:
        return self.status == "meets_threshold"

    def as_dict(self) -> dict[str, Any]:
        return {
            "disorder_id": self.disorder_id,
            "disorder_name": self.disorder_name,
            "status": self.status,
            "provisional": self.provisional,
            "excluded_by": list(self.excluded_by),
            "pending": list(self.pending),
            "unmet": list(self.unmet),
            "icd10_code": self.icd10_code,
            "icd10_base_code": self.icd10_base_code,
            "icd10_notes": self.icd10_notes,
            "modifier": self.modifier,
            "subtype_id": self.subtype_id,
            "specifiers": {key: list(value) for key, value in self.specifiers.items()},
            "reason": self.reason,
            "label": self.label,
            "criteria": [
                {
                    "id": item.id,
                    "label": item.label,
                    "kind": item.kind,
                    "status": item.status,
                    "detail": item.detail,
                    "met_count": item.met_count,
                    "min_count": item.min_count,
                    "checked_count": item.checked_count,
                    "total_count": item.total_count,
                }
                for item in self.criteria
            ],
        }


def _checked_items(answer: Any) -> set[str]:
    if answer is None:
        return set()
    if isinstance(answer, Mapping):
        return {str(key) for key, value in answer.items() if value}
    if isinstance(answer, (str, bytes)):
        return {str(answer)} if answer else set()
    if isinstance(answer, (list, tuple, set, frozenset)):
        return {str(item) for item in answer}
    return set()


def _as_bool(value: Any) -> bool | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        if value in (0, 1):
            return bool(value)
    if isinstance(value, str):
        if value.lower() in ("true", "yes", "met"):
            return True
        if value.lower() in ("false", "no", "not_met"):
            return False
    return None


def _evaluate_criterion(
    criterion: Mapping[str, Any], answers: Mapping[str, Any], age: int | None
) -> CriterionStatus:
    cid = str(criterion.get("id"))
    kind = str(criterion.get("kind", "required"))
    label = str(criterion.get("label") or cid)
    answer = answers.get(cid)

    if kind == "symptom_count":
        items = criterion.get("items", []) or []
        total = len(items)
        valid_ids = [str(item.get("id")) for item in items]
        checked = _checked_items(answer) & set(valid_ids)
        count = len(checked)
        min_count = int(criterion.get("min_count", 1))
        adult_age = criterion.get("adult_age")
        if (
            adult_age is not None
            and "min_count_adult" in criterion
            and age is not None
            and int(age) >= int(adult_age)
        ):
            min_count = int(criterion["min_count_adult"])
        required_any = [str(item) for item in criterion.get("required_any", [])]
        required_ok = not required_any or any(item in checked for item in required_any)
        if count == 0:
            return CriterionStatus(
                cid, label, kind, UNCHECKED,
                f"0/{total} checked; need {min_count}",
                met_count=count, min_count=min_count,
                checked_count=0, total_count=total,
            )
        if count >= min_count and required_ok:
            return CriterionStatus(
                cid, label, kind, MET,
                f"{count}/{min_count} needed; {count}/{total} checked",
                met_count=count, min_count=min_count,
                checked_count=count, total_count=total,
            )
        detail = f"{count}/{total} checked; need {min_count}"
        if required_any and not required_ok:
            detail += "; a required core item is not checked"
        return CriterionStatus(
            cid, label, kind, PARTIAL, detail,
            met_count=count, min_count=min_count,
            checked_count=count, total_count=total,
        )

    if kind == "duration":
        min_months = float(criterion.get("min_months", 0))
        if isinstance(answer, Mapping):
            answer = answer.get("months")
        if answer is None:
            return CriterionStatus(cid, label, kind, UNCHECKED, f"needs at least {min_months:g} months")
        if isinstance(answer, bool):
            if answer:
                return CriterionStatus(cid, label, kind, MET, f"at least {min_months:g} months")
            return CriterionStatus(cid, label, kind, PARTIAL, f"under {min_months:g} months")
        try:
            months = float(answer)
        except (TypeError, ValueError):
            return CriterionStatus(cid, label, kind, UNCHECKED, "enter a number of months")
        if months >= min_months:
            return CriterionStatus(cid, label, kind, MET, f"{months:g} of {min_months:g} months")
        if months <= 0:
            return CriterionStatus(cid, label, kind, NOT_MET, f"0 of {min_months:g} months")
        return CriterionStatus(cid, label, kind, PARTIAL, f"{months:g} of {min_months:g} months")

    if kind == "onset":
        max_age = int(criterion.get("max_age", 18))
        if answer is None and age is None:
            return CriterionStatus(cid, label, kind, UNCHECKED, f"needs onset by age {max_age}")
        try:
            onset_age = int(answer if answer is not None else age)
        except (TypeError, ValueError):
            return CriterionStatus(cid, label, kind, UNCHECKED, "enter an age")
        if onset_age <= max_age:
            return CriterionStatus(cid, label, kind, MET, f"onset at {onset_age} (by {max_age})")
        return CriterionStatus(cid, label, kind, NOT_MET, f"onset at {onset_age} (after {max_age})")

    if kind == "multi_setting":
        min_settings = int(criterion.get("min_settings", 2))
        if isinstance(answer, (list, tuple, set, frozenset)):
            count = len({str(item) for item in answer if str(item)})
        elif isinstance(answer, (int, float)) and not isinstance(answer, bool):
            count = int(answer)
        else:
            flag = _as_bool(answer)
            count = min_settings if flag else 0
        if answer is None:
            return CriterionStatus(cid, label, kind, UNCHECKED, f"needs {min_settings} settings")
        if count >= min_settings:
            return CriterionStatus(cid, label, kind, MET, f"{count} settings")
        if count <= 0:
            return CriterionStatus(cid, label, kind, NOT_MET, f"0 of {min_settings} settings")
        return CriterionStatus(cid, label, kind, PARTIAL, f"{count} of {min_settings} settings")

    if kind in ("impairment", "functional_impact"):
        flag = _as_bool(answer)
        if flag is None:
            return CriterionStatus(cid, label, kind, UNCHECKED, "clinical significance not yet checked")
        if flag:
            return CriterionStatus(cid, label, kind, MET, "distress or impairment confirmed")
        return CriterionStatus(cid, label, kind, NOT_MET, "no significant distress or impairment recorded")

    if kind == "exclusion":
        gates = [str(item) for item in criterion.get("gates", [])]
        if answer is None:
            return CriterionStatus(cid, label, kind, UNCHECKED, "rule-outs not yet reviewed")
        if not isinstance(answer, Mapping):
            flag = _as_bool(answer)
            if flag is None:
                return CriterionStatus(cid, label, kind, UNCHECKED, "rule-outs not yet reviewed")
            status = EXCLUDED if flag else MET
            detail = "rule-out applies" if flag else "no rule-out applies"
            return CriterionStatus(cid, label, kind, status, detail)
        present = [gate for gate in gates if gate in answer]
        if not present:
            return CriterionStatus(cid, label, kind, UNCHECKED, "rule-outs not yet reviewed")
        applied = [gate for gate in gates if _as_bool(answer.get(gate)) is True]
        pending = [gate for gate in gates if _as_bool(answer.get(gate)) is None]
        if applied:
            return CriterionStatus(
                cid, label, kind, EXCLUDED,
                "rule-out applies: " + ", ".join(gate.replace("_", " ") for gate in applied),
            )
        if pending:
            return CriterionStatus(
                cid, label, kind, PARTIAL,
                "pending rule-out review: " + ", ".join(gate.replace("_", " ") for gate in pending),
            )
        return CriterionStatus(cid, label, kind, MET, "no rule-out applies")

    if kind == "required":
        flag = _as_bool(answer)
        if flag is None:
            # Some required criteria are count-like (for example "three or more
            # outbursts a week"). Allow a numeric or truthy answer.
            if isinstance(answer, (int, float)) and not isinstance(answer, bool):
                minimum = int(criterion.get("min_count", 1))
                if answer >= minimum:
                    return CriterionStatus(cid, label, kind, MET, "criterion recorded as present")
                if answer > 0:
                    return CriterionStatus(cid, label, kind, PARTIAL, "below the required count")
                return CriterionStatus(cid, label, kind, NOT_MET, "criterion recorded as absent")
            return CriterionStatus(cid, label, kind, UNCHECKED, "criterion not yet checked")
        if flag:
            return CriterionStatus(cid, label, kind, MET, "criterion recorded as present")
        return CriterionStatus(cid, label, kind, NOT_MET, "criterion recorded as absent")

    # Unknown rule kind: stay honest and require explicit review.
    flag = _as_bool(answer)
    if flag is None:
        return CriterionStatus(cid, label, kind, UNCHECKED, "not yet checked")
    return CriterionStatus(
        cid, label, kind, MET if flag else NOT_MET,
        "recorded as present" if flag else "recorded as absent",
    )


def evaluate_disorder(
    disorder_or_id: Mapping[str, Any] | str,
    answers: Mapping[str, Any] | None = None,
    *,
    age: int | None = None,
    subtype_id: str | None = None,
    specifiers: Mapping[str, Sequence[str]] | Sequence[str] | None = None,
    modifier: str = "none",
    reason: str | None = None,
) -> EvaluationResult:
    """Evaluate one disorder entry against structured answers."""

    if isinstance(disorder_or_id, str):
        disorder = load_schema_bundle().disorder(disorder_or_id)
    else:
        disorder = disorder_or_id
    answers = answers or {}

    if age is not None:
        if isinstance(age, bool) or not isinstance(age, int) or age < 0:
            raise ValueError("Age must be a whole number of years.")
    criteria = tuple(
        _evaluate_criterion(criterion, answers, age)
        for criterion in disorder.get("criteria", []) or []
    )
    excluded_by = tuple(
        item.id for item in criteria if item.kind == "exclusion" and item.status == EXCLUDED
    )
    pending = tuple(
        item.id for item in criteria if item.status in (UNCHECKED, PARTIAL)
    )
    unmet = tuple(item.id for item in criteria if item.status == NOT_MET)

    if excluded_by:
        status = EXCLUDED
    elif not criteria or all(item.status == UNCHECKED for item in criteria):
        status = UNCHECKED
    elif all(item.status == MET for item in criteria):
        status = "meets_threshold"
    else:
        status = PARTIAL

    provisional = status in (UNCHECKED, PARTIAL) or modifier == "provisional"

    resolved_subtype: str | None
    clean_specifiers: dict[str, tuple[str, ...]]
    code_error: str | None = None
    try:
        resolved_subtype = resolve_subtype(disorder, subtype_id)
        clean_specifiers = resolve_specifiers(disorder, specifiers)
    except CodeResolutionError as exc:
        resolved_subtype = subtype_id if subtype_id else None
        clean_specifiers = {}
        code_error = str(exc)
    try:
        code = resolve_icd10(
            disorder,
            subtype_id=resolved_subtype,
            modifier=modifier,
            reason=reason,
        )
    except CodeResolutionError as exc:
        code = resolve_icd10(disorder, subtype_id=resolved_subtype, modifier="none")
        code_error = str(exc)

    return EvaluationResult(
        disorder_id=str(disorder.get("id")),
        disorder_name=str(disorder.get("name")),
        criteria=criteria,
        status=status,
        provisional=provisional,
        excluded_by=excluded_by,
        pending=pending,
        unmet=unmet,
        icd10_code=code["effective_code"],
        icd10_base_code=code["base_code"],
        icd10_notes=code["notes"],
        modifier=modifier,
        subtype_id=resolved_subtype,
        specifiers=clean_specifiers,
        reason=reason,
        label=submission_label(disorder, status, modifier),
        code_error=code_error,
    )


def screener_hints(
    disorder_or_id: Mapping[str, Any] | str,
    screener_id: str,
    answers: Sequence[int],
) -> dict[str, dict[str, Any]]:
    """Map elevated screener answers to checklist hints, never auto-filled."""

    disorder = (
        load_schema_bundle().disorder(disorder_or_id)
        if isinstance(disorder_or_id, str)
        else disorder_or_id
    )
    hints: dict[str, dict[str, Any]] = {}
    for criterion_id, spec in (disorder.get("screener_hints") or {}).items():
        if spec.get("screener") != screener_id:
            continue
        items: list[str] = []
        for item_id, rule in (spec.get("items") or {}).items():
            question_index = int(rule.get("question", 1)) - 1
            if 0 <= question_index < len(answers):
                value = answers[question_index]
                if isinstance(value, int) and value >= int(rule.get("min_value", 1)):
                    items.append(item_id)
        if items:
            hints[criterion_id] = {
                "screener": screener_id,
                "items": items,
                "note": "From screener — verify clinically.",
            }
    return hints
