"""Offline clinician prep report export (Markdown, JSON, PDF).

Report content is built in memory. Files are written only when the caller
explicitly calls ``write_report``. No network or third-party PDF library is
used. The report is a clinical preparation summary and is not a diagnosis.
"""

from __future__ import annotations

import json
import math
import os
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

REPORT_VERSION = 1
FOOTER_SCOPE = (
    "Clinical preparation summary. Not a diagnosis. It does not replace "
    "assessment by a licensed clinician."
)
FOOTER_LOCAL = (
    "Generated locally on this device. No network connection or upload was used."
)


class ReportError(ValueError):
    """Raised for an unsupported export format or bad output path."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _clean_text(value: Any, *, max_length: int = 50_000) -> str:
    """Turn arbitrary input into safe single-format text without control bytes."""

    if value is None:
        return ""
    text = str(value)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = "".join(
        character
        for character in text
        if character in ("\n", "\t") or ord(character) >= 32
    )
    if len(text) > max_length:
        text = text[:max_length] + " [truncated]"
    return text


def _json_safe(value: Any, *, depth: int = 0) -> Any:
    """Coerce untrusted session values to strict JSON-safe data."""

    if depth > 20:
        return _clean_text(value, max_length=2_000)
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, str):
        return _clean_text(value)
    if isinstance(value, Mapping):
        return {
            _clean_text(key, max_length=500): _json_safe(item, depth=depth + 1)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_json_safe(item, depth=depth + 1) for item in value]
    return _clean_text(value, max_length=2_000)


def _md_escape_line(line: str) -> str:
    escaped = line.replace("\\", "\\\\")
    for character in ("`", "*", "_", "[", "]", "<", ">", "&", "|", "!", "#"):
        escaped = escaped.replace(character, "\\" + character)
    if escaped.startswith(("=", "+", "-", "@")):
        escaped = "'" + escaped
    return escaped


def _md_text(value: Any, *, single_line: bool = False) -> str:
    text = _clean_text(value)
    if single_line:
        text = " ".join(text.split())
    lines = text.split("\n")
    escaped_lines = [_md_escape_line(line) for line in lines]
    return "  \n    ".join(escaped_lines)


def _md_cell(value: Any) -> str:
    return _md_text(value, single_line=True)


def _mapping_or_empty(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


def _normalize_format(fmt: Any) -> str:
    if not isinstance(fmt, str) or not fmt.strip():
        raise ReportError(f"Unsupported report format: {fmt!r}")
    normalized = fmt.strip().lower().lstrip(".")
    if normalized not in ("md", "markdown", "json", "pdf"):
        raise ReportError(f"Unsupported report format: {fmt!r}")
    return normalized


def build_report_data(context: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Normalize the report content collected from the current app session."""

    source = dict(context) if isinstance(context, Mapping) else {}
    generated_at = _clean_text(source.get("generated_at") or _now(), max_length=200)
    screeners = [
        _json_safe(dict(item))
        for item in (source.get("screeners") or [])
        if isinstance(item, Mapping)
    ]
    dsm_entries = [
        _json_safe(dict(item))
        for item in (source.get("dsm_entries") or [])
        if isinstance(item, Mapping)
    ]
    differential_questions: list[str] = []
    for entry in dsm_entries:
        questions = entry.get("differential_questions") or []
        if not isinstance(questions, list):
            continue
        for question in questions:
            text = _clean_text(question).strip()
            if text and text not in differential_questions:
                differential_questions.append(text)
    raw_stressors = source.get("stressors") or []
    stressor_tags = (
        [_clean_text(item) for item in raw_stressors]
        if isinstance(raw_stressors, (list, tuple, set))
        else []
    )
    raw_cultural = source.get("cultural_context") or {}
    cultural = {}
    if isinstance(raw_cultural, Mapping):
        for key, value in raw_cultural.items():
            clean_value = _clean_text(value)
            if clean_value.strip():
                cultural[_clean_text(key, max_length=500)] = clean_value
    raw_crisis = source.get("crisis_flags") or []
    crisis_flags = (
        [_clean_text(item) for item in raw_crisis]
        if isinstance(raw_crisis, (list, tuple, set))
        else []
    )
    raw_ai = source.get("ai_summary")
    ai_summary = _json_safe(dict(raw_ai)) if isinstance(raw_ai, Mapping) else None
    return {
        "report_version": REPORT_VERSION,
        "metadata": {
            "generated_at": generated_at,
            "privacy_mode": _clean_text(source.get("privacy_mode") or "ephemeral", max_length=100),
            "local_only": True,
            "ai_assisted": bool(ai_summary),
            "scope": FOOTER_SCOPE,
            "local_generation": FOOTER_LOCAL,
            "footer": f"{FOOTER_SCOPE} {FOOTER_LOCAL}",
            "notice": (
                "This is a structured self-assessment prep summary, not a medical "
                "record or diagnosis. A licensed clinician must verify all content."
            ),
        },
        "screeners": screeners,
        "cross_cutting": _json_safe(_mapping_or_empty(source.get("cross_cutting"))) or None,
        "whodas": _json_safe(_mapping_or_empty(source.get("whodas"))) or None,
        "stressors": stressor_tags,
        "cultural_context": cultural,
        "notes": _clean_text(source.get("notes") or ""),
        "medication_or_routine_note": _clean_text(
            source.get("medication_or_routine_note") or ""
        ),
        "dsm_entries": dsm_entries,
        "differential_questions": differential_questions,
        "safety_plan": _json_safe(_mapping_or_empty(source.get("safety_plan"))) or None,
        "crisis_flags": crisis_flags,
        "ai_summary": ai_summary,
    }


