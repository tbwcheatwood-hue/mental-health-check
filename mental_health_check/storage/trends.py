"""Longitudinal trend and delta helpers. Pure data functions, no I/O."""

from __future__ import annotations

from typing import Any, Iterable, Mapping, Sequence

MEANINGFUL_DELTA = 1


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
        "crisis_triggers": [int(item) for item in crisis_triggers],
        "screen_name": str(screen_name or ""),
        "stressors": list(dict.fromkeys(str(tag) for tag in stressors)),
        "notes": str(notes or ""),
        "medication_or_routine_note": str(medication_or_routine_note or ""),
        "cross_cutting": dict(cross_cutting) if cross_cutting else None,
        "whodas": dict(whodas) if whodas else None,
        "dsm_entries": [dict(item) for item in dsm_entries],
    }


def score_series(
    records: Iterable[Mapping[str, Any]], instrument_id: str
) -> list[dict[str, Any]]:
    """Return scored records for one instrument, oldest first."""

    rows = [
        {
            "timestamp": str(record.get("timestamp") or ""),
            "score": int(record.get("score")),
            "max_score": record.get("max_score"),
            "at_or_above_threshold": record.get("at_or_above_threshold"),
            "stressors": list(record.get("stressors") or []),
            "notes": str(record.get("notes") or ""),
            "medication_or_routine_note": str(record.get("medication_or_routine_note") or ""),
        }
        for record in records
        if record.get("instrument_id") == instrument_id
        and isinstance(record.get("score"), int)
        and not isinstance(record.get("score"), bool)
    ]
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
    for record in records:
        instrument = record.get("instrument_id")
        if isinstance(instrument, str) and instrument and instrument not in found:
            if isinstance(record.get("score"), int) and not isinstance(
                record.get("score"), bool
            ):
                found.append(instrument)
    return tuple(found)


def all_trends(
    records: Iterable[Mapping[str, Any]], *, delta_threshold: int = MEANINGFUL_DELTA
) -> dict[str, dict[str, Any]]:
    record_list = list(records)
    return {
        instrument_id: trend_summary(
            record_list, instrument_id, delta_threshold=delta_threshold
        )
        for instrument_id in available_instruments(record_list)
    }


def latest_cross_cutting(
    records: Iterable[Mapping[str, Any]],
) -> dict[str, Any] | None:
    rows = [record for record in records if record.get("cross_cutting")]
    if not rows:
        return None
    rows.sort(key=lambda item: str(item.get("timestamp") or ""))
    latest = rows[-1]
    return {
        "timestamp": latest.get("timestamp"),
        "cross_cutting": dict(latest.get("cross_cutting") or {}),
        "stressors": list(latest.get("stressors") or []),
    }


def latest_whodas(records: Iterable[Mapping[str, Any]]) -> dict[str, Any] | None:
    rows = [record for record in records if record.get("whodas")]
    if not rows:
        return None
    rows.sort(key=lambda item: str(item.get("timestamp") or ""))
    latest = rows[-1]
    return {
        "timestamp": latest.get("timestamp"),
        "whodas": dict(latest.get("whodas") or {}),
    }
