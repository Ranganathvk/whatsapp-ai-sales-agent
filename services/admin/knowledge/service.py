from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from pkg.ids import parse_uuid
from pkg.models.knowledge import ItemKind, ItemStatus
from services.admin.knowledge.errors import KnowledgeError, KnowledgeErrorCode
from services.admin.knowledge.repository import KnowledgeRepository
from services.admin.workspace.errors import WorkspaceError
from services.admin.workspace.service import WorkspaceService

_ITEM_NOT_FOUND = KnowledgeError(KnowledgeErrorCode.NOT_FOUND, "Item not found")


@dataclass(frozen=True)
class KnowledgeItemView:
    id: str
    business_id: str
    kind: str
    title: str
    language_tag: str | None
    status: str
    extracted_text: str | None


class KnowledgeService:
    def __init__(self, session: Session, workspace: WorkspaceService) -> None:
        self._repo = KnowledgeRepository(session)
        self._workspace = workspace

    def ingest_text(
        self,
        *,
        actor_user_id: str,
        business_id: str,
        title: str,
        kind: ItemKind,
        language_tag: str,
        text: str,
    ) -> KnowledgeItemView:
        self._workspace.require_member(
            actor_user_id=actor_user_id, business_id=business_id
        )
        cleaned = text.strip()
        if not cleaned:
            raise KnowledgeError(KnowledgeErrorCode.VALIDATION, "Text is empty")
        parsed_business = parse_uuid(business_id)
        if parsed_business is None:
            raise KnowledgeError(KnowledgeErrorCode.NOT_FOUND, "business not found")
        item_id = uuid.uuid4()
        self._repo.insert_item(
            item_id=item_id,
            business_id=parsed_business,
            lineage_id=uuid.uuid4(),
            kind=kind,
            title=title,
            language_tag=language_tag,
            extracted_text=cleaned,
            actor_user_id=actor_user_id,
        )
        return self._view(self._require_item(item_id))

    def mark_ready(self, *, actor_user_id: str, item_id: str) -> KnowledgeItemView:
        row = self._row_for_member(item_id, actor_user_id, lock=True)
        if row["status"] != ItemStatus.DRAFT.value:
            raise KnowledgeError(
                KnowledgeErrorCode.CONFLICT, "Only draft items can be marked ready"
            )
        if not row["language_tag"]:
            raise KnowledgeError(KnowledgeErrorCode.VALIDATION, "language_tag is required")
        if not (row["extracted_text"] or "").strip():
            raise KnowledgeError(KnowledgeErrorCode.VALIDATION, "extracted_text is required")
        if row["extraction_status"] != "ok":
            raise KnowledgeError(KnowledgeErrorCode.VALIDATION, "Extraction is not ok")

        try:
            self._repo.supersede_ready_in_lineage(
                lineage_id=row["lineage_id"], actor_user_id=actor_user_id
            )
            self._repo.set_status(
                item_id=row["id"], status=ItemStatus.READY, actor_user_id=actor_user_id
            )
        except IntegrityError as exc:
            raise KnowledgeError(
                KnowledgeErrorCode.CONFLICT,
                "Another ready version exists for this lineage",
            ) from exc
        self._recompute_workspace_ready(row["business_id"])
        return self._view(self._require_item(row["id"]))

    def withdraw(self, *, actor_user_id: str, item_id: str) -> KnowledgeItemView:
        row = self._row_for_member(item_id, actor_user_id, lock=True)
        if row["status"] != ItemStatus.READY.value:
            raise KnowledgeError(
                KnowledgeErrorCode.CONFLICT, "Only ready items can be withdrawn"
            )
        self._repo.set_status(
            item_id=row["id"], status=ItemStatus.WITHDRAWN, actor_user_id=actor_user_id
        )
        self._recompute_workspace_ready(row["business_id"])
        return self._view(self._require_item(row["id"]))

    def list_items(
        self, *, actor_user_id: str, business_id: str, status: ItemStatus | None = None
    ) -> list[KnowledgeItemView]:
        self._workspace.require_member(
            actor_user_id=actor_user_id, business_id=business_id
        )
        parsed_business = parse_uuid(business_id)
        if parsed_business is None:
            raise KnowledgeError(KnowledgeErrorCode.NOT_FOUND, "business not found")
        return [
            self._view(self._require_item(item_id))
            for item_id in self._repo.list_item_ids(
                business_id=parsed_business, status=status
            )
        ]

    def _row_for_member(
        self, item_id: str, actor_user_id: str, *, lock: bool
    ) -> dict:
        parsed_id = parse_uuid(item_id)
        if parsed_id is None:
            raise _ITEM_NOT_FOUND
        row = self._repo.lock_item(parsed_id) if lock else self._repo.get_item(parsed_id)
        if row is None:
            raise _ITEM_NOT_FOUND
        try:
            self._workspace.require_member(
                actor_user_id=actor_user_id, business_id=str(row["business_id"])
            )
        except WorkspaceError as exc:
            raise _ITEM_NOT_FOUND from exc
        return row

    def _require_item(self, item_id: uuid.UUID) -> dict:
        row = self._repo.get_item(item_id)
        if row is None:
            raise _ITEM_NOT_FOUND
        return row

    def _recompute_workspace_ready(self, business_id: uuid.UUID) -> None:
        count = self._repo.ready_count(business_id)
        self._workspace.set_ready_knowledge_signal(
            business_id=str(business_id),
            has_ready_knowledge=count > 0,
            ready_languages=self._repo.ready_languages(business_id),
        )

    def _view(self, row: dict) -> KnowledgeItemView:
        return KnowledgeItemView(
            id=str(row["id"]),
            business_id=str(row["business_id"]),
            kind=row["kind"],
            title=row["title"],
            language_tag=row["language_tag"],
            status=row["status"],
            extracted_text=row["extracted_text"],
        )
