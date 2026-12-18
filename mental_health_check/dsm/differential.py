"""Differential, comorbidity and search helpers for the clinical schemas."""

from __future__ import annotations

import re
from typing import Any, Iterable, Mapping, Sequence

from .schema import load_schema_bundle

ICD10_PATTERN = re.compile(r"^[A-Z][0-9]{2}(?:\.[0-9A-Z]{1,4})?$")
SUPPORTED_SCREENERS = {
    "aq10", "asrm", "asrs_a", "asq", "audit", "audit_c", "bbgs",
    "cage", "cage_aid", "cesd", "cssrs", "cudit_r", "dass21", "dast10",
    "des2", "dsm_level1", "eat26", "epds", "ftnd", "gad2", "gad7",
    "gds15", "iesr", "k10", "k6", "mdq", "mini_spin", "msi_bpd",
    "oci_r", "pcl5", "pc_ptsd5", "phq15", "phq2", "phq4", "phq8",
    "phq9", "phq_pd", "pq_b", "pss10", "qids_sr16", "scoff", "sss8",
    "taps1", "whodas12", "who5",
}

AGE_GROUPS = (
    "lifespan",
    "child_adolescent",
    "adolescent_adult",
    "adult",
    "older_adult",
)


def search_disorders(
    query: str = "",
    *,
    chapter_id: str | None = None,
    age_group: str | None = None,
    flag_filter: str | None = None,
    screener_match: bool | None = None,
    section_iii: bool | None = None,
    z_code: bool | None = None,
) -> tuple[dict[str, Any], ...]:
    """Filter disorders by free text, chapter, age group and chips."""

    bundle = load_schema_bundle()
    needle = str(query or "").strip().lower()
    terms = [term for term in needle.split() if term]
    results: list[dict[str, Any]] = []
    for disorder in bundle.disorders:
        if chapter_id and disorder.get("chapter") != chapter_id:
            continue
        if age_group and disorder.get("age_group") != age_group:
            continue
        if flag_filter == "flagged" and not disorder.get("flag"):
            continue
        if flag_filter == "z_codes" and not disorder.get("z_code"):
            continue
        if flag_filter == "section_iii" and not disorder.get("section_iii"):
            continue
        if screener_match is True and not disorder.get("screener_matches"):
            continue
        if screener_match is False and disorder.get("screener_matches"):
            continue
        if section_iii is not None and bool(disorder.get("section_iii")) != section_iii:
            continue
        if z_code is not None and bool(disorder.get("z_code")) != z_code:
            continue
        if terms:
            haystack = _search_haystack(disorder)
            if not all(term in haystack for term in terms):
                continue
        results.append(disorder)
    return tuple(results)


COMMON_ABBREVIATIONS = {
    "adhd": "ADHD",
    "asd": "ASD autism",
    "gad": "GAD",
    "mdd": "MDD",
    "ocd": "OCD",
    "ptsd": "PTSD",
    "odd": "ODD",
    "sud": "SUD addiction",
    "bipolar_i": "BD-I",
    "bipolar_ii": "BD-II",
    "social_anxiety": "SAD",
    "panic": "panic disorder PD",
    "anorexia": "AN",
    "bulimia": "BN",
}


def _search_haystack(disorder: Mapping[str, Any]) -> str:
    parts = [
        COMMON_ABBREVIATIONS.get(str(disorder.get("id", "")), ""),
        str(disorder.get("name", "")),
        str(disorder.get("id", "")),
        str(disorder.get("icd10_code", "")),
        str(disorder.get("summary", "")),
        str(disorder.get("chapter", "")),
        str(disorder.get("age_group", "")),
        str(disorder.get("onset", "")),
    ]
    for criterion in disorder.get("criteria", []) or []:
        parts.append(str(criterion.get("label", "")))
        parts.append(str(criterion.get("text", "")))
        for item in criterion.get("items", []) or []:
            parts.append(str(item.get("text", "")))
    for subtype in disorder.get("subtypes", []) or []:
        parts.append(str(subtype.get("name", "")))
        parts.append(str(subtype.get("icd10_code", "")))
    for group in disorder.get("specifiers", []) or []:
        parts.append(str(group.get("name", "")))
        for option in group.get("options", []) or []:
            parts.append(str(option.get("name", "")))
    return " ".join(parts).lower()


def search_text(disorder: Mapping[str, Any]) -> str:
    """Return the normalized search haystack for one disorder entry."""

    return _search_haystack(disorder)


