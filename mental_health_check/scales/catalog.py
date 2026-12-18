"""Registry of all screening instruments in display order."""

from __future__ import annotations

from types import MappingProxyType

from . import (
    defs_anxiety,
    defs_core,
    defs_mood,
    defs_safety,
    defs_substance,
    defs_trauma,
)
from .schema import CATEGORY_ORDER, Instrument, validate_instrument_definition

_ALL: tuple[Instrument, ...] = (
    defs_core.INSTRUMENTS
    + defs_mood.INSTRUMENTS
    + defs_anxiety.INSTRUMENTS
    + defs_trauma.INSTRUMENTS
    + defs_substance.INSTRUMENTS
    + defs_safety.INSTRUMENTS
)

_IDS = tuple(inst.id for inst in _ALL)
if len(set(_IDS)) != len(_IDS):
    duplicates = sorted({item for item in _IDS if _IDS.count(item) > 1})
    raise ValueError(f"Duplicate instrument ids: {duplicates}")
for _instrument in _ALL:
    validate_instrument_definition(_instrument)

INSTRUMENTS: tuple[Instrument, ...] = _ALL
INSTRUMENT_IDS: tuple[str, ...] = _IDS
INSTRUMENT_MAP = MappingProxyType({inst.id: inst for inst in _ALL})


def get_instrument(instrument_id: str) -> Instrument:
    """Return one instrument by id, or raise ValueError."""

    if not isinstance(instrument_id, str) or instrument_id not in INSTRUMENT_MAP:
        raise ValueError(f"Unknown instrument: {instrument_id!r}")
    return INSTRUMENT_MAP[instrument_id]


def list_instruments(category: str | None = None) -> tuple[Instrument, ...]:
    """Return all instruments, optionally filtered to one category."""

    if category is None:
        return INSTRUMENTS
    return tuple(inst for inst in INSTRUMENTS if inst.category == category)


def categories() -> tuple[tuple[str, tuple[Instrument, ...]], ...]:
    """Return category groups in display order, omitting empty groups."""

    groups: list[tuple[str, tuple[Instrument, ...]]] = []
    for name in CATEGORY_ORDER:
        items = tuple(inst for inst in INSTRUMENTS if inst.category == name)
        if items:
            groups.append((name, items))
    return tuple(groups)


def search_instruments(query: str) -> tuple[Instrument, ...]:
    """Simple case-insensitive all-terms search across metadata and item text."""

    terms = [term for term in str(query or "").lower().split() if term]
    if not terms:
        return INSTRUMENTS
    return tuple(
        inst for inst in INSTRUMENTS if all(term in inst.search_text() for term in terms)
    )
