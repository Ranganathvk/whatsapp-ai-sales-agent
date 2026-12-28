"""Postgres persistence for catalogue rows, audit events, and search chunks."""

from __future__ import annotations

import json
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from pkg.models.knowledge import (
    CatalogueItemResponse,
    CatalogueItemRow,
    CatalogueItemType,
)

_INSERT_CATALOGUE = text(
    """
    INSERT INTO catalogue_item (
        id, business_id, knowledge_item_id, external_item_id, item_type, name,
        category, price_or_fee, size_or_duration, target_audience,
        description, key_details, source_url
    ) VALUES (
        :id, :business_id, :knowledge_item_id, :external_item_id, :item_type, :name,
        :category, :price_or_fee, :size_or_duration, :target_audience,
        :description, :key_details, :source_url
    )
    """
)

_DELETE_CATALOGUE_FOR_UPLOAD = text(
    """
    DELETE FROM catalogue_item
    WHERE business_id = :business_id AND knowledge_item_id = :knowledge_item_id
    """
)

_COUNT_CATALOGUE = text(
    """
    SELECT count(*) FROM catalogue_item
    WHERE business_id = :business_id AND knowledge_item_id = :knowledge_item_id
    """
)

_LIST_CATALOGUE = text(
    """
    SELECT
        id, knowledge_item_id, external_item_id, item_type, name, category,
        price_or_fee, size_or_duration, target_audience, description,
        key_details, source_url
    FROM catalogue_item
    WHERE business_id = :business_id AND knowledge_item_id = :knowledge_item_id
    ORDER BY external_item_id
    LIMIT :limit OFFSET :offset
    """
)

_APPEND_EVENT = text(
    """
    INSERT INTO knowledge_event (
        business_id, knowledge_item_id, event_type, detail, actor_user_id
    ) VALUES (
        :business_id, :knowledge_item_id, :event_type, CAST(:detail AS jsonb), :actor_user_id
    )
    RETURNING id
    """
)

_DELETE_CHUNKS = text(
    """
    DELETE FROM knowledge_chunk
    WHERE business_id = :business_id AND item_id = :knowledge_item_id
    """
)

_INSERT_KNOWLEDGE_ITEM = text(
    """
    INSERT INTO knowledge_item (
        id, business_id, lineage_id, kind, title, language_tag, status,
        extraction_status, created_by, updated_by
    ) VALUES (
        :id, :business_id, :lineage_id, 'catalogue', :title, :language_tag, 'draft',
        'pending', :actor_user_id, :actor_user_id
    )
    """
)

_INSERT_KNOWLEDGE_SOURCE = text(
    """
    INSERT INTO knowledge_source (
        id, business_id, knowledge_item_id, original_name, media_type,
        content_hash, storage_ref
    ) VALUES (
        :id, :business_id, :knowledge_item_id, :original_name, 'csv',
        :content_hash, :storage_ref
    )
    """
)

_UPDATE_EXTRACTION_STATUS = text(
    """
    UPDATE knowledge_item
    SET extraction_status = :extraction_status,
        extraction_failure_reason = :failure_reason,
        updated_by = :actor_user_id,
        updated_at = now()
    WHERE id = :knowledge_item_id AND business_id = :business_id
    """
)

_INSERT_CHUNK = text(
    """
    INSERT INTO knowledge_chunk (
        id, business_id, item_id, language_tag, chunk_index, chunk_text,
        catalogue_item_id, category, item_type, external_item_id
    ) VALUES (
        :id, :business_id, :item_id, :language_tag, :chunk_index, :chunk_text,
        :catalogue_item_id, :category, :item_type, :external_item_id
    )
    """
)


@dataclass(frozen=True, slots=True)
class ChunkWrite:
    chunk_index: int
    chunk_text: str
    catalogue_item_id: uuid.UUID | None = None
    category: str | None = None
    item_type: CatalogueItemType | None = None
    external_item_id: str | None = None