def chapter_tree(chapter_id: str | None = None) -> tuple[dict[str, Any], ...]:
    """Return chapters with their disorder entries attached."""

    bundle = load_schema_bundle()
    chapters: list[dict[str, Any]] = []
    for chapter in bundle.chapters:
        if chapter_id and chapter.get("id") != chapter_id:
            continue
        item = dict(chapter)
        item["disorders"] = list(bundle.disorders_in_chapter(str(chapter["id"])))
        chapters.append(item)
    return tuple(chapters)


def differential_matrix(
    disorder_ids: Sequence[str] | str,
) -> dict[str, Any]:
    """Build a side-by-side comparison matrix.

    Accepts one id, two ids, or several ids. Pairwise entries come from each
    disorder's ``differential`` list; missing pairs get a clear "not mapped"
    note instead of invented clinical guidance.
    """

    if isinstance(disorder_ids, str):
        ids = [disorder_ids]
    elif isinstance(disorder_ids, Sequence) and not isinstance(
        disorder_ids, (bytes, bytearray)
    ):
        ids = [str(item) for item in disorder_ids]
    else:
        raise ValueError(
            "Differential comparison needs one disorder id or a list of disorder ids."
        )
    unique: list[str] = []
    for item in ids:
        if item not in unique:
            unique.append(item)
    bundle = load_schema_bundle()
    entries = [bundle.disorder(item) for item in unique]
    comparisons: list[dict[str, str]] = []
    for left_index, left in enumerate(entries):
        for right in entries[left_index + 1 :]:
            note = _pair_note(left, right)
            comparisons.append(
                {
                    "left_id": str(left["id"]),
                    "left_name": str(left["name"]),
                    "right_id": str(right["id"]),
                    "right_name": str(right["name"]),
                    "distinguish": note,
                }
            )
    return {
        "columns": [
            {
                "id": str(entry["id"]),
                "name": str(entry["name"]),
                "chapter": str(entry.get("chapter", "")),
                "icd10_code": str(entry.get("icd10_code", "")),
                "summary": str(entry.get("summary", "")),
            }
            for entry in entries
        ],
        "comparisons": comparisons,
    }


CURATED_PAIRS: dict[frozenset[str], str] = {
    frozenset({"asd", "gad"}): (
        "Ask whether worry is tied to social expectations and routines or is broad "
        "and hard to shift across settings; early social communication history "
        "and the timing of anxiety symptoms help separate the two."
    ),
    frozenset({"asd", "bipolar_i"}): (
        "Look for distinct episodes of elevated or irritable mood with increased "
        "energy and reduced sleep versus lifelong social communication differences; "
        "track mood and sleep charts over time."
    ),
    frozenset({"asd", "ptsd"}): (
        "Check for a trauma history and re-experiencing, avoidance and hyperarousal "
        "that began or worsened after an event, alongside early developmental "
        "social communication patterns."
    ),
    frozenset({"bipolar_i", "ptsd"}): (
        "Clarify whether mood elevation has a distinct episode pattern with decreased "
        "need for sleep, or whether hyperarousal and irritability track trauma reminders."
    ),
    frozenset({"bipolar_ii", "prolonged_grief"}): (
        "Ask whether grief is the central, persistent focus with yearning and "
        "preoccupation with the loss, or whether there are separate hypomanic "
        "episodes with increased energy and reduced sleep."
    ),
}


def _pair_note(left: Mapping[str, Any], right: Mapping[str, Any]) -> str:
    for entry, other in ((left, right), (right, left)):
        for row in entry.get("differential", []) or []:
            if row.get("disorder_id") == other.get("id"):
                text = str(row.get("distinguish") or "").strip()
                if text:
                    return text
    curated = CURATED_PAIRS.get(frozenset({str(left.get("id")), str(right.get("id"))}))
    if curated:
        return curated
    return (
        "No direct comparison is mapped in this schema. Review both criteria "
        "sets and the person's full history with a qualified clinician."
    )


def reference_flags(disorder: Mapping[str, Any]) -> dict[str, Any]:
    """Return the context card data for one disorder."""

    return {
        "comorbidity": list(disorder.get("comorbidity", []) or []),
        "risk": str(disorder.get("risk") or "No specific risk note is recorded."),
        "culture": str(disorder.get("culture_notes") or ""),
        "sex_gender": str(disorder.get("sex_gender_notes") or ""),
        "age_group": str(disorder.get("age_group") or "lifespan"),
        "onset": str(disorder.get("onset") or ""),
        "screener_matches": list(disorder.get("screener_matches", []) or []),
        "flag": bool(disorder.get("flag")),
        "z_code": bool(disorder.get("z_code")),
        "section_iii": bool(disorder.get("section_iii")),
        "risk_signal": bool(disorder.get("risk_signal")),
    }


