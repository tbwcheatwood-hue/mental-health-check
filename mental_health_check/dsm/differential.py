"""Differential, comorbidity and search helpers for the clinical schemas."""

from __future__ import annotations

from typing import Any, Iterable, Mapping, Sequence

from .schema import load_schema_bundle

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
    needle = (query or "").strip().lower()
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
    else:
        ids = [str(item) for item in disorder_ids]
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
    for row in disorder.get("differential", []) or []:
        other_id = row.get("disorder_id")
        if other_id and bundle.has_disorder(str(other_id)):
            related.append(bundle.disorder(str(other_id)))
    return tuple(related)


def validate_schema() -> list[str]:
    """Return schema integrity problems; an empty list means the data is sound."""

    problems: list[str] = []
    bundle = load_schema_bundle()
    if len(bundle.chapters) != 22:
        problems.append(f"Expected 22 chapters, found {len(bundle.chapters)}.")
    numbers = sorted(int(item.get("number", 0)) for item in bundle.chapters)
    if numbers != list(range(1, 23)):
        problems.append("Chapter numbers must run from 1 to 22.")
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
        for criterion in disorder.get("criteria", []) or []:
            if not criterion.get("id") or not criterion.get("kind"):
                problems.append(f"Disorder {did} has a malformed criterion.")
            if criterion.get("kind") == "symptom_count":
                if not criterion.get("items"):
                    problems.append(f"Disorder {did} criterion {criterion.get('id')} has no items.")
                minimum = int(criterion.get("min_count", 1))
                if minimum > len(criterion.get("items", []) or []):
                    problems.append(
                        f"Disorder {did} criterion {criterion.get('id')} needs more items than listed."
                    )
        subtypes = disorder.get("subtypes", []) or []
        if len({item.get("id") for item in subtypes}) != len(subtypes):
            problems.append(f"Disorder {did} has duplicate subtype ids.")
    for disorder in bundle.disorders:
        for row in disorder.get("differential", []) or []:
            target = row.get("disorder_id")
            if target and target not in ids:
                problems.append(f"Disorder {disorder.get('id')} points to unknown differential {target}.")
    return problems
