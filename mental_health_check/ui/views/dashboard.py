"""Overview/dashboard helpers."""

from __future__ import annotations

from typing import Any


def recent_summary_text(app: Any) -> str:
    """Return a short recent-session summary for the overview page."""

    if app.store.mode == "vault":
        if not app.store.unlocked:
            return "Privacy mode: Encrypted vault (locked). Unlock it in Privacy & Settings to view saved history."
        records = app.all_records()
        if not records:
            return "Privacy mode: Encrypted vault (unlocked). No saved sessions yet."
        latest = records[-1]
        label = latest.get("instrument_id") or latest.get("kind") or "session"
        score = latest.get("score")
        if isinstance(score, int) and not isinstance(score, bool):
            return f"Privacy mode: Encrypted vault. Latest saved session: {label.upper()} score {score}/{latest.get('max_score') or 6}. See Trends for changes."
        return "Privacy mode: Encrypted vault. Saved history is available in Trends & History."
    records = app.all_records()
    if not records:
        return "Privacy mode: Ephemeral session. Nothing is written to disk, and records last only until you close or wipe."
    latest = records[-1]
    label = latest.get("instrument_id") or latest.get("kind") or "session"
    score = latest.get("score")
    if isinstance(score, int) and not isinstance(score, bool):
        return f"Privacy mode: Ephemeral session. This window only: latest {label.upper()} score {score}/{latest.get('max_score') or 6}. Nothing is saved to disk."
    return "Privacy mode: Ephemeral session. Recent checks stay in memory for this window only and are never written to disk."
