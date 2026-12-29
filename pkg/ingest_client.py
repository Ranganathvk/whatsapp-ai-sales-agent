"""HTTP client for admin → ingest internal job processing."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from enum import StrEnum

import httpx2 as httpx

from pkg.http import INGEST_INTERNAL_TOKEN_HEADER

_DEFAULT_TIMEOUT = httpx.Timeout(30.0)


class IngestTriggerOutcome(StrEnum):
    OK = "ok"
    UNREACHABLE = "unreachable"
    HTTP_ERROR = "http_error"


@dataclass(frozen=True, slots=True)
class IngestTriggerResult:
    outcome: IngestTriggerOutcome
    status_code: int | None = None
    detail: str | None = None


def trigger_ingest_process_job(
    *,
    base_url: str,
    internal_token: str,
    job_id: uuid.UUID,
    client: httpx.Client,
    timeout: httpx.Timeout = _DEFAULT_TIMEOUT,
) -> IngestTriggerResult:
    """POST process endpoint; body is empty (file already on shared storage)."""
    url = f"{base_url.rstrip('/')}/internal/jobs/{job_id}/process"
    headers = {INGEST_INTERNAL_TOKEN_HEADER: internal_token}
    try:
        response = client.post(url, headers=headers, timeout=timeout)
    except (httpx.ConnectError, httpx.TimeoutException) as exc:
        return IngestTriggerResult(
            outcome=IngestTriggerOutcome.UNREACHABLE,
            detail=str(exc),
        )

    if response.is_success:
        return IngestTriggerResult(outcome=IngestTriggerOutcome.OK, status_code=response.status_code)

    detail = response.text[:500] if response.text else response.reason_phrase
    return IngestTriggerResult(
        outcome=IngestTriggerOutcome.HTTP_ERROR,
        status_code=response.status_code,
        detail=detail,
    )