def _fmt_bool(value: Any) -> str:
    return "yes" if value else "no"


def markdown_from_data(data: Mapping[str, Any]) -> str:
    meta = data["metadata"]
    ai_summary = data.get("ai_summary")
    ai_block = ai_summary if isinstance(ai_summary, Mapping) else None
    lines: list[str] = ["# Clinician Prep Summary", ""]
    alerts: list[Any] = []
    if ai_block and isinstance(ai_block.get("safety_alert"), list):
        alerts.extend(ai_block.get("safety_alert") or [])
    for flag in data.get("crisis_flags") or []:
        if flag and flag not in alerts:
            alerts.append(flag)
    if alerts:
        lines.extend(["## Acute Risk & Safety Alert", "", "> **ACUTE RISK & SAFETY ALERT**", ""])
        for alert in alerts:
            lines.append(f"> {_md_text(alert)}")
        lines.append("")
    lines.extend(
        [
            f"Generated: {_md_text(meta.get('generated_at', ''), single_line=True)}  ",
            f"Privacy mode: {_md_text(meta.get('privacy_mode', ''), single_line=True)}  ",
            f"Local only: {_fmt_bool(meta['local_only'])}",
            "",
            f"> {_md_text(meta.get('scope') or FOOTER_SCOPE)}",
            "",
            f"> {_md_text(meta.get('notice', ''))}",
            "",
        ]
    )
    if ai_block:
        from ..ai_summary import ai_sections_markdown

        lines.append(ai_sections_markdown(ai_block))
    lines.extend(["## Completed Screening Screens", ""])
    if data["screeners"]:
        for item in data["screeners"]:
            lines.append(f"### {_md_text(item.get('name') or item.get('instrument_id'), single_line=True)}")
            lines.append("")
            lines.append(f"- Completed: {_md_text(item.get('completed_at') or 'not recorded', single_line=True)}")
            lines.append(f"- Raw score: {_md_text(item.get('score'), single_line=True)} / {_md_text(item.get('max_score', 6), single_line=True)}")
            if item.get("severity_label"):
                lines.append(f"- Score range: {_md_text(item.get('severity_label'), single_line=True)}")
            if item.get("threshold") is not None:
                lines.append(
                    f"- Follow-up threshold: {_md_text(item.get('threshold'), single_line=True)} "
                    f"(at or above: {_fmt_bool(item.get('at_or_above_threshold'))})"
                )
            if item.get("answers") is not None:
                lines.append(
                    "- Answers: "
                    + ", ".join(
                        f"Q{index + 1}={_md_text(value, single_line=True)}"
                        for index, value in enumerate(item.get("answers") or [])
                    )
                )
            for group_key, group_label in (("subscales", "Subscales"), ("domains", "Domains")):
                group = item.get(group_key) or []
                if group:
                    lines.append(f"- {group_label}:")
                    for entry in group:
                        detail = (
                            f"{_md_text(entry.get('name') or entry.get('id'), single_line=True)}: "
                            f"{_md_text(entry.get('score'), single_line=True)} / "
                            f"{_md_text(entry.get('max_score'), single_line=True)}"
                        )
                        if entry.get("band"):
                            detail += f" ({_md_text(entry.get('band'), single_line=True)})"
                        lines.append(f"  - {detail}")
            flags = item.get("flags") or []
            if flags:
                lines.append("- Scoring flags:")
                for flag in flags:
                    lines.append(f"  - {_md_text(flag)}")
            triggers = item.get("crisis_triggers") or []
            if triggers:
                lines.append(
                    "- Safety items endorsed: "
                    + ", ".join(f"Q{_md_text(number, single_line=True)}" for number in triggers)
                )
            endorsements = item.get("item_endorsements") or []
            if endorsements:
                lines.append("- Item endorsements:")
                for endorsement in endorsements:
                    lines.append(f"  - {_md_text(endorsement)}")
            calculation = item.get("calculation_lines") or []
            if calculation:
                lines.append("- Calculation:")
                for detail_line in calculation:
                    lines.append(f"  - {_md_text(detail_line)}")
            lines.append("")
    else:
        lines.extend(["No screening screen has been completed.", ""])

    lines.extend(["## 13-Domain Cross-Cutting Profile", ""])
    cross = data.get("cross_cutting")
    if cross:
        lines.append(f"- Completed items: {_md_text(cross.get('answered'), single_line=True)} of {_md_text(cross.get('total'), single_line=True)}")
        lines.append(f"- Acute risk flag: {_fmt_bool(cross.get('acute_risk'))}")
        lines.append(
            "- Recommended validated screeners: "
            + (", ".join(_md_text(item, single_line=True) for item in (cross.get("recommended_screeners") or [])) or "none")
        )
        lines.append("")
        lines.append("| Domain | Score | Max | Elevated |")
        lines.append("| --- | --- | --- | --- |")
        for domain in cross.get("domains") or []:
            lines.append(
                f"| {_md_cell(domain.get('name'))} | {_md_cell(domain.get('score'))} | "
                f"{_md_cell(domain.get('max_score'))} | {_fmt_bool(domain.get('elevated'))} |"
            )
        lines.append("")
    else:
        lines.extend(["No cross-cutting check has been completed.", ""])

    lines.extend(["## Functional Impact (WHODAS-style)", ""])
    whodas = data.get("whodas")
    if whodas:
        lines.append(f"- Score: {_md_text(whodas.get('score_100'), single_line=True)} out of 100")
        lines.append(f"- Threshold: {_md_text(whodas.get('threshold'), single_line=True)} out of 100")
        lines.append(f"- Impaired range: {_fmt_bool(whodas.get('impaired'))}")
        for domain_id, score in (whodas.get("domain_scores") or {}).items():
            lines.append(f"- {_md_text(str(domain_id).replace('_', ' ').title(), single_line=True)}: {_md_text(score, single_line=True)} out of 100")
        lines.append("")
    else:
        lines.extend(["No functional impact check has been completed.", ""])

    lines.extend(["## Context and Stressors", ""])
    if data["stressors"]:
        lines.append("- Stressor tags: " + ", ".join(_md_text(item, single_line=True) for item in data["stressors"]))
    else:
        lines.append("- Stressor tags: none recorded")
    if data["cultural_context"]:
        lines.append("- Cultural context prompts:")
        for key, value in data["cultural_context"].items():
            lines.append(f"  - {_md_text(key, single_line=True)}: {_md_text(value)}")
    if data["notes"]:
        lines.append(f"- Notes: {_md_text(data['notes'])}")
    if data["medication_or_routine_note"]:
        lines.append(
            f"- Medication or routine note: {_md_text(data['medication_or_routine_note'])}"
        )
    lines.append("")

    lines.extend(["## DSM-5-TR Reference Checkpoints (Not a Diagnosis)", ""])
    if data["dsm_entries"]:
        for entry in data["dsm_entries"]:
            name = entry.get("disorder_name") or entry.get("disorder_id") or "Entry"
            lines.append(f"### {_md_text(name, single_line=True)}")
            lines.append("")
            lines.append(f"- Status: {_md_text(entry.get('status') or 'unchecked', single_line=True)}")
            lines.append(f"- Diagnostic status modifier: {_md_text(entry.get('modifier') or 'none', single_line=True)}")
            lines.append(f"- ICD-10-CM code: {_md_text(entry.get('icd10_code') or 'none', single_line=True)}")
            if entry.get("icd10_notes"):
                lines.append(f"- Code notes: {_md_text(entry['icd10_notes'])}")
            if entry.get("subtype_id"):
                lines.append(f"- Subtype: {_md_text(entry['subtype_id'], single_line=True)}")
            if entry.get("specifiers"):
                specifiers = entry["specifiers"]
                if isinstance(specifiers, Mapping):
                    spec_text = "; ".join(
                        f"{_md_text(str(group).replace('_', ' '), single_line=True)}: "
                        + ", ".join(
                            _md_text(value, single_line=True)
                            for value in (values if isinstance(values, (list, tuple)) else [values])
                            if _clean_text(value)
                        )
                        for group, values in specifiers.items()
                        if values
                    )
                else:
                    spec_text = _md_text(specifiers, single_line=True)
                if spec_text:
                    lines.append(f"- Specifiers: {spec_text}")
            if entry.get("reason"):
                lines.append(f"- Other specified reason: {_md_text(entry['reason'])}")
            lines.append(f"- Recording label: {_md_text(entry.get('label') or '', single_line=True)}")
            flags = entry.get("flagged_criteria") or entry.get("criteria") or []
            if flags:
                lines.append("- Criteria checkpoints:")
                for criterion in flags:
                    if isinstance(criterion, Mapping):
                        lines.append(
                            f"  - Criterion {_md_text(criterion.get('id'), single_line=True)}: "
                            f"{_md_text(criterion.get('status'), single_line=True)} "
                            f"({_md_text(criterion.get('detail', ''))})"
                        )
                    else:
                        lines.append(f"  - {_md_text(criterion)}")
            for question in entry.get("differential_questions") or []:
                lines.append(f"- Differential question: {_md_text(question)}")
            lines.append("")
    else:
        lines.extend(["No DSM-5-TR reference entries were added.", ""])

    if data["differential_questions"]:
        lines.extend(["## Differential Questions to Discuss", ""])
        for question in data["differential_questions"]:
            lines.append(f"- {_md_text(question)}")
        lines.append("")

    if data["safety_plan"]:
        lines.extend(["## Personal Safety Plan", ""])
        for key, value in data["safety_plan"].items():
            if value:
                lines.append(f"- {_md_text(str(key).replace('_', ' ').title(), single_line=True)}: {_md_text(value)}")
        lines.append("")

    if data["crisis_flags"]:
        lines.extend(["## Safety Flags", ""])
        for flag in data["crisis_flags"]:
            lines.append(f"- {_md_text(flag)}")
        lines.append("")

    lines.extend(
        [
            "## Metadata",
            "",
            f"- Report version: {_md_text(data.get('report_version', ''), single_line=True)}",
            f"- {_md_text(meta.get('local_generation', FOOTER_LOCAL), single_line=True)}",
            f"- {_md_text(meta.get('scope', FOOTER_SCOPE), single_line=True)}",
            "- ICD-10-CM codes are shown for reference and recording format; they are not a diagnosis issued by this app.",
            "",
        ]
    )
    return "\n".join(lines)


