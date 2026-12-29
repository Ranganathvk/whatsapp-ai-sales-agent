"""Catalogue CSV upload orchestration: store file, parse, persist, audit."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.orm import Session

from pkg.db.ingest_job_repository import IngestJobRepository
from pkg.db.knowledge_repository import KnowledgeRepository
from pkg.db.workspace import MembershipRequiredError
from pkg.models.knowledge import ExtractionStatus, IngestJobStatus, ParseReport
from pkg.knowledge.staging import StageCatalogueResult, stage_catalogue_upload
from pkg.storage.local import StoredUpload, read_upload_bytes
from services.ingest.csv import parse_catalogue_csv


class IngestJobNotFoundError(LookupError):
    """No ``ingest_job`` row for the given id."""


class IngestJobNotClaimableError(RuntimeError):
    """Job is not ``pending`` (another worker or terminal state)."""


@dataclass(frozen=True, slots=True)
class UploadCatalogueResult:
    knowledge_item_id: uuid.UUID
    parse_report: ParseReport
    storage: StoredUpload


@dataclass(frozen=True, slots=True)
class ProcessIngestJobResult:
    knowledge_item_id: uuid.UUID
    job_id: uuid.UUID
    parse_report: ParseReport
    idempotent: bool = False


def _persist_catalogue_parse(
    repo: KnowledgeRepository,
    *,
    business_id: uuid.UUID,
    knowledge_item_id: uuid.UUID,
    actor_user_id: str,
    parsed,
) -> ParseReport:
    report = parsed.report
    if parsed.rows:
        repo.insert_catalogue_items(business_id, knowledge_item_id, parsed.rows)

    if report.rows_ok > 0:
        repo.append_event(
            business_id,
            knowledge_item_id,
            "parse_ok",
            actor_user_id,
            report.model_dump(mode="json"),
        )
        repo.set_extraction_status(
            business_id,
            knowledge_item_id,
            actor_user_id=actor_user_id,
            extraction_status=ExtractionStatus.OK.value,
        )
    else:
        reason = report.errors[0].message if report.errors else "no valid rows"
        repo.append_event(
            business_id,
            knowledge_item_id,
            "parse_failed",
            actor_user_id,
            report.model_dump(mode="json"),
        )
        repo.set_extraction_status(
            business_id,
            knowledge_item_id,
            actor_user_id=actor_user_id,
            extraction_status=ExtractionStatus.FAILED.value,
            failure_reason=reason,
        )
    return report


def process_ingest_job(
    session: Session,
    job_id: uuid.UUID,
    *,
    actor_user_id: str,
    upload_root: Path,
) -> ProcessIngestJobResult:
    """Claim pending job, parse staged CSV from ``storage_ref``, persist results."""
    job_repo = IngestJobRepository(session)
    job = job_repo.get(job_id)
    if job is None:
        raise IngestJobNotFoundError(str(job_id))

    item_id = job.knowledge_item_id
    business_id = job.business_id

    if job.status == IngestJobStatus.SUCCEEDED:
        file_bytes = read_upload_bytes(upload_root, job.storage_ref)
        report = parse_catalogue_csv(file_bytes).report
        return ProcessIngestJobResult(
            knowledge_item_id=item_id,
            job_id=job_id,
            parse_report=report,
            idempotent=True,
        )

    if not job_repo.try_claim(job_id):
        raise IngestJobNotClaimableError(str(job_id))

    repo = KnowledgeRepository(session)
    try:
        file_bytes = read_upload_bytes(upload_root, job.storage_ref)
        parsed = parse_catalogue_csv(file_bytes)
        report = _persist_catalogue_parse(
            repo,
            business_id=business_id,
            knowledge_item_id=item_id,
            actor_user_id=actor_user_id,
            parsed=parsed,
        )
        if report.rows_ok > 0:
            job_repo.mark_succeeded(job_id)
        else:
            job_repo.mark_failed(
                job_id,
                report.errors[0].message if report.errors else "no valid rows",
            )
    except Exception as exc:
        job_repo.mark_failed(job_id, str(exc))
        raise

    return ProcessIngestJobResult(
        knowledge_item_id=item_id,
        job_id=job_id,
        parse_report=report,
    )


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
    """Test helper: stage bytes then process the ingest job in one transaction."""
    staged = stage_catalogue_upload(
        session,
        business_id=business_id,
        actor_user_id=actor_user_id,
        original_name=original_name,
        file_bytes=file_bytes,
        language_tag=language_tag,
        upload_root=upload_root,
        max_upload_bytes=max_upload_bytes,
        verify_membership=verify_membership,
    )
    processed = process_ingest_job(
        session,
        staged.job_id,
        actor_user_id=actor_user_id,
        upload_root=upload_root,
    )
    return UploadCatalogueResult(
        knowledge_item_id=staged.knowledge_item_id,
        parse_report=processed.parse_report,
        storage=staged.storage,
    )


__all__ = [
    "IngestJobNotClaimableError",
    "IngestJobNotFoundError",
    "MembershipRequiredError",
    "ProcessIngestJobResult",
    "StageCatalogueResult",
    "UploadCatalogueResult",
    "process_ingest_job",
    "stage_catalogue_upload",
    "upload_catalogue_csv",
]