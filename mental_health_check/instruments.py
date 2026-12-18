"""Public screening instrument catalog facade.

The declarative catalog lives in :mod:`mental_health_check.scales`.  This
top-level module keeps the stable import surface used by existing callers.
"""

from __future__ import annotations

from .scales import (
    CATEGORY_ORDER,
    INSTRUMENT_IDS,
    INSTRUMENTS,
    BranchSpec,
    CompoundSpec,
    DemographicCutoff,
    EscalationLink,
    Instrument,
    Question,
    ResponseOption,
    ScoringSpec,
    ScreeningResult,
    SeverityBand,
    SourceDetails,
    SubscaleResult,
    SubscaleSpec,
    categories,
    get_instrument,
    list_instruments,
    search_instruments,
)

THRESHOLD = 3
MIN_SCORE = 0
MAX_SCORE = 6

__all__ = [
    "CATEGORY_ORDER",
    "BranchSpec",
    "CompoundSpec",
    "DemographicCutoff",
    "EscalationLink",
    "INSTRUMENTS",
    "INSTRUMENT_IDS",
    "Instrument",
    "MAX_SCORE",
    "MIN_SCORE",
    "Question",
    "ResponseOption",
    "ScoringSpec",
    "ScreeningResult",
    "SeverityBand",
    "SourceDetails",
    "SubscaleResult",
    "SubscaleSpec",
    "THRESHOLD",
    "categories",
    "get_instrument",
    "list_instruments",
    "search_instruments",
]
