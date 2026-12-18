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
    if not isinstance(subtype_id, str):
        raise CodeResolutionError(
            "Select only one subtype; subtypes are mutually exclusive."
        )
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
    if isinstance(selected, (str, bytes, bytearray)):
        raise CodeResolutionError(
            "Specifier selections must map group ids to option lists or be a list of option ids."
        )
    if isinstance(selected, Mapping):
        for group_id, values in selected.items():
            if not isinstance(group_id, str) or group_id not in groups:
                raise CodeResolutionError(
                    f"Unknown specifier group for {disorder.get('id')!r}: {group_id!r}"
                )
            group = groups[group_id]
            if values is None:
                continue
            if not isinstance(values, (list, tuple, set, frozenset)):
                raise CodeResolutionError(
                    f"Specifier group {group_id!r} expects a list of option ids."
                )
            raw_values = list(values)
            if any(not isinstance(value, str) for value in raw_values):
                raise CodeResolutionError(
                    f"Specifier group {group_id!r} option ids must be text."
                )
            chosen = tuple(dict.fromkeys(raw_values))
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

    if not isinstance(selected, (Sequence, set, frozenset)):
        raise CodeResolutionError(
            "Specifier selections must map group ids to option lists or be a list of option ids."
        )
    # Flat series of option ids: find the owning group for each option.
    for option_id in dict.fromkeys(selected):
        if not isinstance(option_id, str):
            raise CodeResolutionError(
                f"Unknown specifier for {disorder.get('id')!r}: {option_id!r}"
            )
        owners = [
            group
            for group in groups.values()
            if option_id in {opt["id"] for opt in group.get("options", [])}
        ]
        if not owners:
            raise CodeResolutionError(
                f"Unknown specifier for {disorder.get('id')!r}: {option_id!r}"
            )
        if len(owners) > 1:
            raise CodeResolutionError(
                f"Specifier option {option_id!r} is ambiguous; select it under its group id."
            )
        group = owners[0]
        existing = list(clean.get(group["id"], ()))
        if option_id not in existing:
            if not group.get("multiple", True) and existing:
                raise CodeResolutionError(
                    f"Specifier group {group['id']!r} accepts only one option."
                )
            existing.append(option_id)
        clean[group["id"]] = tuple(existing)
    return clean


def resolve_icd10(
    disorder: Mapping[str, Any],
    *,
    subtype_id: str | None = None,
    modifier: str = "none",
    reason: str | None = None,
    specifiers: Mapping[str, Sequence[str]] | Sequence[str] | None = None,
) -> dict[str, str]:
    """Return the base/effective ICD-10-CM code and recording notes."""

    if not isinstance(modifier, str) or modifier not in VALID_MODIFIERS:
        raise CodeResolutionError(f"Unknown diagnostic status modifier: {modifier!r}")
    if modifier == "other_specified" and (
        not isinstance(reason, str) or not reason.strip()
    ):
        raise CodeResolutionError(
            "Other specified status needs a short reason in the record."
        )
    subtype = resolve_subtype(disorder, subtype_id)
    clean_specifiers = resolve_specifiers(disorder, specifiers)
    base = str(disorder.get("icd10_code") or "").strip()
    effective = base
    note_parts: list[str] = []
    base_note = str(disorder.get("icd10_notes") or "").strip()
    if base_note:
        note_parts.append(base_note)
    if modifier == "other_specified":
        effective = str(
            disorder.get("icd10_other_specified")
            or disorder.get("icd10_unspecified")
            or base
        )
        reason_text = str(reason).strip()
        note_parts.append(
            "Other specified status is recorded with the stated reason: "
            f"{reason_text}."
        )
    elif modifier == "unspecified":
        effective = str(disorder.get("icd10_unspecified") or base)
        note_parts.append("Unspecified status is used when a more specific code is not recorded.")
    elif subtype:
        for item in disorder.get("subtypes", []) or []:
            if item.get("id") == subtype:
                effective = str(item.get("icd10_code") or base)
                detail = str(item.get("description") or item.get("name") or "").strip()
                if detail:
                    note_parts.insert(0, detail)
                break
    # A specifier option may carry its own recording code (for example,
    # performance-only social anxiety). Only apply option codes when no
    # higher-priority subtype or status override is active and when the
    # selected options do not point to conflicting codes.
    if subtype is None and modifier in ("none", "provisional") and clean_specifiers:
        option_codes: list[str] = []
        option_notes: list[str] = []
        for group in disorder.get("specifiers", []) or []:
            selected_options = set(clean_specifiers.get(str(group.get("id")), ()))
            for option in group.get("options", []) or []:
                if option.get("id") in selected_options and option.get("icd10_code"):
                    option_codes.append(str(option["icd10_code"]))
                    label = str(option.get("description") or option.get("name") or "").strip()
                    if label:
                        option_notes.append(label)
        unique_codes = list(dict.fromkeys(option_codes))
        if len(unique_codes) > 1:
            raise CodeResolutionError(
                "Selected specifiers resolve to conflicting ICD-10-CM codes."
            )
        if unique_codes:
            effective = unique_codes[0]
            note_parts.extend(option_notes)
    note = " ".join(part for part in dict.fromkeys(note_parts) if part).strip()
    return {
        "base_code": base,
        "effective_code": effective,
        "notes": note or "No ICD-10-CM code is assigned to this reference entry.",
        "modifier": modifier,
    }


def submission_label(
    disorder: Mapping[str, Any],
    status: str,
    modifier: str,
    *,
    reason: str | None = None,
) -> str:
    """Return a recording-format label without claiming a diagnosis."""

    name = str(disorder.get("name") or disorder.get("id") or "Entry")
    if status == "excluded":
        return f"{name} — excluded by rule-out"
    if modifier == "provisional":
        return f"{name} — provisional evaluation (insufficient history or pending criteria)"
    if modifier == "other_specified":
        clean_reason = str(reason or "").strip()
        suffix = f": {clean_reason}" if clean_reason else ""
        return f"{name} — other specified presentation{suffix}"
    if modifier == "unspecified":
        return f"{name} — unspecified presentation"
    if status == "meets_threshold":
        return f"{name} — criteria threshold met in this self-assessment prep"
    if status in ("partial", "unchecked"):
        return f"{name} — incomplete evaluation"
    return f"{name} — criteria threshold not met in this self-assessment prep"