class KnowledgeRepository:
    """Tenant-scoped SQL for catalogue ingest and chunk indexing."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create_catalogue_upload(
        self,
        business_id: uuid.UUID,
        *,
        actor_user_id: str,
        title: str,
        language_tag: str,
        original_name: str,
        content_hash: str,
        storage_ref: str,
    ) -> uuid.UUID:
        """One draft catalogue ``knowledge_item`` plus ``knowledge_source`` row."""
        item_id = uuid.uuid4()
        self._session.execute(
            _INSERT_KNOWLEDGE_ITEM,
            {
                "id": item_id,
                "business_id": business_id,
                "lineage_id": item_id,
                "title": title,
                "language_tag": language_tag,
                "actor_user_id": actor_user_id,
            },
        )
        self._session.execute(
            _INSERT_KNOWLEDGE_SOURCE,
            {
                "id": uuid.uuid4(),
                "business_id": business_id,
                "knowledge_item_id": item_id,
                "original_name": original_name,
                "content_hash": content_hash,
                "storage_ref": storage_ref,
            },
        )
        return item_id

    def set_extraction_status(
        self,
        business_id: uuid.UUID,
        knowledge_item_id: uuid.UUID,
        *,
        actor_user_id: str,
        extraction_status: str,
        failure_reason: str | None = None,
    ) -> None:
        self._session.execute(
            _UPDATE_EXTRACTION_STATUS,
            {
                "business_id": business_id,
                "knowledge_item_id": knowledge_item_id,
                "extraction_status": extraction_status,
                "failure_reason": failure_reason,
                "actor_user_id": actor_user_id,
            },
        )

    def insert_catalogue_items(
        self,
        business_id: uuid.UUID,
        knowledge_item_id: uuid.UUID,
        rows: Sequence[CatalogueItemRow],
    ) -> list[uuid.UUID]:
        ids: list[uuid.UUID] = []
        for row in rows:
            row_id = uuid.uuid4()
            self._session.execute(
                _INSERT_CATALOGUE,
                {
                    "id": row_id,
                    "business_id": business_id,
                    "knowledge_item_id": knowledge_item_id,
                    "external_item_id": row.external_item_id,
                    "item_type": row.item_type.value,
                    "name": row.name,
                    "category": row.category,
                    "price_or_fee": row.price_or_fee,
                    "size_or_duration": row.size_or_duration,
                    "target_audience": row.target_audience,
                    "description": row.description,
                    "key_details": row.key_details,
                    "source_url": row.source_url,
                },
            )
            ids.append(row_id)
        return ids

    def delete_catalogue_items_for_upload(
        self, business_id: uuid.UUID, knowledge_item_id: uuid.UUID
    ) -> int:
        result = self._session.execute(
            _DELETE_CATALOGUE_FOR_UPLOAD,
            {"business_id": business_id, "knowledge_item_id": knowledge_item_id},
        )
        return result.rowcount or 0

    def list_catalogue_items(
        self,
        business_id: uuid.UUID,
        knowledge_item_id: uuid.UUID,
        *,
        limit: int,
        offset: int,
    ) -> tuple[list[CatalogueItemResponse], int]:
        total = self._session.scalar(
            _COUNT_CATALOGUE,
            {"business_id": business_id, "knowledge_item_id": knowledge_item_id},
        )
        assert total is not None
        rows = self._session.execute(
            _LIST_CATALOGUE,
            {
                "business_id": business_id,
                "knowledge_item_id": knowledge_item_id,
                "limit": limit,
                "offset": offset,
            },
        ).mappings()
        items = [
            CatalogueItemResponse(
                id=str(row["id"]),
                knowledge_item_id=str(row["knowledge_item_id"]),
                external_item_id=row["external_item_id"],
                item_type=CatalogueItemType(row["item_type"]),
                name=row["name"],
                category=row["category"],
                price_or_fee=row["price_or_fee"],
                size_or_duration=row["size_or_duration"],
                target_audience=row["target_audience"],
                description=row["description"],
                key_details=row["key_details"],
                source_url=row["source_url"],
            )
            for row in rows
        ]
        return items, int(total)

    def append_event(
        self,
        business_id: uuid.UUID,
        knowledge_item_id: uuid.UUID | None,
        event_type: str,
        actor_user_id: str,
        detail: dict[str, Any] | None = None,
    ) -> int:
        event_id = self._session.scalar(
            _APPEND_EVENT,
            {
                "business_id": business_id,
                "knowledge_item_id": knowledge_item_id,
                "event_type": event_type,
                "detail": json.dumps(detail) if detail is not None else None,
                "actor_user_id": actor_user_id,
            },
        )
        assert event_id is not None
        return int(event_id)

    def delete_chunks_for_item(
        self, business_id: uuid.UUID, knowledge_item_id: uuid.UUID
    ) -> int:
        result = self._session.execute(
            _DELETE_CHUNKS,
            {"business_id": business_id, "knowledge_item_id": knowledge_item_id},
        )
        return result.rowcount or 0

    def insert_chunks(
        self,
        business_id: uuid.UUID,
        knowledge_item_id: uuid.UUID,
        language_tag: str,
        chunks: Sequence[ChunkWrite],
    ) -> list[uuid.UUID]:
        ids: list[uuid.UUID] = []
        for chunk in chunks:
            chunk_id = uuid.uuid4()
            item_type = chunk.item_type.value if chunk.item_type is not None else None
            self._session.execute(
                _INSERT_CHUNK,
                {
                    "id": chunk_id,
                    "business_id": business_id,
                    "item_id": knowledge_item_id,
                    "language_tag": language_tag,
                    "chunk_index": chunk.chunk_index,
                    "chunk_text": chunk.chunk_text,
                    "catalogue_item_id": chunk.catalogue_item_id,
                    "category": chunk.category,
                    "item_type": item_type,
                    "external_item_id": chunk.external_item_id,
                },
            )
            ids.append(chunk_id)
        return ids