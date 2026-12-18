"""Optional offline index for a user-supplied local DSM-5-TR PDF.

The app never ships, copies or uploads a PDF. The user links their own local
file and may record page references. This module only reads the local path
when the user explicitly asks to index it. It writes a small JSON index only
when the user explicitly saves one.
"""

from __future__ import annotations

import json
import os
import re
import zlib
from pathlib import Path
from typing import Iterable


class PDFIndexError(ValueError):
    """Raised for an invalid local PDF path or index file."""


INDEX_FILENAME = "dsm_pdf_index.json"


def data_directory() -> Path:
    base = os.environ.get("XDG_DATA_HOME")
    if base:
        return Path(base) / "mental-health-check"
    return Path.home() / ".local" / "share" / "mental-health-check"


def validate_pdf_path(path_text: str | os.PathLike[str]) -> Path:
    """Check that a user-supplied local PDF path exists and looks like a PDF."""

    text = str(path_text or "").strip()
    if not text:
        raise PDFIndexError("Enter the path to your local PDF file.")
    path = Path(text).expanduser()
    try:
        resolved = path.resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise PDFIndexError("That local PDF path does not exist.") from exc
    if not resolved.is_file():
        raise PDFIndexError("That path is not a file.")
    if resolved.suffix.lower() != ".pdf":
        raise PDFIndexError("Choose a file with the .pdf extension.")
    try:
        with resolved.open("rb") as handle:
            header = handle.read(5)
    except OSError as exc:
        raise PDFIndexError("That local PDF cannot be read.") from exc
    if header != b"%PDF-":
        raise PDFIndexError("That file does not look like a PDF.")
    return resolved


def extract_pdf_text_chunks(pdf_path: Path | str) -> tuple[str, ...]:
    """Best-effort extraction of readable text chunks from FlateDecode streams.

    This is a tiny offline helper, not a full PDF parser. It works for many
    text-based PDFs and returns an empty tuple when the PDF is scanned, is
    encrypted, is corrupted, or uses unsupported filters. Callers must not
    treat an empty result as proof that a term is absent.
    """

    try:
        data = Path(pdf_path).read_bytes()
    except (OSError, TypeError, ValueError) as exc:
        raise PDFIndexError("That local PDF cannot be read.") from exc
    if not data.startswith(b"%PDF-"):
        raise PDFIndexError("That file does not look like a PDF.")
    if re.search(rb"/Encrypt\b|/Filter\s*/Standard\b", data):
        # Encrypted PDFs hide object streams; do not return raw ciphertext text.
        return ()
    chunks: list[str] = []
    max_decoded = 4 * 1024 * 1024
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", data, re.DOTALL):
        raw = match.group(1)
        decoded = b""
        for candidate in (
            raw,
            raw.rstrip(b"\r\n"),
        ):
            try:
                inflater = zlib.decompressobj()
                decoded = inflater.decompress(candidate, max_decoded)
                break
            except zlib.error:
                continue
        if not decoded:
            decoded = raw
        # Pull text from simple PDF text-showing operators.
        texts = re.findall(rb"\((?:\\.|[^\\()])*\)", decoded)
        if texts:
            pieces = []
            for item in texts:
                inner = item[1:-1]
                inner = inner.replace(rb"\(", b"(").replace(rb"\)", b")").replace(rb"\\", b"\\")
                pieces.append(inner.decode("latin-1", errors="replace"))
            joined = " ".join(pieces)
            if joined.strip():
                chunks.append(joined)
    return tuple(chunks)


def find_terms_in_pdf(
    pdf_path: Path | str, terms: Iterable[str]
) -> dict[str, bool]:
    """Report which plain-text terms occur in the extracted text."""

    wanted = [str(term).strip() for term in terms if str(term).strip()]
    text = "\n".join(extract_pdf_text_chunks(pdf_path)).lower()
    return {term: (term.lower() in text) for term in wanted}


def load_pdf_index(path: Path | None = None) -> dict[str, Any]:
    """Load the local page-reference index, or return an empty index."""

    target = path
    if target is None:
        target = data_directory() / INDEX_FILENAME
    if "\x00" in str(target):
        return {"pdf_path": "", "pages": {}}
    try:
        if not target.exists():
            return {"pdf_path": "", "pages": {}}
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
        return {"pdf_path": "", "pages": {}}
    if not isinstance(payload, dict):
        return {"pdf_path": "", "pages": {}}
    pages = payload.get("pages")
    if not isinstance(pages, dict):
        pages = {}
    clean_pages: dict[str, int] = {}
    for key, value in pages.items():
        if (
            isinstance(value, int)
            and not isinstance(value, bool)
            and value >= 1
            and str(key).strip()
        ):
            clean_pages[str(key)] = value
    raw_path = payload.get("pdf_path")
    return {
        "pdf_path": raw_path.strip() if isinstance(raw_path, str) else "",
        "pages": clean_pages,
    }


def save_pdf_index(
    pdf_path: str,
    pages: dict[str, int] | None = None,
    *,
    path: Path | None = None,
) -> Path:
    """Save the local PDF link and page reference map after explicit user action."""

    target = path
    if target is None:
        target = data_directory() / INDEX_FILENAME
    if "\x00" in str(target):
        raise PDFIndexError("The local PDF index path is not valid.")
    clean_pages: dict[str, int] = {}
    for key, value in (pages or {}).items():
        page_key = str(key).strip()
        if not page_key:
            raise PDFIndexError("Page reference keys must not be empty.")
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise PDFIndexError("Page numbers must be whole numbers of 1 or more.")
        clean_pages[page_key] = value
    pdf_text = str(pdf_path or "").strip()
    if "\x00" in pdf_text:
        raise PDFIndexError("The linked local PDF path is not valid.")
    if pdf_text and not pdf_text.lower().endswith(".pdf"):
        raise PDFIndexError("The linked local file must use the .pdf extension.")
    payload = {"pdf_path": pdf_text, "pages": clean_pages}
    temp_name: str | None = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        candidates = (
            target.with_name(target.name + ".tmp"),
            target.with_name(f"{target.name}.{os.getpid()}.tmp"),
        )
        fd: int | None = None
        for candidate in candidates:
            try:
                fd = os.open(
                    candidate,
                    os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                    0o600,
                )
                temp_name = str(candidate)
                break
            except FileExistsError:
                continue
        if fd is None or temp_name is None:
            raise OSError("Could not create a temporary index file.")
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, indent=2, sort_keys=True))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, target)
        temp_name = None
    except (OSError, ValueError) as exc:
        raise PDFIndexError("The local PDF index could not be saved.") from exc
    finally:
        if temp_name is not None:
            try:
                os.unlink(temp_name)
            except OSError:
                pass
    return target


def page_for(index: dict[str, Any], disorder_id: str) -> int | None:
    value = (index.get("pages") or {}).get(disorder_id)
    return value if isinstance(value, int) else None
