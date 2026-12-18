"""Structured clinical reference and evaluation-prep engine."""

from .codes import (
    CodeResolutionError,
    VALID_MODIFIERS,
    resolve_icd10,
    resolve_specifiers,
    resolve_subtype,
)
from .differential import (
    AGE_GROUPS,
    chapter_tree,
    differential_matrix,
    disorders_for_screener,
    reference_flags,
    related_disorders,
    screeners_for_disorder,
    search_disorders,
    search_text,
    validate_schema,
)
from .evaluator import (
    CriterionStatus,
    EvaluationResult,
    evaluate_disorder,
    screener_hints,
)
from .pdf_index import (
    PDFIndexError,
    data_directory,
    extract_pdf_text_chunks,
    find_terms_in_pdf,
    load_pdf_index,
    page_for,
    save_pdf_index,
    validate_pdf_path,
)
from .schema import SchemaBundle, SchemaError, load_schema_bundle

__all__ = [
    "AGE_GROUPS",
    "CodeResolutionError",
    "CriterionStatus",
    "EvaluationResult",
    "PDFIndexError",
    "SchemaBundle",
    "SchemaError",
    "VALID_MODIFIERS",
    "chapter_tree",
    "data_directory",
    "differential_matrix",
    "disorders_for_screener",
    "evaluate_disorder",
    "extract_pdf_text_chunks",
    "find_terms_in_pdf",
    "load_pdf_index",
    "load_schema_bundle",
    "page_for",
    "reference_flags",
    "related_disorders",
    "resolve_icd10",
    "resolve_specifiers",
    "resolve_subtype",
    "save_pdf_index",
    "screeners_for_disorder",
    "screener_hints",
    "search_disorders",
    "search_text",
    "validate_pdf_path",
    "validate_schema",
]
