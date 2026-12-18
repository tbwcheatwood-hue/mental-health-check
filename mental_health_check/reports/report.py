"""Offline clinician prep report export (Markdown, JSON, PDF).

Report content is built in memory. Files are written only when the caller
explicitly calls ``write_report``. No network or third-party PDF library is
used. The report is a clinical preparation summary and is not a diagnosis.
"""

from __future__ import annotations

import json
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


def build_report_data(context: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Normalize the report content collected from the current app session."""

    source = dict(context or {})
    generated_at = str(source.get("generated_at") or _now())
    screeners = [dict(item) for item in (source.get("screeners") or []) if isinstance(item, Mapping)]
    dsm_entries = [dict(item) for item in (source.get("dsm_entries") or []) if isinstance(item, Mapping)]
    differential_questions: list[str] = []
    for entry in dsm_entries:
        for question in entry.get("differential_questions") or []:
            text = str(question).strip()
            if text and text not in differential_questions:
                differential_questions.append(text)
    stressor_tags = [str(item) for item in (source.get("stressors") or [])]
    return {
        "report_version": REPORT_VERSION,
        "metadata": {
            "generated_at": generated_at,
            "privacy_mode": str(source.get("privacy_mode") or "ephemeral"),
            "local_only": True,
            "scope": FOOTER_SCOPE,
            "local_generation": FOOTER_LOCAL,
            "footer": f"{FOOTER_SCOPE} {FOOTER_LOCAL}",
            "notice": (
                "This is a structured self-assessment prep summary, not a medical "
                "record or diagnosis. A licensed clinician must verify all content."
            ),
        },
        "screeners": screeners,
        "cross_cutting": dict(source.get("cross_cutting") or {}) or None,
        "whodas": dict(source.get("whodas") or {}) or None,
        "stressors": stressor_tags,
        "cultural_context": {
            str(key): str(value)
            for key, value in dict(source.get("cultural_context") or {}).items()
            if str(value).strip()
        },
        "notes": str(source.get("notes") or ""),
        "medication_or_routine_note": str(source.get("medication_or_routine_note") or ""),
        "dsm_entries": dsm_entries,
        "differential_questions": differential_questions,
        "safety_plan": dict(source.get("safety_plan") or {}) or None,
        "crisis_flags": [str(item) for item in (source.get("crisis_flags") or [])],
    }


def _fmt_bool(value: Any) -> str:
    return "yes" if value else "no"


def markdown_from_data(data: Mapping[str, Any]) -> str:
    meta = data["metadata"]
    lines: list[str] = [
        "# Clinician Prep Summary",
        "",
        f"Generated: {meta['generated_at']}  ",
        f"Privacy mode: {meta['privacy_mode']}  ",
        f"Local only: {_fmt_bool(meta['local_only'])}",
        "",
        f"> {meta['notice']}",
        "",
        "## Completed Screening Screens",
        "",
    ]
    if data["screeners"]:
        for item in data["screeners"]:
            lines.append(f"### {item.get('name') or item.get('instrument_id')}")
            lines.append("")
            lines.append(f"- Completed: {item.get('completed_at') or 'not recorded'}")
            lines.append(f"- Raw score: {item.get('score')} / {item.get('max_score', 6)}")
            if item.get("threshold") is not None:
                lines.append(
                    f"- Follow-up threshold: {item.get('threshold')} "
                    f"(at or above: {_fmt_bool(item.get('at_or_above_threshold'))})"
                )
            if item.get("answers") is not None:
                lines.append(
                    "- Answers: "
                    + ", ".join(
                        f"Q{index + 1}={value}"
                        for index, value in enumerate(item.get("answers") or [])
                    )
                )
            endorsements = item.get("item_endorsements") or []
            if endorsements:
                lines.append("- Item endorsements:")
                for endorsement in endorsements:
                    lines.append(f"  - {endorsement}")
            calculation = item.get("calculation_lines") or []
            if calculation:
                lines.append("- Calculation:")
                for line in calculation:
                    lines.append(f"  - {line}")
            lines.append("")
    else:
        lines.extend(["No screening screen has been completed.", ""])

    lines.extend(["## 13-Domain Cross-Cutting Profile", ""])
    cross = data.get("cross_cutting")
    if cross:
        lines.append(f"- Completed items: {cross.get('answered')} of {cross.get('total')}")
        lines.append(f"- Acute risk flag: {_fmt_bool(cross.get('acute_risk'))}")
        lines.append(
            "- Recommended validated screeners: "
            + (", ".join(cross.get("recommended_screeners") or []) or "none")
        )
        lines.append("")
        lines.append("| Domain | Score | Max | Elevated |")
        lines.append("| --- | --- | --- | --- |")
        for domain in cross.get("domains") or []:
            lines.append(
                f"| {domain.get('name')} | {domain.get('score')} | "
                f"{domain.get('max_score')} | {_fmt_bool(domain.get('elevated'))} |"
            )
        lines.append("")
    else:
        lines.extend(["No cross-cutting check has been completed.", ""])

    lines.extend(["## Functional Impact (WHODAS-style)", ""])
    whodas = data.get("whodas")
    if whodas:
        lines.append(f"- Score: {whodas.get('score_100')} out of 100")
        lines.append(f"- Threshold: {whodas.get('threshold')} out of 100")
        lines.append(f"- Impaired range: {_fmt_bool(whodas.get('impaired'))}")
        for domain_id, score in (whodas.get("domain_scores") or {}).items():
            lines.append(f"- {str(domain_id).replace('_', ' ').title()}: {score} out of 100")
        lines.append("")
    else:
        lines.extend(["No functional impact check has been completed.", ""])

    lines.extend(["## Context and Stressors", ""])
    if data["stressors"]:
        lines.append("- Stressor tags: " + ", ".join(data["stressors"]))
    else:
        lines.append("- Stressor tags: none recorded")
    if data["cultural_context"]:
        lines.append("- Cultural context prompts:")
        for key, value in data["cultural_context"].items():
            lines.append(f"  - {key}: {value}")
    if data["notes"]:
        lines.append(f"- Notes: {data['notes']}")
    if data["medication_or_routine_note"]:
        lines.append(
            f"- Medication or routine note: {data['medication_or_routine_note']}"
        )
    lines.append("")

    lines.extend(["## DSM-5-TR Reference Checkpoints (Not a Diagnosis)", ""])
    if data["dsm_entries"]:
        for entry in data["dsm_entries"]:
            name = entry.get("disorder_name") or entry.get("disorder_id") or "Entry"
            lines.append(f"### {name}")
            lines.append("")
            lines.append(f"- Status: {entry.get('status') or 'unchecked'}")
            lines.append(f"- Diagnostic status modifier: {entry.get('modifier') or 'none'}")
            lines.append(f"- ICD-10-CM code: {entry.get('icd10_code') or 'none'}")
            if entry.get("icd10_notes"):
                lines.append(f"- Code notes: {entry['icd10_notes']}")
            if entry.get("subtype_id"):
                lines.append(f"- Subtype: {entry['subtype_id']}")
            if entry.get("specifiers"):
                specifiers = entry["specifiers"]
                if isinstance(specifiers, Mapping):
                    spec_text = "; ".join(
                        f"{group.replace('_', ' ')}: {', '.join(str(value) for value in values if str(value))}"
                        for group, values in specifiers.items()
                        if values
                    )
                else:
                    spec_text = str(specifiers)
                if spec_text:
                    lines.append(f"- Specifiers: {spec_text}")
            if entry.get("reason"):
                lines.append(f"- Other specified reason: {entry['reason']}")
            lines.append(f"- Recording label: {entry.get('label') or ''}")
            flags = entry.get("flagged_criteria") or entry.get("criteria") or []
            if flags:
                lines.append("- Criteria checkpoints:")
                for criterion in flags:
                    if isinstance(criterion, Mapping):
                        lines.append(
                            f"  - Criterion {criterion.get('id')}: "
                            f"{criterion.get('status')} ({criterion.get('detail', '')})"
                        )
                    else:
                        lines.append(f"  - {criterion}")
            for question in entry.get("differential_questions") or []:
                lines.append(f"- Differential question: {question}")
            lines.append("")
    else:
        lines.extend(["No DSM-5-TR reference entries were added.", ""])

    if data["differential_questions"]:
        lines.extend(["## Differential Questions to Discuss", ""])
        for question in data["differential_questions"]:
            lines.append(f"- {question}")
        lines.append("")

    if data["safety_plan"]:
        lines.extend(["## Personal Safety Plan", ""])
        for key, value in data["safety_plan"].items():
            if value:
                lines.append(f"- {str(key).replace('_', ' ').title()}: {value}")
        lines.append("")

    if data["crisis_flags"]:
        lines.extend(["## Safety Flags", ""])
        for flag in data["crisis_flags"]:
            lines.append(f"- {flag}")
        lines.append("")

    lines.extend(
        [
            "## Metadata",
            "",
            f"- Report version: {data['report_version']}",
            f"- {meta['local_generation']}",
            f"- {meta['scope']}",
            "- ICD-10-CM codes are shown for reference and recording format; they are not a diagnosis issued by this app.",
            "",
        ]
    )
    return "\n".join(lines)


def json_from_data(data: Mapping[str, Any]) -> str:
    return json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False)


# ---------------------------------------------------------------- tiny PDF
def _pdf_escape(text: str) -> str:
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
    return clean.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _wrap_lines(text: str, width: int = 92) -> list[str]:
    wrapped: list[str] = []
    for raw in text.splitlines():
        if len(raw) <= width:
            wrapped.append(raw)
            continue
        current = ""
        for word in raw.split(" "):
            candidate = f"{current} {word}".strip()
            if len(candidate) <= width:
                current = candidate
            else:
                if current:
                    wrapped.append(current)
                current = word[:width]
        if current:
            wrapped.append(current)
    return wrapped


def pdf_from_text(text: str, footer: str = "") -> bytes:
    """Build a minimal valid PDF with Helvetica text and a metadata footer."""

    lines = _wrap_lines(text)
    footer_lines = _wrap_lines(footer, width=100) if footer else []
    page_height = 792
    top = 750
    leading = 12.5
    usable = page_height - 90 - 60
    lines_per_page = max(1, int(usable / leading)) - len(footer_lines)
    pages: list[list[str]] = []
    for index in range(0, max(1, len(lines)), lines_per_page):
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

    normalized = fmt.lower().lstrip(".")
    if normalized in ("md", "markdown"):
        return markdown_from_data(data)
    if normalized == "json":
        return json_from_data(data)
    if normalized == "pdf":
        footer = str(data["metadata"]["footer"])
        text = markdown_from_data(data)
        # Keep the PDF readable while avoiding markup noise.
        plain = text.replace("# ", "").replace("## ", "").replace("### ", "")
        return pdf_from_text(plain, footer=footer)
    raise ReportError(f"Unsupported report format: {fmt!r}")


def write_report(path: str | Path, fmt: str, data: Mapping[str, Any]) -> Path:
    """Explicitly write one report file to a user-chosen local path."""

    target = Path(path).expanduser()
    normalized = fmt.lower().lstrip(".")
    if normalized in ("md", "markdown"):
        suffix = ".md"
    elif normalized == "json":
        suffix = ".json"
    elif normalized == "pdf":
        suffix = ".pdf"
    else:
        raise ReportError(f"Unsupported report format: {fmt!r}")
    if target.suffix.lower() != suffix:
        target = target.with_suffix(suffix)
    content = render_report(data, normalized)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_text(content, encoding="utf-8")
    except OSError as exc:
        raise ReportError(f"The report could not be written to {target}.") from exc
    return target


def preview_lines(data: Mapping[str, Any], fmt: str = "md") -> tuple[str, ...]:
    content = render_report(data, fmt)
    if isinstance(content, bytes):
        return ("PDF binary preview is not shown as text. Use Export PDF.",)
    return tuple(str(content).splitlines())