def disorders_for_screener(screener_id: str) -> tuple[dict[str, Any], ...]:
    bundle = load_schema_bundle()
    return tuple(
        disorder
        for disorder in bundle.disorders
        if screener_id in (disorder.get("screener_matches") or [])
    )


def screeners_for_disorder(disorder: Mapping[str, Any]) -> tuple[str, ...]:
    return tuple(str(item) for item in (disorder.get("screener_matches") or []))


def related_disorders(disorder: Mapping[str, Any]) -> tuple[dict[str, Any], ...]:
    bundle = load_schema_bundle()
    related: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in disorder.get("differential", []) or []:
        if not isinstance(row, Mapping):
            continue
        other_id = row.get("disorder_id")
        if other_id and str(other_id) not in seen and bundle.has_disorder(str(other_id)):
            seen.add(str(other_id))
            related.append(bundle.disorder(str(other_id)))
    return tuple(related)


def validate_schema() -> list[str]:
    """Return schema integrity problems; an empty list means the data is sound."""

    problems: list[str] = []
    bundle = load_schema_bundle()
    if len(bundle.chapters) != 22:
        problems.append(f"Expected 22 chapters, found {len(bundle.chapters)}.")
    chapter_ids = [item.get("id") for item in bundle.chapters]
    if len(set(chapter_ids)) != len(chapter_ids):
        problems.append("Chapter ids must be unique.")
    numbers = sorted(int(item.get("number", 0)) for item in bundle.chapters)
    if numbers != list(range(1, 23)):
        problems.append("Chapter numbers must run from 1 to 22.")
    all_ids = {str(item.get("id")) for item in bundle.disorders}
    ids: set[str] = set()
    for disorder in bundle.disorders:
        did = str(disorder.get("id"))
        if did in ids:
            problems.append(f"Duplicate disorder id: {did}")
        ids.add(did)
        if not disorder.get("name"):
            problems.append(f"Disorder {did} has no name.")
        if not disorder.get("summary"):
            problems.append(f"Disorder {did} has no summary.")
        base_code = str(disorder.get("icd10_code") or "")
        if not disorder.get("section_iii") and not ICD10_PATTERN.match(base_code):
            problems.append(f"Disorder {did} has an invalid base ICD-10-CM code.")
        for code_key in ("icd10_other_specified", "icd10_unspecified"):
            code_value = disorder.get(code_key)
            if code_value is not None and not ICD10_PATTERN.match(str(code_value)):
                problems.append(f"Disorder {did} has an invalid {code_key} code.")
        crit_ids: set[str] = set()
        for criterion in disorder.get("criteria", []) or []:
            if not isinstance(criterion, Mapping):
                problems.append(f"Disorder {did} has a non-object criterion.")
                continue
            cid = str(criterion.get("id") or "")
            kind = str(criterion.get("kind") or "")
            if not cid or not kind:
                problems.append(f"Disorder {did} has a malformed criterion.")
            if cid in crit_ids:
                problems.append(f"Disorder {did} has duplicate criterion id {cid!r}.")
            crit_ids.add(cid)
            if kind == "symptom_count":
                items = criterion.get("items", []) or []
                if not items:
                    problems.append(f"Disorder {did} criterion {cid} has no items.")
                if not all(isinstance(item, Mapping) for item in items):
                    problems.append(f"Disorder {did} criterion {cid} has a non-object item.")
                item_ids = [str(item.get("id")) for item in items if isinstance(item, Mapping)]
                if len(set(item_ids)) != len(item_ids) or any(not item for item in item_ids):
                    problems.append(f"Disorder {did} criterion {cid} has invalid or duplicate item ids.")
                minimum = int(criterion.get("min_count", 1))
                minimum_adult = int(criterion.get("min_count_adult", minimum))
                if minimum < 1 or minimum > len(items) or minimum_adult < 1 or minimum_adult > len(items):
                    problems.append(
                        f"Disorder {did} criterion {cid} has a threshold outside its item list."
                    )
                if ("min_count_adult" in criterion) != ("adult_age" in criterion):
                    problems.append(
                        f"Disorder {did} criterion {cid} needs both adult_age and min_count_adult."
                    )
                if "adult_age" in criterion and int(criterion["adult_age"]) < 0:
                    problems.append(
                        f"Disorder {did} criterion {cid} has a negative adult_age."
                    )
                for required in criterion.get("required_any", []) or []:
                    if str(required) not in set(item_ids):
                        problems.append(
                            f"Disorder {did} criterion {cid} requires unknown core item {required!r}."
                        )
                raw_groups = criterion.get("groups", []) or []
                seen_group_ids: set[str] = set()
                for group in raw_groups:
                    if not isinstance(group, Mapping):
                        problems.append(
                            f"Disorder {did} criterion {cid} has a non-object group."
                        )
                        continue
                    group_id = str(group.get("id") or "")
                    if not group_id:
                        problems.append(
                            f"Disorder {did} criterion {cid} has a group without an id."
                        )
                    elif group_id in seen_group_ids:
                        problems.append(
                            f"Disorder {did} criterion {cid} has duplicate group id {group_id!r}."
                        )
                    seen_group_ids.add(group_id)
                    group_items = [str(item) for item in group.get("item_ids", []) or []]
                    if not group_items or any(item not in set(item_ids) for item in group_items):
                        problems.append(
                            f"Disorder {did} criterion {cid} has a group with unknown items."
                        )
                    group_min = int(group.get("min_count", 0))
                    if group_min < 1 or group_min > len(group_items):
                        problems.append(
                            f"Disorder {did} criterion {cid} has a group threshold outside its items."
                        )
                    group_min_adult = group.get("min_count_adult")
                    if group_min_adult is not None:
                        if "adult_age" not in criterion:
                            problems.append(
                                f"Disorder {did} criterion {cid} group has min_count_adult without adult_age."
                            )
                        if int(group_min_adult) < 1 or int(group_min_adult) > len(group_items):
                            problems.append(
                                f"Disorder {did} criterion {cid} has a group adult threshold outside its items."
                            )
            elif kind == "duration":
                minimum = float(criterion.get("min_months", 0))
                if minimum < 0:
                    problems.append(f"Disorder {did} criterion {cid} has a negative duration.")
                if "max_months" in criterion:
                    maximum = float(criterion["max_months"])
                    if maximum < minimum:
                        problems.append(
                            f"Disorder {did} criterion {cid} has max_months below min_months."
                        )
                if ("min_months_adult" in criterion) != ("adult_age" in criterion):
                    problems.append(
                        f"Disorder {did} criterion {cid} needs both adult_age and min_months_adult."
                    )
                if "min_months_adult" in criterion and float(criterion["min_months_adult"]) < 0:
                    problems.append(
                        f"Disorder {did} criterion {cid} has a negative adult duration."
                    )
            elif kind == "exclusion":
                gates = criterion.get("gates", []) or []
                if not gates:
                    problems.append(f"Disorder {did} criterion {cid} has no rule-out gates.")
                if len(set(str(gate) for gate in gates)) != len(gates) or any(
                    not str(gate).strip() for gate in gates
                ):
                    problems.append(
                        f"Disorder {did} criterion {cid} has duplicate or empty rule-out gates."
                    )
            elif kind == "required":
                if int(criterion.get("min_count", 1)) < 1:
                    problems.append(f"Disorder {did} criterion {cid} has an invalid min_count.")
                if "min_age" in criterion and int(criterion["min_age"]) < 0:
                    problems.append(f"Disorder {did} criterion {cid} has an invalid min_age.")
            elif kind == "onset":
                if "max_age" in criterion and int(criterion["max_age"]) < 0:
                    problems.append(f"Disorder {did} criterion {cid} has an invalid max_age.")
            elif kind in ("multi_setting", "impairment", "functional_impact"):
                if "min_settings" in criterion and int(criterion["min_settings"]) < 1:
                    problems.append(f"Disorder {did} criterion {cid} has an invalid min_settings.")
            elif kind not in ("symptom_count", "duration", "exclusion"):
                problems.append(f"Disorder {did} criterion {cid} has unknown kind {kind!r}.")
            if kind == "duration":
                if "min_exclusive" in criterion and not isinstance(criterion["min_exclusive"], bool):
                    problems.append(f"Disorder {did} criterion {cid} needs boolean min_exclusive.")
                if "max_inclusive" in criterion and not isinstance(criterion["max_inclusive"], bool):
                    problems.append(f"Disorder {did} criterion {cid} needs boolean max_inclusive.")
        subtypes = disorder.get("subtypes", []) or []
        subtype_ids = [item.get("id") for item in subtypes if isinstance(item, Mapping)]
        if len(set(subtype_ids)) != len(subtypes) or any(not item for item in subtype_ids):
            problems.append(f"Disorder {did} has duplicate or invalid subtype ids.")
        for subtype in subtypes:
            code_value = subtype.get("icd10_code")
            if code_value is not None and not ICD10_PATTERN.match(str(code_value)):
                problems.append(f"Disorder {did} subtype has an invalid ICD-10-CM code.")
        spec_groups = disorder.get("specifiers", []) or []
        group_ids = [group.get("id") for group in spec_groups if isinstance(group, Mapping)]
        if len(set(group_ids)) != len(spec_groups) or any(not item for item in group_ids):
            problems.append(f"Disorder {did} has duplicate or invalid specifier group ids.")
        global_options: set[str] = set()
        for group in spec_groups:
            options = group.get("options", []) or []
            if not options:
                problems.append(f"Disorder {did} specifier {group.get('id')} has no options.")
            if not isinstance(group.get("multiple", True), bool):
                problems.append(f"Disorder {did} specifier {group.get('id')} needs boolean multiple.")
            option_ids = [option.get("id") for option in options if isinstance(option, Mapping)]
            if len(set(option_ids)) != len(options) or any(not option for option in option_ids):
                problems.append(
                    f"Disorder {did} specifier {group.get('id')} has duplicate or invalid option ids."
                )
            for option in options:
                option_id = str(option.get("id"))
                if option_id in global_options:
                    problems.append(
                        f"Disorder {did} has ambiguous specifier option id {option_id!r}."
                    )
                global_options.add(option_id)
                opt_code = option.get("icd10_code")
                if opt_code is not None and not ICD10_PATTERN.match(str(opt_code)):
                    problems.append(
                        f"Disorder {did} specifier option {option_id} has an invalid code."
                    )
        for screener in disorder.get("screener_matches", []) or []:
            if screener not in SUPPORTED_SCREENERS:
                problems.append(f"Disorder {did} references unsupported screener {screener!r}.")
        criteria_by_id = {
            str(item.get("id")): item
            for item in disorder.get("criteria", []) or []
            if isinstance(item, Mapping)
        }
        for cid, hint in (disorder.get("screener_hints") or {}).items():
            criterion = criteria_by_id.get(str(cid))
            if criterion is None:
                problems.append(f"Disorder {did} screener hint points to unknown criterion {cid!r}.")
                continue
            if not isinstance(hint, Mapping):
                problems.append(f"Disorder {did} screener hint for {cid!r} is malformed.")
                continue
            if hint.get("screener") not in SUPPORTED_SCREENERS:
                problems.append(f"Disorder {did} screener hint uses unsupported screener.")
            item_ids = {
                str(item.get("id"))
                for item in criterion.get("items", []) or []
                if isinstance(item, Mapping)
            }
            if not isinstance(hint.get("items"), Mapping) or not hint.get("items"):
                problems.append(f"Disorder {did} screener hint for {cid!r} has no item rules.")
                continue
            for item_id, rule in hint.get("items").items():
                if str(item_id) not in item_ids:
                    problems.append(
                        f"Disorder {did} screener hint points to unknown item {item_id!r}."
                    )
                if not isinstance(rule, Mapping):
                    problems.append(
                        f"Disorder {did} screener hint rule for {item_id!r} is malformed."
                    )
                    continue
                try:
                    question = int(rule.get("question", 0))
                    min_value = int(rule.get("min_value", 1))
                except (TypeError, ValueError):
                    problems.append(
                        f"Disorder {did} screener hint rule for {item_id!r} needs numeric bounds."
                    )
                    continue
                if question < 1 or min_value < 0:
                    problems.append(
                        f"Disorder {did} screener hint rule for {item_id!r} has invalid bounds."
                    )
        for row in disorder.get("differential", []) or []:
            target = row.get("disorder_id")
            if target:
                if target not in all_ids:
                    problems.append(f"Disorder {did} points to unknown differential {target}.")
                if target == did:
                    problems.append(f"Disorder {did} lists itself as a differential comparison.")
                if not str(row.get("distinguish") or "").strip():
                    problems.append(f"Disorder {did} has an empty differential note for {target}.")
    for chapter in bundle.chapters:
        if not any(item.get("chapter") == chapter.get("id") for item in bundle.disorders):
            problems.append(f"Chapter {chapter.get('id')} has no disorder entries.")
    return problems
