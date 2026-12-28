"""Unit tests for shared knowledge/RAG pydantic models."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from pkg.models.knowledge import (
    CatalogueItemRow,
    CatalogueItemType,
    ParseReport,
    normalize_catalogue_item_type,
)
from pkg.models.rag import LlmStructuredAnswer, RagAnswerRequest, RagAnswerResponse, RagOutcome


def test_normalize_catalogue_item_type_accepts_title_case() -> None:
    assert normalize_catalogue_item_type("Product") == CatalogueItemType.PRODUCT
    assert normalize_catalogue_item_type("  COURSE ") == CatalogueItemType.COURSE


def test_normalize_catalogue_item_type_rejects_unknown() -> None:
    with pytest.raises(ValueError, match="product, service, or course"):
        normalize_catalogue_item_type("webinar")


def test_catalogue_item_row_parses_csv_item_type_label() -> None:
    row = CatalogueItemRow(
        external_item_id="ABH-001",
        item_type="Service",
        name="Consult",
    )
    assert row.item_type == CatalogueItemType.SERVICE


def test_parse_report_accepts_empty_preview() -> None:
    report = ParseReport(rows_total=3, rows_ok=2, rows_skipped=1, errors=[], preview=[])
    assert report.rows_ok == 2


def test_rag_answer_request_requires_question() -> None:
    with pytest.raises(ValidationError):
        RagAnswerRequest(question="")


def test_rag_answer_response_answer_requires_text() -> None:
    with pytest.raises(ValidationError, match="answer_text"):
        RagAnswerResponse(outcome=RagOutcome.ANSWER, answer_text=None)


def test_rag_answer_response_limit_without_text() -> None:
    body = RagAnswerResponse(outcome=RagOutcome.LIMIT, reason="no evidence")
    assert body.answer_text is None


def test_llm_structured_answer_rejects_invalid_outcome() -> None:
    with pytest.raises(ValidationError):
        LlmStructuredAnswer(outcome="guess", answer_text="hi")  # type: ignore[arg-type]


def test_llm_structured_answer_accepts_valid_json_shape() -> None:
    parsed = LlmStructuredAnswer(
        outcome="handoff",
        answer_text="",
        citation_chunk_ids=[],
        reason="conflicting price",
    )
    assert parsed.outcome == RagOutcome.HANDOFF


def test_rag_answer_response_citations_carry_source_url() -> None:
    body = RagAnswerResponse(
        outcome=RagOutcome.ANSWER,
        answer_text="Here is the serum.",
        citations=[
            {
                "chunk_id": "c1",
                "external_item_id": "ABH-001",
                "source_url": "https://example.com/p/1",
                "name": "Serum",
            }
        ],
    )
    assert body.citations[0].source_url == "https://example.com/p/1"