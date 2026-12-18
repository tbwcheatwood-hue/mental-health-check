"""Read-only loader and helpers for original structured clinical schemas."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


class SchemaError(ValueError):
    """Raised when the local schema data is malformed."""


@dataclass(frozen=True)
class SchemaBundle:
    meta: dict[str, Any]
    chapters: tuple[dict[str, Any], ...]
    disorders: tuple[dict[str, Any], ...]

    def chapter(self, chapter_id: str) -> dict[str, Any]:
        for item in self.chapters:
            if item["id"] == chapter_id:
                return item
        raise SchemaError(f"Unknown chapter: {chapter_id!r}")

    def disorder(self, disorder_id: str) -> dict[str, Any]:
        for item in self.disorders:
            if item["id"] == disorder_id:
                return item
        raise SchemaError(f"Unknown disorder: {disorder_id!r}")

    def has_disorder(self, disorder_id: str) -> bool:
        return any(item["id"] == disorder_id for item in self.disorders)

    def disorders_in_chapter(self, chapter_id: str) -> tuple[dict[str, Any], ...]:
        return tuple(item for item in self.disorders if item["chapter"] == chapter_id)


_BUNDLE: SchemaBundle | None = None


def load_schema_bundle(path: Path | None = None) -> SchemaBundle:
    """Load the schema bundle from disk. This only reads local package data."""

    global _BUNDLE
    if path is None and _BUNDLE is not None:
        return _BUNDLE
    target = path or (DATA_DIR / "dsm_schemas.json")
    try:
        raw = target.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise SchemaError(f"Could not read schema data: {exc}") from exc
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SchemaError(f"Invalid schema JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise SchemaError("Schema root must be an object.")
    chapters = payload.get("chapters")
    disorders = payload.get("disorders")
    if not isinstance(chapters, list) or not isinstance(disorders, list):
        raise SchemaError("Schema needs chapter and disorder lists.")
    if any(not isinstance(item, dict) or not item.get("id") for item in chapters):
        raise SchemaError("Each chapter needs an id.")
    chapter_ids = {item.get("id") for item in chapters}
    seen: set[str] = set()
    for disorder in disorders:
        if not isinstance(disorder, dict) or not disorder.get("id"):
            raise SchemaError("Each disorder needs an id.")
        disorder_id = disorder["id"]
        if disorder_id in seen:
            raise SchemaError(f"Duplicate disorder id: {disorder_id}")
        seen.add(disorder_id)
        if disorder.get("chapter") not in chapter_ids:
            raise SchemaError(
                f"Disorder {disorder_id!r} has unknown chapter {disorder.get('chapter')!r}"
            )
        if not isinstance(disorder.get("criteria", []), list):
            raise SchemaError(f"Disorder {disorder_id!r} criteria must be a list.")
    bundle = SchemaBundle(
        meta=dict(payload.get("meta", {})),
        chapters=tuple(chapters),
        disorders=tuple(disorders),
    )
    if path is None:
        _BUNDLE = bundle
    return bundle