def json_from_data(data: Mapping[str, Any]) -> str:
    text = json.dumps(
        _json_safe(data), indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False
    )
    # Keep JSON safe if a consumer embeds it inside an HTML page or script tag.
    return (
        text.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
    )


# ---------------------------------------------------------------- tiny PDF
def _pdf_escape(text: str) -> str:
    text = _clean_text(text).replace("\t", "    ")
    text = "".join(character for character in text if character == "\n" or ord(character) >= 32)
    clean = (
        text.replace("—", "-")
        .replace("–", "-")
        .replace("’", "'")
        .replace("“", '"')
        .replace("”", '"')
        .replace("•", "-")
        .encode("latin-1", errors="replace")
        .decode("latin-1")
    )
    clean = clean.replace("\x00", "")
    return clean.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _wrap_lines(text: str, width: int = 92) -> list[str]:
    wrapped: list[str] = []
    for raw in text.splitlines():
        if len(raw) <= width:
            wrapped.append(raw)
            continue
        current = ""
        for word in raw.split(" "):
            while len(word) > width:
                if current:
                    wrapped.append(current)
                    current = ""
                wrapped.append(word[:width])
                word = word[width:]
            candidate = f"{current} {word}".strip()
            if len(candidate) <= width:
                current = candidate
            else:
                if current:
                    wrapped.append(current)
                current = word
        if current:
            wrapped.append(current)
    return wrapped


