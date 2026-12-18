"""Rule-based criteria evaluator for the structured clinical reference.

The evaluator performs explicit threshold, duration, impairment and rule-out
logic on the original schema data. It returns status information only. It
does not issue a diagnosis.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from .codes import (
    VALID_MODIFIERS,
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
            "code_error": self.code_error,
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
        return {
            str(key)
            for key, value in answer.items()
            if isinstance(key, str) and key and _as_bool(value) is True
        }
    if isinstance(answer, (str, bytes, bytearray)):
        if isinstance(answer, (bytes, bytearray)):
            try:
                text = answer.decode("utf-8").strip()
            except UnicodeDecodeError:
                return set()
        else:
            text = answer.strip()
        return {text} if text else set()
    if isinstance(answer, (list, tuple, set, frozenset)):
        return {
            item.strip()
            for item in answer
            if isinstance(item, str) and item.strip()
        }
    return set()


def _answer_present(answer: Any) -> bool:
    """True when an answer container was explicitly supplied by the caller."""

    if answer is None:
        return False
    if isinstance(answer, (Mapping, list, tuple, set, frozenset)):
        return True
    if isinstance(answer, (str, bytes, bytearray)):
        return bool(_checked_items(answer))
    return False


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


def _settings_count(answer: Any, min_settings: int) -> tuple[bool, int]:
    """Return (was_answered, settings_count) for a cross-setting check."""

    if answer is None:
        return False, 0
    if isinstance(answer, bool):
        return True, min_settings if answer else 0
    if isinstance(answer, Mapping):
        return True, sum(1 for value in answer.values() if _as_bool(value) is True)
    if isinstance(answer, (list, tuple, set, frozenset)):
        return True, len({str(item).strip() for item in answer if str(item).strip()})
    if isinstance(answer, str):
        pieces = [
            piece.strip()
            for chunk in answer.replace(";", ",").split(",")
            for piece in [chunk]
            if piece.strip()
        ]
        return True, len(set(pieces))
    if isinstance(answer, (int, float)):
        if not math.isfinite(float(answer)) or answer < 0:
            return False, 0
        count = int(answer)
        if count != answer:
            return False, 0
        return True, count
    return False, 0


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
        has_adult_threshold = (
            adult_age is not None and "min_count_adult" in criterion
        )
        is_adult = (
            has_adult_threshold
            and age is not None
            and int(age) >= int(adult_age)
        )
        if is_adult:
            min_count = int(criterion["min_count_adult"])
        elif has_adult_threshold and age is None:
            # Without an age, use the stricter threshold so unknown age can
            # never satisfy a lower child threshold by default.
            min_count = max(min_count, int(criterion["min_count_adult"]))
        required_any = [str(item) for item in criterion.get("required_any", [])]
        required_ok = not required_any or any(item in checked for item in required_any)
        groups = criterion.get("groups") or []
        if groups:
            group_results: list[tuple[dict[str, Any], int, int]] = []
            for group in groups:
                if not isinstance(group, Mapping):
                    continue
                group_items = [str(item) for item in group.get("item_ids", []) or []]
                group_checked = sum(1 for item in group_items if item in checked)
                group_min = int(group.get("min_count", min_count))
                if is_adult and "min_count_adult" in group:
                    group_min = int(group["min_count_adult"])
                elif (
                    adult_age is not None
                    and "min_count_adult" in group
                    and age is None
                ):
                    group_min = max(group_min, int(group["min_count_adult"]))
                group_results.append((dict(group), group_checked, group_min))
            if group_results:
                if count == 0:
                    first_min = min(item[2] for item in group_results)
                    detail = f"0/{total} checked; need {first_min} from one symptom group"
                    if required_any:
                        detail += "; a required core item is not checked"
                    return CriterionStatus(
                        cid, label, kind, NOT_MET if _answer_present(answer) else UNCHECKED,
                        detail,
                        met_count=0, min_count=first_min,
                        checked_count=0, total_count=total,
                    )
                met_groups = [item for item in group_results if item[1] >= item[2]]
                if met_groups and required_ok:
                    group, group_checked, group_min = max(
                        met_groups, key=lambda item: (item[1], -item[2])
                    )
                    group_label = str(group.get("label") or group.get("id") or "symptom group")
                    return CriterionStatus(
                        cid, label, kind, MET,
                        f"{group_checked}/{group_min} needed in {group_label}; {count}/{total} checked overall",
                        met_count=group_checked, min_count=group_min,
                        checked_count=count, total_count=total,
                    )
                group, group_checked, group_min = max(
                    group_results, key=lambda item: (item[1], -item[2])
                )
                group_label = str(group.get("label") or group.get("id") or "symptom group")
                detail = (
                    f"{count}/{total} checked; need {group_min} in one symptom group "
                    f"(best: {group_checked} in {group_label})"
                )
                if required_any and not required_ok:
                    detail += "; a required core item is not checked"
                return CriterionStatus(
                    cid, label, kind, PARTIAL, detail,
                    met_count=group_checked, min_count=group_min,
                    checked_count=count, total_count=total,
                )
        if count == 0:
            detail = f"0/{total} checked; need {min_count}"
            if required_any:
                detail += "; a required core item is not checked"
            return CriterionStatus(
                cid, label, kind, NOT_MET if _answer_present(answer) else UNCHECKED,
                detail,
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
        min_exclusive = bool(criterion.get("min_exclusive", False))
        adult_age = criterion.get("adult_age")
        has_adult_duration = (
            adult_age is not None and "min_months_adult" in criterion
        )
        if (
            has_adult_duration
            and age is not None
            and int(age) >= int(adult_age)
        ):
            min_months = float(criterion["min_months_adult"])
        elif has_adult_duration and age is None:
            # Without an age, apply the longer duration here.
            min_months = max(min_months, float(criterion["min_months_adult"]))
        max_months = (
            float(criterion["max_months"]) if "max_months" in criterion else None
        )
        max_inclusive = bool(criterion.get("max_inclusive", True))
        if isinstance(answer, Mapping):
            answer = answer.get("months")
        bound_text = f"{min_months:g}"
        if max_months is not None:
            bound_text = f"{min_months:g} to {max_months:g}"
        if answer is None:
            return CriterionStatus(
                cid, label, kind, UNCHECKED, f"needs {bound_text} months"
            )
        if isinstance(answer, bool):
            if answer:
                return CriterionStatus(cid, label, kind, MET, f"{bound_text} months")
            return CriterionStatus(cid, label, kind, NOT_MET, f"under {min_months:g} months")
        try:
            months = float(answer)
        except (TypeError, ValueError):
            return CriterionStatus(cid, label, kind, UNCHECKED, "enter a number of months")
        if not math.isfinite(months) or months < 0:
            return CriterionStatus(
                cid, label, kind, UNCHECKED, "enter a non-negative number of months"
            )
        if max_months is not None:
            above_max = months > max_months or (
                not max_inclusive and months >= max_months
            )
            if above_max:
                limit = f"{max_months:g} months"
                return CriterionStatus(
                    cid, label, kind, NOT_MET,
                    f"{months:g} months exceeds the {limit} upper limit",
                )
        meets_minimum = months > min_months if min_exclusive else months >= min_months
        if meets_minimum:
            if max_months is not None:
                detail = f"{months:g} months (within {bound_text} months)"
            else:
                detail = f"{months:g} of {min_months:g} months"
            return CriterionStatus(cid, label, kind, MET, detail)
        if months <= 0:
            return CriterionStatus(cid, label, kind, NOT_MET, f"0 of {min_months:g} months")
        if min_exclusive and months == min_months:
            return CriterionStatus(
                cid, label, kind, PARTIAL,
                f"{months:g} months; must be more than {min_months:g}",
            )
        return CriterionStatus(cid, label, kind, PARTIAL, f"{months:g} of {min_months:g} months")

    if kind == "onset":
        max_age = int(criterion.get("max_age", 18))
        if answer is None:
            return CriterionStatus(
                cid, label, kind, UNCHECKED, f"needs onset age by {max_age}"
            )
        raw_onset = answer
        if isinstance(raw_onset, bool):
            return CriterionStatus(cid, label, kind, UNCHECKED, "enter an age")
        try:
            numeric_onset = float(raw_onset)
        except (TypeError, ValueError):
            return CriterionStatus(cid, label, kind, UNCHECKED, "enter an age")
        if not math.isfinite(numeric_onset) or numeric_onset < 0:
            return CriterionStatus(cid, label, kind, UNCHECKED, "enter a non-negative age")
        onset_age = int(numeric_onset)
        if numeric_onset != onset_age:
            return CriterionStatus(cid, label, kind, UNCHECKED, "enter a whole-number age")
        if onset_age <= max_age:
            return CriterionStatus(cid, label, kind, MET, f"onset at {onset_age} (by {max_age})")
        return CriterionStatus(cid, label, kind, NOT_MET, f"onset at {onset_age} (after {max_age})")

    if kind == "multi_setting":
        min_settings = int(criterion.get("min_settings", 2))
        provided, count = _settings_count(answer, min_settings)
        if not provided:
            return CriterionStatus(cid, label, kind, UNCHECKED, f"needs {min_settings} settings")
        if count >= min_settings:
            return CriterionStatus(cid, label, kind, MET, f"{count} settings")
        if count <= 0:
            return CriterionStatus(cid, label, kind, NOT_MET, f"0 of {min_settings} settings")
        return CriterionStatus(cid, label, kind, PARTIAL, f"{count} of {min_settings} settings")

    if kind in ("impairment", "functional_impact"):
        if "min_settings" in criterion:
            min_settings = int(criterion.get("min_settings", 2))
            provided, count = _settings_count(answer, min_settings)
            if not provided:
                return CriterionStatus(cid, label, kind, UNCHECKED, "clinical significance not yet checked")
            if count >= min_settings:
                return CriterionStatus(cid, label, kind, MET, f"{count} of {min_settings} settings confirmed")
            if count <= 0:
                return CriterionStatus(cid, label, kind, NOT_MET, f"0 of {min_settings} settings confirmed")
            return CriterionStatus(cid, label, kind, PARTIAL, f"{count} of {min_settings} settings confirmed")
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
        min_age = criterion.get("min_age")
        if min_age is not None and age is not None and age < int(min_age):
            return CriterionStatus(
                cid, label, kind, NOT_MET,
                f"age {age} is below the required minimum age {int(min_age)}",
            )
        if (
            isinstance(answer, (int, float))
            and not isinstance(answer, bool)
            and "min_count" in criterion
        ):
            try:
                numeric_answer = float(answer)
            except (TypeError, ValueError, OverflowError):
                return CriterionStatus(cid, label, kind, UNCHECKED, "enter a whole-number count")
            if not math.isfinite(numeric_answer) or numeric_answer < 0:
                return CriterionStatus(cid, label, kind, UNCHECKED, "enter a non-negative count")
            if not numeric_answer.is_integer():
                return CriterionStatus(cid, label, kind, UNCHECKED, "enter a whole-number count")
            if min_age is not None and age is None:
                return CriterionStatus(
                    cid, label, kind, UNCHECKED,
                    f"age needed to verify the minimum age {int(min_age)}",
                )
            minimum = int(criterion.get("min_count", 1))
            count_value = int(numeric_answer)
            if count_value >= minimum:
                return CriterionStatus(cid, label, kind, MET, f"{count_value}/{minimum} recorded")
            if count_value > 0:
                return CriterionStatus(
                    cid, label, kind, PARTIAL,
                    f"{count_value}/{minimum} needed; below the required count",
                )
            return CriterionStatus(cid, label, kind, NOT_MET, "criterion recorded as absent")
        flag = _as_bool(answer)
        if flag is None:
            return CriterionStatus(cid, label, kind, UNCHECKED, "criterion not yet checked")
        if flag and min_age is not None and age is None:
            return CriterionStatus(
                cid, label, kind, UNCHECKED,
                f"age needed to verify the minimum age {int(min_age)}",
            )
        if flag and "min_count" in criterion and int(criterion["min_count"]) > 1:
            return CriterionStatus(
                cid, label, kind, PARTIAL,
                f"presence recorded; enter a count of at least {int(criterion['min_count'])}",
            )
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
    elif isinstance(disorder_or_id, Mapping):
        disorder = disorder_or_id
    else:
        raise ValueError("Disorder must be a mapping or a disorder id.")
    if answers is None:
        answers = {}
    if not isinstance(answers, Mapping):
        raise ValueError("Answers must be a mapping of criterion ids to values.")

    if age is not None:
        if isinstance(age, bool) or not isinstance(age, int) or age < 0:
            raise ValueError("Age must be a whole number of years.")
    raw_criteria = disorder.get("criteria", []) or []
    if not isinstance(raw_criteria, Sequence) or isinstance(
        raw_criteria, (str, bytes, bytearray)
    ):
        raise ValueError("Disorder criteria must be a list of criterion objects.")
    if any(not isinstance(criterion, Mapping) for criterion in raw_criteria):
        raise ValueError("Each disorder criterion must be an object.")
    criteria = tuple(
        _evaluate_criterion(criterion, answers, age)
        for criterion in raw_criteria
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
    elif pending:
        status = PARTIAL
    else:
        status = NOT_MET

    clean_reason = reason.strip() if isinstance(reason, str) else None
    provisional = status != EXCLUDED and (
        status == UNCHECKED
        or bool(pending)
        or modifier == "provisional"
    )

    resolved_subtype: str | None = None
    clean_specifiers: dict[str, tuple[str, ...]] = {}
    code_errors: list[str] = []
    try:
        resolved_subtype = resolve_subtype(disorder, subtype_id)
    except CodeResolutionError as exc:
        code_errors.append(str(exc))
    try:
        clean_specifiers = resolve_specifiers(disorder, specifiers)
    except CodeResolutionError as exc:
        code_errors.append(str(exc))
    try:
        code = resolve_icd10(
            disorder,
            subtype_id=resolved_subtype,
            modifier=modifier,
            reason=clean_reason,
            specifiers=clean_specifiers,
        )
    except CodeResolutionError as exc:
        code_errors.append(str(exc))
        try:
            code = resolve_icd10(
                disorder,
                subtype_id=None,
                modifier="none",
                specifiers=clean_specifiers,
            )
        except CodeResolutionError:
            base = str(disorder.get("icd10_code") or "")
            code = {
                "base_code": base,
                "effective_code": base,
                "notes": str(disorder.get("icd10_notes") or "") or (
                    "No ICD-10-CM code is assigned to this reference entry."
                ),
                "modifier": "none",
            }
    code_error = "; ".join(dict.fromkeys(code_errors)) or None
    safe_modifier = modifier if modifier in VALID_MODIFIERS else "none"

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
        modifier=safe_modifier,
        subtype_id=resolved_subtype,
        specifiers=clean_specifiers,
        reason=clean_reason,
        label=submission_label(
            disorder, status, safe_modifier, reason=clean_reason
        ),
        code_error=code_error,
    )


def screener_hints(
    disorder_or_id: Mapping[str, Any] | str,
    screener_id: str,
    answers: Sequence[int | None],
) -> dict[str, dict[str, Any]]:
    """Map elevated screener answers to unverified checklist hints.

    Hints are never auto-filled. Malformed answers are rejected instead of
    being counted as endorsed.
    """

    if isinstance(answers, (str, bytes, bytearray)) or not isinstance(
        answers, Sequence
    ):
        raise ValueError("Screener answers must be a sequence of whole numbers.")
    for value in answers:
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(
                "Screener answers must be non-negative whole numbers or None."
            )
    if isinstance(disorder_or_id, str):
        disorder = load_schema_bundle().disorder(disorder_or_id)
    elif isinstance(disorder_or_id, Mapping):
        disorder = disorder_or_id
    else:
        raise ValueError("Disorder must be a mapping or a disorder id.")
    hints: dict[str, dict[str, Any]] = {}
    hint_map = disorder.get("screener_hints")
    if not isinstance(hint_map, Mapping):
        return hints
    for criterion_id, spec in hint_map.items():
        if not isinstance(spec, Mapping) or spec.get("screener") != screener_id:
            continue
        spec_items = spec.get("items")
        if not isinstance(spec_items, Mapping):
            continue
        items: list[str] = []
        for item_id, rule in spec_items.items():
            if not isinstance(rule, Mapping):
                continue
            try:
                question_index = int(rule.get("question", 1)) - 1
                min_value = int(rule.get("min_value", 1))
            except (TypeError, ValueError):
                continue
            if min_value < 0:
                continue
            if 0 <= question_index < len(answers):
                value = answers[question_index]
                if value is None or value < min_value:
                    continue
                max_rule = rule.get("max_value")
                if max_rule is not None:
                    try:
                        if value > int(max_rule):
                            continue
                    except (TypeError, ValueError):
                        continue
                items.append(str(item_id))
        if items:
            hints[criterion_id] = {
                "screener": screener_id,
                "items": items,
                "unverified": True,
                "source": "screener_carry_over",
                "note": (
                    "Unverified screener carry-over — verify clinically before "
                    "using this hint."
                ),
            }
    return hints
