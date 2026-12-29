"""Internal HTTP routes for ingest (process staged upload jobs)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from sqlalchemy.orm import Session

from pkg.db.ingest_job_repository import IngestJobRepository
from pkg.config import IngestHttpSettings
from pkg.ids import parse_uuid
from pkg.models.knowledge import ProcessIngestJobResponse
from services.ingest import deps
from services.ingest.service import (
    IngestJobNotClaimableError,
    IngestJobNotFoundError,
    process_ingest_job,
)

router = APIRouter(prefix="/internal", tags=["internal"])


@router.post(
    "/jobs/{job_id}/process",
    response_model=ProcessIngestJobResponse,
    dependencies=[deps.InternalAuthDep],
)
def process_job(
    job_id: str,
    session: Session = deps.SessionDep,
    settings: IngestHttpSettings = deps.SettingsDep,
) -> ProcessIngestJobResponse:
    try:
        job_uuid = parse_uuid(job_id, field="job_id")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    try:
        result = process_ingest_job(
            session,
            job_uuid,
            actor_user_id=deps.INTERNAL_JOB_ACTOR,
            upload_root=settings.upload_root,
        )
    except IngestJobNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Not found") from exc
    except IngestJobNotClaimableError as exc:
        raise HTTPException(status_code=409, detail="Job not claimable") from exc

    job = IngestJobRepository(session).get(job_uuid)
    assert job is not None
    return ProcessIngestJobResponse(
        job_id=str(result.job_id),
        knowledge_item_id=str(result.knowledge_item_id),
        status=job.status,
        idempotent=result.idempotent,
        parse_report=result.parse_report,
    )