def pdf_from_text(text: str, footer: str = "") -> bytes:
    """Build a minimal valid PDF with Helvetica text and a metadata footer."""

    lines = _wrap_lines(text)
    if not lines or not any(line.strip() for line in lines):
        lines = ["(empty report)"]
    footer_lines = _wrap_lines(footer, width=100) if footer else []
    page_height = 792
    top = 750
    leading = 12.5
    usable = page_height - 90 - 60
    lines_per_page = max(1, int(usable / leading)) - len(footer_lines)
    pages: list[list[str]] = []
    for index in range(0, len(lines), lines_per_page):
        pages.append(lines[index : index + lines_per_page])
    if not pages:
        pages = [["(empty report)"]]

    objects: list[bytes] = []

    def add(content: bytes) -> int:
        objects.append(content)
        return len(objects)

    # Reserve object numbers 1 (catalog), 2 (pages), 3 (font).
    objects.extend([b"", b"", b""])
    page_ids: list[int] = []
    for page_lines in pages:
        parts = ["BT", "/F1 10 Tf", f"50 {top} Td", f"{leading} TL"]
        for line in page_lines:
            parts.append(f"({_pdf_escape(line)}) Tj")
            parts.append("T*")
        if footer_lines:
            parts.append("ET")
            parts.append("BT")
            parts.append("/F1 8 Tf")
            parts.append(f"50 36 Td")
            parts.append("10 TL")
            for line in footer_lines:
                parts.append(f"({_pdf_escape(line)}) Tj")
                parts.append("T*")
        parts.append("ET")
        stream = "\n".join(parts).encode("latin-1", errors="replace")
        content_id = add(
            f"<< /Length {len(stream)} >>\nstream\n".encode("ascii")
            + stream
            + b"\nendstream"
        )
        page_id = add(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 {page_height}] "
                f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>"
            ).encode("ascii")
        )
        page_ids.append(page_id)

    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    objects[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objects[1] = (
        f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("ascii")
    )
    objects[2] = (
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    )

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = [0]
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out.extend(f"{number} 0 obj\n".encode("ascii"))
        out.extend(body)
        out.extend(b"\nendobj\n")
    xref_start = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        out.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    out.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_start}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(out)


