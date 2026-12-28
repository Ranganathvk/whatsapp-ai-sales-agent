from __future__ import annotations

import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session

from pkg.models.knowledge import ItemKind, ItemStatus


class KnowledgeRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def insert_item(
        self,
        *,
        item_id: uuid.UUID,
        business_id: uuid.UUID,
        lineage_id: uuid.UUID,
        kind: ItemKind,
        title: str,
        language_tag: str,
        extracted_text: str,
        actor_user_id: str,
    ) -> None:
        self._session.execute(
            text(
                """
                INSERT INTO knowledge_item (
                    id, business_id, lineage_id, version_no, kind, title,
                    language_tag, status, extraction_status, extracted_text,
                    created_by, updated_by
                ) VALUES (
                    :id, :business_id, :lineage_id, 1, :kind, :title,
                    :language_tag, 'draft', 'ok', :extracted_text,
                    :actor, :actor
                )
                """
            ),
            {
                "id": item_id,
                "business_id": business_id,
                "lineage_id": lineage_id,
                "kind": kind.value,
                "title": title,
                "language_tag": language_tag,
                "extracted_text": extracted_text,
                "actor": actor_user_id,
            },
        )

    def get_item(self, item_id: uuid.UUID) -> dict | None:
        row = (
            self._session.execute(
                text(
                    """
                    SELECT
                        id, business_id, lineage_id, kind, title, language_tag,
                        status, extraction_status, extracted_text
                    FROM knowledge_item
                    WHERE id = :id
                    """
                ),
                {"id": item_id},
            )
            .mappings()
            .first()
        )
        return None if row is None else dict(row)

    def lock_item(self, item_id: uuid.UUID) -> dict | None:
        row = (
            self._session.execute(
                text(
                    """
                    SELECT
                        id, business_id, lineage_id, kind, title, language_tag,
                        status, extraction_status, extracted_text
                    FROM knowledge_item
                    WHERE id = :id
                    FOR UPDATE
                    """
                ),
                {"id": item_id},
            )
            .mappings()
            .first()
        )
        return None if row is None else dict(row)

    def supersede_ready_in_lineage(
        self, *, lineage_id: uuid.UUID, actor_user_id: str
    ) -> None:
        self._session.execute(
            text(
                """
                UPDATE knowledge_item
                SET status = 'superseded',
                    updated_by = :actor,
                    updated_at = now()
                WHERE lineage_id = :lineage_id AND status = 'ready'
                """
            ),
            {"lineage_id": lineage_id, "actor": actor_user_id},
        )

    def set_status(
        self, *, item_id: uuid.UUID, status: ItemStatus, actor_user_id: str
    ) -> None:
        self._session.execute(
            text(
                """
                UPDATE knowledge_item
                SET status = :status, updated_by = :actor, updated_at = now()
                WHERE id = :id
                """
            ),
            {"id": item_id, "status": status.value, "actor": actor_user_id},
        )

    def list_item_ids(
        self, *, business_id: uuid.UUID, status: ItemStatus | None
    ) -> list[uuid.UUID]:
        if status is None:
            rows = self._session.execute(
                text(
                    """
                    SELECT id FROM knowledge_item
                    WHERE business_id = :business_id
                    ORDER BY created_at DESC
                    """
                ),
                {"business_id": business_id},
            )
        else:
            rows = self._session.execute(
                text(
                    """
                    SELECT id FROM knowledge_item
                    WHERE business_id = :business_id AND status = :status
                    ORDER BY created_at DESC
                    """
                ),
                {"business_id": business_id, "status": status.value},
            )
        return [row[0] for row in rows]

    def ready_count(self, business_id: uuid.UUID) -> int:
        return int(
            self._session.execute(
                text(
                    """
                    SELECT count(*) FROM knowledge_item
                    WHERE business_id = :business_id AND status = 'ready'
                    """
                ),
                {"business_id": business_id},
            ).scalar_one()
        )

    def ready_languages(self, business_id: uuid.UUID) -> list[str]:
        rows = self._session.execute(
            text(
                """
                SELECT DISTINCT language_tag FROM knowledge_item
                WHERE business_id = :business_id
                  AND status = 'ready'
                  AND language_tag IS NOT NULL
                """
            ),
            {"business_id": business_id},
        )
        return [row[0] for row in rows]
