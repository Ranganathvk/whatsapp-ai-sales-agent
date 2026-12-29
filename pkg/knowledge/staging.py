"""Shared catalogue CSV staging (admin store + ingest process)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.orm import Session

from pkg.db.ingest_job_repository import IngestJobRepository
from pkg.db.knowledge_repository import KnowledgeRepository
from pkg.db.workspace import require_member
from pkg.storage.local import StoredUpload, store_upload_bytes


@dataclass(frozen=True, slots=True)
class StageCatalogueResult:
    knowledge_item_id: uuid.UUID
    job_id: uuid.UUID
    storage: StoredUpload


def stage_catalogue_upload(
    session: Session,
    *,
    business_id: uuid.UUID,
    actor_user_id: str,
    original_name: str,
    file_bytes: bytes,
    language_tag: str,
    upload_root: Path,
    max_upload_bytes: int,
    verify_membership: bool = True,
) -> StageCatalogueResult:
    """Store CSV, create draft item + source + pending ingest job (no parse)."""
    if verify_membership:
        require_member(session, business_id, actor_user_id)

    upload_root.mkdir(parents=True, exist_ok=True)
    stored = store_upload_bytes(
        upload_root,
        original_name=original_name,
        data=file_bytes,
        max_bytes=max_upload_bytes,
    )

    repo = KnowledgeRepository(session)
    job_repo = IngestJobRepository(session)
    item_id = repo.create_catalogue_upload(
        business_id,
        actor_user_id=actor_user_id,
        title=stored.original_name,
        language_tag=language_tag,
        original_name=stored.original_name,
        content_hash=stored.content_hash,
        storage_ref=stored.storage_ref,
    )
    job_id = job_repo.insert_pending(business_id, item_id, stored.storage_ref)

    repo.append_event(
        business_id,
        item_id,
        "uploaded",
        actor_user_id,
        {"original_name": stored.original_name, "size_bytes": stored.size_bytes},
    )

    return StageCatalogueResult(
        knowledge_item_id=item_id,
        job_id=job_id,
        storage=stored,
    )