def render_report(data: Mapping[str, Any], fmt: str) -> str | bytes:
    """Render report data in memory for preview or export."""

    normalized = _normalize_format(fmt)
    if normalized in ("md", "markdown"):
        return markdown_from_data(data)
    if normalized == "json":
        return json_from_data(data)
    if normalized == "pdf":
        metadata = data.get("metadata") if isinstance(data, Mapping) else None
        footer_value = metadata.get("footer") if isinstance(metadata, Mapping) else None
        footer = str(footer_value if footer_value is not None else f"{FOOTER_SCOPE} {FOOTER_LOCAL}")
        text = markdown_from_data(data)
        # Keep the PDF readable while avoiding markup noise.
        plain = text.replace("# ", "").replace("## ", "").replace("### ", "")
        return pdf_from_text(plain, footer=footer)
    raise ReportError(f"Unsupported report format: {fmt!r}")


def _write_private_bytes(target: Path, content: bytes) -> None:
    """Write one report atomically with owner-only permissions."""

    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(
        f".{target.name}.{os.getpid()}.{secrets.token_hex(6)}.tmp"
    )
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = -1
    try:
        fd = os.open(temp, flags, 0o600)
        try:
            os.fchmod(fd, 0o600)
        except OSError:
            pass
        with os.fdopen(fd, "wb") as handle:
            fd = -1
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, target)
        try:
            os.chmod(target, 0o600)
        except OSError:
            pass
        if hasattr(os, "O_DIRECTORY"):
            try:
                dir_fd = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(dir_fd)
                finally:
                    os.close(dir_fd)
            except OSError:
                pass
    except OSError:
        if fd != -1:
            try:
                os.close(fd)
            except OSError:
                pass
        try:
            temp.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def write_report(path: str | Path, fmt: str, data: Mapping[str, Any]) -> Path:
    """Explicitly write one report file to a user-chosen local path."""

    raw_path = str(path if path is not None else "").strip()
    if not raw_path or "\x00" in raw_path:
        raise ReportError("Choose a local file path for the report.")
    target = Path(raw_path).expanduser()
    normalized = _normalize_format(fmt)
    if normalized in ("md", "markdown"):
        suffix = ".md"
    elif normalized == "json":
        suffix = ".json"
    elif normalized == "pdf":
        suffix = ".pdf"
    else:
        raise ReportError(f"Unsupported report format: {fmt!r}")
    try:
        if target.suffix.lower() != suffix:
            target = target.with_suffix(suffix)
    except ValueError as exc:
        raise ReportError("Choose a valid local file path for the report.") from exc
    content = render_report(data, normalized)
    payload = content if isinstance(content, bytes) else content.encode("utf-8")
    try:
        _write_private_bytes(target, payload)
    except OSError as exc:
        raise ReportError(f"The report could not be written to {target}.") from exc
    return target


def preview_lines(data: Mapping[str, Any], fmt: str = "md") -> tuple[str, ...]:
    content = render_report(data, fmt)
    if isinstance(content, bytes):
        return ("PDF binary preview is not shown as text. Use Export PDF.",)
    return tuple(str(content).splitlines())
