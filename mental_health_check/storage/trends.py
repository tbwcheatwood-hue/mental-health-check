"""Longitudinal trend and delta helpers. Pure data functions, no I/O."""

from __future__ import annotations

from typing import Any, Iterable, Mapping, Sequence

MEANINGFUL_DELTA = 1


def _safe_int(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _mapping_or_none(value: Any) -> dict[str, Any] | None:
    if isinstance(value, Mapping):
        return dict(value)
    return None


def _records_list(records: Iterable[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    return [record for record in records if isinstance(record, Mapping)]


def make_record(
    *,
    kind: str,
    timestamp: str | None = None,
    instrument_id: str | None = None,
    score: int | None = None,
    max_score: int | None = None,
    threshold: int | None = None,
    at_or_above_threshold: bool | None = None,
    answers: Sequence[Any] | None = None,
    item_endorsements: Sequence[str] | None = None,
    calculation_lines: Sequence[str] | None = None,
    severity_label: str | None = None,
    subscales: Sequence[Mapping[str, Any]] = (),
    domains: Sequence[Mapping[str, Any]] = (),
    flags: Sequence[str] = (),
    crisis_triggers: Sequence[int] = (),
    screen_name: str = "",
    stressors: Sequence[str] = (),
    notes: str = "",
    medication_or_routine_note: str = "",
    cross_cutting: Mapping[str, Any] | None = None,
    whodas: Mapping[str, Any] | None = None,
    dsm_entries: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    """Build a plain record that can live in memory or in the encrypted vault."""

    from datetime import datetime, timezone

    return {
        "kind": kind,
        "timestamp": timestamp or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "instrument_id": instrument_id,
        "score": score,
        "max_score": max_score,
        "threshold": threshold,
        "at_or_above_threshold": at_or_above_threshold,
        "answers": list(answers) if answers is not None else None,
        "item_endorsements": list(item_endorsements or []),
        "calculation_lines": list(calculation_lines or item_endorsements or []),
        "severity_label": severity_label or "",
        "subscales": [dict(item) for item in subscales],
        "domains": [dict(item) for item in domains],
        "flags": [str(item) for item in flags],
        "crisis_triggers": [
            number
            for number in (_safe_int(item) for item in crisis_triggers)
            if number is not None
        ],
        "screen_name": str(screen_name or ""),
        "stressors": list(dict.fromkeys(str(tag) for tag in stressors)),
        "notes": str(notes or ""),
        "medication_or_routine_note": str(medication_or_routine_note or ""),
        "cross_cutting": _mapping_or_none(cross_cutting),
        "whodas": _mapping_or_none(whodas),
        "dsm_entries": [dict(item) for item in dsm_entries],
    }


def score_series(
    records: Iterable[Mapping[str, Any]], instrument_id: str
) -> list[dict[str, Any]]:
    """Return scored records for one instrument, oldest first."""

    rows = []
    for record in _records_list(records):
        score = _safe_int(record.get("score"))
        if score is None or record.get("instrument_id") != instrument_id:
            continue
        stressors = record.get("stressors")
        rows.append(
            {
                "timestamp": str(record.get("timestamp") or ""),
                "score": score,
                "max_score": record.get("max_score"),
                "at_or_above_threshold": record.get("at_or_above_threshold"),
                "stressors": [str(item) for item in stressors]
                if isinstance(stressors, (list, tuple))
                else [],
                "notes": str(record.get("notes") or ""),
                "medication_or_routine_note": str(
                    record.get("medication_or_routine_note") or ""
                ),
            }
        )
    rows.sort(key=lambda item: item["timestamp"])
    return rows


def score_delta(
    earlier: int, later: int, *, delta_threshold: int = MEANINGFUL_DELTA
) -> dict[str, Any]:
    """Compare two scores. Lower symptom score is improvement."""

    delta = later - earlier
    if abs(delta) < delta_threshold:
        direction = "stable"
        meaningful = False
    elif delta < 0:
        direction = "improving"
        meaningful = True
    else:
        direction = "worsening"
        meaningful = True
    wording = {
        "improving": "Score decreased. This may show improvement.",
        "stable": "Score is stable within the meaningful shift range.",
        "worsening": "Score increased. This may show worsening.",
    }[direction]
    return {
        "from": earlier,
        "to": later,
        "delta": delta,
        "direction": direction,
        "meaningful": meaningful,
        "wording": wording,
    }


def trend_summary(
    records: Iterable[Mapping[str, Any]],
    instrument_id: str,
    *,
    delta_threshold: int = MEANINGFUL_DELTA,
) -> dict[str, Any]:
    """Return baseline, latest, step changes and overall delta for one screen."""

    series = score_series(records, instrument_id)
    if not series:
        return {
            "instrument_id": instrument_id,
            "count": 0,
            "series": [],
            "baseline": None,
            "latest": None,
            "changes": [],
            "overall": None,
            "baseline_stressors": [],
            "latest_stressors": [],
            "stressor_correlations": [],
        }
    changes: list[dict[str, Any]] = []
    for earlier, later in zip(series, series[1:]):
        change = score_delta(earlier["score"], later["score"], delta_threshold=delta_threshold)
        change.update(
            {
                "from_timestamp": earlier["timestamp"],
                "to_timestamp": later["timestamp"],
                "stressors": later["stressors"],
                "notes": later["notes"],
                "medication_or_routine_note": later["medication_or_routine_note"],
            }
        )
        changes.append(change)
    correlations: list[dict[str, Any]] = []
    for change in changes:
        if not change["meaningful"]:
            continue
        for tag in change["stressors"]:
            correlations.append(
                {
                    "stressor": tag,
                    "direction": change["direction"],
                    "delta": change["delta"],
                    "timestamp": change["to_timestamp"],
                    "note": (
                        f"Score {change['direction']} ({change['from']} to "
                        f"{change['to']}) with stressor tag {tag}."
                    ),
                }
            )
    baseline = series[0]
    latest = series[-1]
    return {
        "instrument_id": instrument_id,
        "count": len(series),
        "series": series,
        "baseline": baseline,
        "latest": latest,
        "changes": changes,
        "overall": score_delta(
            baseline["score"], latest["score"], delta_threshold=delta_threshold
        ),
        "baseline_stressors": baseline["stressors"],
        "latest_stressors": latest["stressors"],
        "stressor_correlations": correlations,
    }


def available_instruments(records: Iterable[Mapping[str, Any]]) -> tuple[str, ...]:
    found: list[str] = []
    for record in _records_list(records):
        instrument = record.get("instrument_id")
        if isinstance(instrument, str) and instrument and instrument not in found:
            if _safe_int(record.get("score")) is not None:
                found.append(instrument)
    return tuple(found)


def all_trends(
    records: Iterable[Mapping[str, Any]], *, delta_threshold: int = MEANINGFUL_DELTA
) -> dict[str, dict[str, Any]]:
    record_list = _records_list(records)
    return {
        instrument_id: trend_summary(
            record_list, instrument_id, delta_threshold=delta_threshold
        )
        for instrument_id in available_instruments(record_list)
    }


def latest_cross_cutting(
    records: Iterable[Mapping[str, Any]],
) -> dict[str, Any] | None:
    rows = [
        record
        for record in _records_list(records)
        if isinstance(record.get("cross_cutting"), Mapping)
        and record.get("cross_cutting")
    ]
    if not rows:
        return None
    rows.sort(key=lambda item: str(item.get("timestamp") or ""))
    latest = rows[-1]
    stressors = latest.get("stressors")
    return {
        "timestamp": latest.get("timestamp"),
        "cross_cutting": dict(latest.get("cross_cutting") or {}),
        "stressors": [str(item) for item in stressors]
        if isinstance(stressors, (list, tuple))
        else [],
    }


def latest_whodas(records: Iterable[Mapping[str, Any]]) -> dict[str, Any] | None:
    rows = [
        record
        for record in _records_list(records)
        if isinstance(record.get("whodas"), Mapping) and record.get("whodas")
    ]
    if not rows:
        return None
    rows.sort(key=lambda item: str(item.get("timestamp") or ""))
    latest = rows[-1]
    return {
        "timestamp": latest.get("timestamp"),
        "whodas": dict(latest.get("whodas") or {}),
    }
