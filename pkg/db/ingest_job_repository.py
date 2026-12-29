"""Postgres persistence for ingest jobs (admin stage → ingest process)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from pkg.models.knowledge import IngestJobStatus

_INSERT_PENDING = text(
    """
    INSERT INTO ingest_job (
        id, business_id, knowledge_item_id, status, storage_ref
    ) VALUES (
        :id, :business_id, :knowledge_item_id, 'pending', :storage_ref
    )
    """
)

_GET_JOB = text(
    """
    SELECT
        id, business_id, knowledge_item_id, status, storage_ref,
        attempt_count, last_error, created_at, updated_at
    FROM ingest_job
    WHERE id = :job_id
    """
)

_CLAIM_JOB = text(
    """
    UPDATE ingest_job
    SET status = 'processing',
        attempt_count = attempt_count + 1,
        updated_at = now()
    WHERE id = :job_id AND status = 'pending'
    RETURNING id
    """
)

_MARK_SUCCEEDED = text(
    """
    UPDATE ingest_job
    SET status = 'succeeded',
        last_error = NULL,
        updated_at = now()
    WHERE id = :job_id AND status IN ('processing', 'succeeded')
    RETURNING id
    """
)

_MARK_FAILED = text(
    """
    UPDATE ingest_job
    SET status = 'failed',
        last_error = :last_error,
        updated_at = now()
    WHERE id = :job_id AND status IN ('processing', 'failed')
    RETURNING id
    """
)

_MARK_FAILED_FROM_PENDING = text(
    """
    UPDATE ingest_job
    SET status = 'failed',
        last_error = :last_error,
        updated_at = now()
    WHERE id = :job_id AND status = 'pending'
    RETURNING id
    """
)


@dataclass(frozen=True, slots=True)
class IngestJobRecord:
    id: uuid.UUID
    business_id: uuid.UUID
    knowledge_item_id: uuid.UUID
    status: IngestJobStatus
    storage_ref: str
    attempt_count: int
    last_error: str | None
    created_at: datetime
    updated_at: datetime


class IngestJobRepository:
    """Claim and finalize ingest jobs created at upload stage."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def insert_pending(
        self,
        business_id: uuid.UUID,
        knowledge_item_id: uuid.UUID,
        storage_ref: str,
        *,
        job_id: uuid.UUID | None = None,
    ) -> uuid.UUID:
        new_id = job_id or uuid.uuid4()
        self._session.execute(
            _INSERT_PENDING,
            {
                "id": new_id,
                "business_id": business_id,
                "knowledge_item_id": knowledge_item_id,
                "storage_ref": storage_ref,
            },
        )
        return new_id

    def get(self, job_id: uuid.UUID) -> IngestJobRecord | None:
        row = self._session.execute(_GET_JOB, {"job_id": job_id}).mappings().first()
        if row is None:
            return None
        return IngestJobRecord(
            id=row["id"],
            business_id=row["business_id"],
            knowledge_item_id=row["knowledge_item_id"],
            status=IngestJobStatus(row["status"]),
            storage_ref=row["storage_ref"],
            attempt_count=int(row["attempt_count"]),
            last_error=row["last_error"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def try_claim(self, job_id: uuid.UUID) -> bool:
        """``pending`` → ``processing``; bumps ``attempt_count``. Safe to retry."""
        claimed = self._session.scalar(_CLAIM_JOB, {"job_id": job_id})
        return claimed is not None

    def mark_succeeded(self, job_id: uuid.UUID) -> bool:
        """Finish job; no-op if already ``succeeded``."""
        updated = self._session.scalar(_MARK_SUCCEEDED, {"job_id": job_id})
        return updated is not None

    def mark_failed(self, job_id: uuid.UUID, last_error: str) -> bool:
        """Record failure from ``processing``; idempotent if already ``failed``."""
        updated = self._session.scalar(
            _MARK_FAILED,
            {"job_id": job_id, "last_error": last_error},
        )
        return updated is not None

    def mark_failed_from_pending(self, job_id: uuid.UUID, last_error: str) -> bool:
        """Admin trigger rejected before ingest claimed the job."""
        updated = self._session.scalar(
            _MARK_FAILED_FROM_PENDING,
            {"job_id": job_id, "last_error": last_error},
        )
        return updated is not None