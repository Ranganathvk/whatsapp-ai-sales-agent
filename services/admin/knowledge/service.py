"""Admin catalogue upload and knowledge read APIs."""

from __future__ import annotations

import uuid
import httpx2 as httpx
from sqlalchemy.orm import Session, sessionmaker

from pkg.config import AdminSettings
from pkg.db.ingest_job_repository import IngestJobRepository
from pkg.db.knowledge_repository import KnowledgeRepository
from pkg.db.workspace import require_member
from pkg.ingest_client import IngestTriggerOutcome, trigger_ingest_process_job
from pkg.knowledge.staging import stage_catalogue_upload
from pkg.models.knowledge import (
    CatalogueItemsPage,
    CatalogueUploadAcceptedResponse,
    KnowledgeItemsPage,
    ParseReport,
)


class KnowledgeItemNotFoundError(LookupError):
    """No knowledge_item row for the given id (HTTP 404)."""


class CatalogueItemNotFoundError(LookupError):
    """No catalogue_item for the given business + id (HTTP 404)."""


def accept_catalogue_upload(
    session_factory: sessionmaker[Session],
    settings: AdminSettings,
    http_client: httpx.Client,
    *,
    business_id: uuid.UUID,
    actor_user_id: str,
    original_name: str,
    file_bytes: bytes,
    language_tag: str,
) -> CatalogueUploadAcceptedResponse:
    """Commit staged rows before ingest HTTP so the worker can claim the job."""
    upload_root = settings.upload_root
    max_bytes = settings.upload_max_bytes
    with session_factory.begin() as session:
        staged = stage_catalogue_upload(
            session,
            business_id=business_id,
            actor_user_id=actor_user_id,
            original_name=original_name,
            file_bytes=file_bytes,
            language_tag=language_tag,
            upload_root=upload_root,
            max_upload_bytes=max_bytes,
        )

    trigger = trigger_ingest_process_job(
        base_url=settings.ingest_base_url,
        internal_token=settings.ingest_internal_token.get_secret_value(),
        job_id=staged.job_id,
        client=http_client,
    )
    if trigger.outcome is IngestTriggerOutcome.HTTP_ERROR:
        detail = trigger.detail or f"HTTP {trigger.status_code}"
        with session_factory.begin() as session:
            IngestJobRepository(session).mark_failed_from_pending(staged.job_id, detail)

    return CatalogueUploadAcceptedResponse(
        knowledge_item_id=str(staged.knowledge_item_id),
        job_id=str(staged.job_id),
    )


def _require_item_for_member(
    session: Session,
    knowledge_item_id: uuid.UUID,
    actor_user_id: str,
) -> tuple[uuid.UUID, KnowledgeRepository]:
    repo = KnowledgeRepository(session)
    item = repo.get_knowledge_item(knowledge_item_id)
    if item is None:
        raise KnowledgeItemNotFoundError(str(knowledge_item_id))
    business_id = uuid.UUID(item.business_id)
    require_member(session, business_id, actor_user_id)
    return business_id, repo


def get_item_parse_report(
    session: Session,
    knowledge_item_id: uuid.UUID,
    actor_user_id: str,
) -> ParseReport:
    business_id, repo = _require_item_for_member(session, knowledge_item_id, actor_user_id)
    report = repo.get_latest_parse_report(business_id, knowledge_item_id)
    if report is None:
        raise KnowledgeItemNotFoundError(str(knowledge_item_id))
    return report


def list_item_catalogue_items(
    session: Session,
    knowledge_item_id: uuid.UUID,
    actor_user_id: str,
    *,
    limit: int,
    offset: int,
) -> CatalogueItemsPage:
    business_id, repo = _require_item_for_member(session, knowledge_item_id, actor_user_id)
    items, total = repo.list_catalogue_items(
        business_id, knowledge_item_id, limit=limit, offset=offset
    )
    return CatalogueItemsPage(items=items, total=total, limit=limit, offset=offset)


def list_business_knowledge_items(
    session: Session,
    business_id: uuid.UUID,
    actor_user_id: str,
    *,
    limit: int,
    offset: int,
) -> KnowledgeItemsPage:
    require_member(session, business_id, actor_user_id)
    repo = KnowledgeRepository(session)
    items, total = repo.list_knowledge_items(business_id, limit=limit, offset=offset)
    return KnowledgeItemsPage(items=items, total=total, limit=limit, offset=offset)


def list_business_catalogue_items(
    session: Session,
    business_id: uuid.UUID,
    actor_user_id: str,
    *,
    knowledge_item_id: uuid.UUID | None,
    limit: int,
    offset: int,
) -> CatalogueItemsPage:
    require_member(session, business_id, actor_user_id)
    repo = KnowledgeRepository(session)
    items, total = repo.list_catalogue_items_for_business(
        business_id,
        knowledge_item_id=knowledge_item_id,
        limit=limit,
        offset=offset,
    )
    return CatalogueItemsPage(items=items, total=total, limit=limit, offset=offset)


def delete_business_catalogue_item(
    session: Session,
    business_id: uuid.UUID,
    catalogue_item_id: uuid.UUID,
    actor_user_id: str,
) -> None:
    require_member(session, business_id, actor_user_id)
    repo = KnowledgeRepository(session)
    if not repo.delete_catalogue_item(business_id, catalogue_item_id):
        raise CatalogueItemNotFoundError(str(catalogue_item_id))