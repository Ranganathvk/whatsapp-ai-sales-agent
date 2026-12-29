from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field, field_validator


class ItemKind(StrEnum):
    DOCUMENT = "document"
    CATALOGUE = "catalogue"
    POLICY = "policy"


class ItemStatus(StrEnum):
    DRAFT = "draft"
    READY = "ready"
    WITHDRAWN = "withdrawn"
    SUPERSEDED = "superseded"


class ExtractionStatus(StrEnum):
    PENDING = "pending"
    OK = "ok"
    FAILED = "failed"


class IngestJobStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class CatalogueItemType(StrEnum):
    PRODUCT = "product"
    SERVICE = "service"
    COURSE = "course"


def normalize_catalogue_item_type(value: str) -> CatalogueItemType:
    """Map CSV labels to DB enum (RAG_DESIGN §4.3, §12.1 aliases)."""

    key = value.strip().lower()
    try:
        return CatalogueItemType(key)
    except ValueError as exc:
        raise ValueError(
            f"item_type must be product, service, or course (got {value!r})"
        ) from exc


class IngestTextBody(BaseModel):
    title: str = Field(min_length=1)
    kind: ItemKind = ItemKind.DOCUMENT
    language_tag: str = Field(min_length=2, max_length=16)
    text: str = Field(min_length=1)


class KnowledgeItemResponse(BaseModel):
    id: str
    business_id: str
    kind: ItemKind
    title: str
    language_tag: str | None
    status: ItemStatus
    extracted_text: str | None
    extraction_status: ExtractionStatus | None = None


class ParseRowError(BaseModel):
    row_number: int = Field(
        ge=1, description="1-based file line (1 = header row for file-level errors)"
    )
    message: str = Field(min_length=1)


class CatalogueItemRow(BaseModel):
    """One parsed CSV row ready for persistence (§4.3)."""

    external_item_id: str = Field(min_length=1)
    item_type: CatalogueItemType
    name: str = Field(min_length=1)
    category: str | None = None
    price_or_fee: str | None = None
    size_or_duration: str | None = None
    target_audience: str | None = None
    description: str | None = None
    key_details: str | None = None
    source_url: str | None = None

    @field_validator("item_type", mode="before")
    @classmethod
    def normalise_item_type(cls, value: object) -> CatalogueItemType:
        if isinstance(value, CatalogueItemType):
            return value
        if isinstance(value, str):
            return normalize_catalogue_item_type(value)
        raise TypeError("item_type must be a string or CatalogueItemType")


class CatalogueItemResponse(CatalogueItemRow):
    id: str
    knowledge_item_id: str


class ParseReport(BaseModel):
    rows_total: int = Field(ge=0)
    rows_ok: int = Field(ge=0)
    rows_skipped: int = Field(ge=0)
    errors: list[ParseRowError] = Field(default_factory=list)
    preview: list[CatalogueItemRow] = Field(default_factory=list)


class CatalogueItemsPage(BaseModel):
    items: list[CatalogueItemResponse]
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)


class KnowledgeItemsPage(BaseModel):
    items: list[KnowledgeItemResponse]
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)


class ProcessIngestJobResponse(BaseModel):
    job_id: str
    knowledge_item_id: str
    status: IngestJobStatus
    idempotent: bool = False
    parse_report: ParseReport


class CatalogueUploadAcceptedResponse(BaseModel):
    knowledge_item_id: str
    job_id: str
