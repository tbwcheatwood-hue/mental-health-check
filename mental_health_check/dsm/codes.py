"""ICD-10-CM code resolution for the structured clinical reference."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

VALID_MODIFIERS = ("none", "provisional", "other_specified", "unspecified")


class CodeResolutionError(ValueError):
    """Raised for unknown modifier, subtype or specifier values."""


def resolve_subtype(disorder: Mapping[str, Any], subtype_id: str | None) -> str | None:
    """Validate one subtype (mutually exclusive) and return its id."""

    if subtype_id in (None, ""):
        return None
    for subtype in disorder.get("subtypes", []) or []:
        if subtype.get("id") == subtype_id:
            return subtype_id
    raise CodeResolutionError(f"Unknown subtype for {disorder.get('id')!r}: {subtype_id!r}")


def resolve_specifiers(
    disorder: Mapping[str, Any], selected: Mapping[str, Sequence[str]] | Sequence[str] | None
) -> dict[str, tuple[str, ...]]:
    """Validate specifier selections and return a clean mapping.

    ``selected`` may be a mapping of specifier-group id to option ids, or a
    flat sequence of option ids. Groups marked ``multiple: false`` accept at
    most one option. Subtypes are not accepted here.
    """

    groups = {group["id"]: group for group in disorder.get("specifiers", []) or []}
    clean: dict[str, tuple[str, ...]] = {}
    if selected is None:
        return clean
    if isinstance(selected, Mapping):
        for group_id, values in selected.items():
            if group_id not in groups:
                raise CodeResolutionError(
                    f"Unknown specifier group for {disorder.get('id')!r}: {group_id!r}"
                )
            chosen = tuple(dict.fromkeys(str(value) for value in values))
            group = groups[group_id]
            valid_ids = {opt["id"] for opt in group.get("options", [])}
            for option_id in chosen:
                if option_id not in valid_ids:
                    raise CodeResolutionError(
                        f"Unknown specifier option in {group_id!r}: {option_id!r}"
                    )
            if not group.get("multiple", True) and len(chosen) > 1:
                raise CodeResolutionError(
                    f"Specifier group {group_id!r} accepts only one option."
                )
            if chosen:
                clean[group_id] = chosen
        return clean

    # Flat sequence of option ids: find the owning group for each option.
    for option_id in dict.fromkeys(str(value) for value in selected):
        found = False
        for group in groups.values():
            if option_id in {opt["id"] for opt in group.get("options", [])}:
                found = True
                existing = list(clean.get(group["id"], ()))
                if option_id not in existing:
                    if not group.get("multiple", True) and existing:
                        raise CodeResolutionError(
                            f"Specifier group {group['id']!r} accepts only one option."
                        )
                    existing.append(option_id)
                clean[group["id"]] = tuple(existing)
                break
        if not found:
            raise CodeResolutionError(
                f"Unknown specifier for {disorder.get('id')!r}: {option_id!r}"
            )
    return clean


def resolve_icd10(
    disorder: Mapping[str, Any],
    *,
    subtype_id: str | None = None,
    modifier: str = "none",
    reason: str | None = None,
) -> dict[str, str]:
    """Return the base/effective ICD-10-CM code and recording notes."""

    if modifier not in VALID_MODIFIERS:
        raise CodeResolutionError(f"Unknown diagnostic status modifier: {modifier!r}")
    if modifier == "other_specified" and not (reason and reason.strip()):
        raise CodeResolutionError(
            "Other specified status needs a short reason in the record."
        )
    subtype = resolve_subtype(disorder, subtype_id)
    base = str(disorder.get("icd10_code") or "")
    effective = base
    note = str(disorder.get("icd10_notes") or "")
    if modifier == "other_specified":
        effective = str(
            disorder.get("icd10_other_specified")
            or disorder.get("icd10_unspecified")
            or base
        )
    elif modifier == "unspecified":
        effective = str(disorder.get("icd10_unspecified") or base)
    elif subtype:
        for item in disorder.get("subtypes", []) or []:
            if item.get("id") == subtype:
                effective = str(item.get("icd10_code") or base)
                if item.get("description"):
                    note = f"{item['description']} {note}".strip()
                break
    return {
        "base_code": base,
        "effective_code": effective,
        "notes": note or "No ICD-10-CM code is assigned to this reference entry.",
        "modifier": modifier,
    }


def submission_label(disorder: Mapping[str, Any], status: str, modifier: str) -> str:
    """Return a recording-format label without claiming a diagnosis."""

    name = str(disorder.get("name") or disorder.get("id") or "Entry")
    if status == "excluded":
        return f"{name} — excluded by rule-out"
    if modifier == "provisional":
        return f"{name} — provisional evaluation (insufficient history or pending criteria)"
    if modifier == "other_specified":
        return f"{name} — other specified presentation"
    if modifier == "unspecified":
        return f"{name} — unspecified presentation"
    if status == "meets_threshold":
        return f"{name} — criteria threshold met in this self-assessment prep"
    if status in ("partial", "unchecked"):
        return f"{name} — incomplete evaluation"
    return f"{name} — criteria threshold not met in this self-assessment prep"
