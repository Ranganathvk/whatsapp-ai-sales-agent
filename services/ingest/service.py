"""Catalogue CSV upload orchestration: store file, parse, persist, audit."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.orm import Session

from pkg.db.knowledge_repository import KnowledgeRepository
from pkg.db.workspace import MembershipRequiredError, require_member
from pkg.models.knowledge import ExtractionStatus, ParseReport
from pkg.storage.local import StoredUpload, store_upload_bytes
from services.ingest.csv import parse_catalogue_csv


@dataclass(frozen=True, slots=True)
class UploadCatalogueResult:
    knowledge_item_id: uuid.UUID
    parse_report: ParseReport
    storage: StoredUpload


def upload_catalogue_csv(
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
) -> UploadCatalogueResult:
    """Create draft upload, save CSV, parse rows, persist catalogue facts and events."""
    if verify_membership:
        require_member(session, business_id, actor_user_id)

    upload_root.mkdir(parents=True, exist_ok=True)
    stored = store_upload_bytes(
        upload_root,
        original_name=original_name,
        data=file_bytes,
        max_bytes=max_upload_bytes,
    )

    parsed = parse_catalogue_csv(file_bytes)
    report = parsed.report
    repo = KnowledgeRepository(session)

    item_id = repo.create_catalogue_upload(
        business_id,
        actor_user_id=actor_user_id,
        title=stored.original_name,
        language_tag=language_tag,
        original_name=stored.original_name,
        content_hash=stored.content_hash,
        storage_ref=stored.storage_ref,
    )
    repo.append_event(
        business_id,
        item_id,
        "uploaded",
        actor_user_id,
        {"original_name": stored.original_name, "size_bytes": stored.size_bytes},
    )

    if parsed.rows:
        repo.insert_catalogue_items(business_id, item_id, parsed.rows)

    if report.rows_ok > 0:
        repo.append_event(
            business_id,
            item_id,
            "parse_ok",
            actor_user_id,
            report.model_dump(mode="json"),
        )
        repo.set_extraction_status(
            business_id,
            item_id,
            actor_user_id=actor_user_id,
            extraction_status=ExtractionStatus.OK.value,
        )
    else:
        reason = report.errors[0].message if report.errors else "no valid rows"
        repo.append_event(
            business_id,
            item_id,
            "parse_failed",
            actor_user_id,
            report.model_dump(mode="json"),
        )
        repo.set_extraction_status(
            business_id,
            item_id,
            actor_user_id=actor_user_id,
            extraction_status=ExtractionStatus.FAILED.value,
            failure_reason=reason,
        )

    return UploadCatalogueResult(
        knowledge_item_id=item_id,
        parse_report=report,
        storage=stored,
    )


__all__ = [
    "MembershipRequiredError",
    "UploadCatalogueResult",
    "upload_catalogue_csv",
]