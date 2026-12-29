"""Knowledge upload and read routes on admin."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, File, Form, Query, UploadFile
from sqlalchemy.orm import Session

from pkg.models.knowledge import (
    CatalogueItemsPage,
    CatalogueUploadAcceptedResponse,
    KnowledgeItemsPage,
    ParseReport,
)
from services.admin.deps import (
    ActorDep,
    IngestHttpClientDep,
    SessionDep,
    SessionFactoryDep,
    SettingsDep,
)
from services.admin.knowledge.service import (
    accept_catalogue_upload,
    delete_business_catalogue_item,
    get_item_parse_report,
    list_business_catalogue_items,
    list_business_knowledge_items,
    list_item_catalogue_items,
)

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.post(
    "/businesses/{business_id}/upload",
    status_code=202,
    response_model=CatalogueUploadAcceptedResponse,
)
async def upload_catalogue_csv(
    business_id: uuid.UUID,
    file: UploadFile = File(...),
    language_tag: str = Form(default="en"),
    actor_user_id: str = ActorDep,
    settings=SettingsDep,
    session_factory=SessionFactoryDep,
    http_client=IngestHttpClientDep,
) -> CatalogueUploadAcceptedResponse:
    file_bytes = await file.read()
    original_name = file.filename or "upload.csv"
    return accept_catalogue_upload(
        session_factory,
        settings,
        http_client,
        business_id=business_id,
        actor_user_id=actor_user_id,
        original_name=original_name,
        file_bytes=file_bytes,
        language_tag=language_tag.strip() or "en",
    )


@router.get("/items/{knowledge_item_id}/parse-report", response_model=ParseReport)
def read_parse_report(
    knowledge_item_id: uuid.UUID,
    session: Session = SessionDep,
    actor_user_id: str = ActorDep,
) -> ParseReport:
    return get_item_parse_report(session, knowledge_item_id, actor_user_id)


@router.get("/items/{knowledge_item_id}/catalogue-items", response_model=CatalogueItemsPage)
def read_catalogue_items(
    knowledge_item_id: uuid.UUID,
    session: Session = SessionDep,
    actor_user_id: str = ActorDep,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> CatalogueItemsPage:
    return list_item_catalogue_items(
        session,
        knowledge_item_id,
        actor_user_id,
        limit=limit,
        offset=offset,
    )


@router.delete(
    "/businesses/{business_id}/catalogue-items/{catalogue_item_id}",
    status_code=204,
)
def remove_business_catalogue_item(
    business_id: uuid.UUID,
    catalogue_item_id: uuid.UUID,
    session: Session = SessionDep,
    actor_user_id: str = ActorDep,
) -> None:
    delete_business_catalogue_item(
        session, business_id, catalogue_item_id, actor_user_id
    )


@router.get("/businesses/{business_id}/catalogue-items", response_model=CatalogueItemsPage)
def read_business_catalogue_items(
    business_id: uuid.UUID,
    session: Session = SessionDep,
    actor_user_id: str = ActorDep,
    knowledge_item_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> CatalogueItemsPage:
    return list_business_catalogue_items(
        session,
        business_id,
        actor_user_id,
        knowledge_item_id=knowledge_item_id,
        limit=limit,
        offset=offset,
    )


@router.get("/businesses/{business_id}/items", response_model=KnowledgeItemsPage)
def read_business_knowledge_items(
    business_id: uuid.UUID,
    session: Session = SessionDep,
    actor_user_id: str = ActorDep,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> KnowledgeItemsPage:
    return list_business_knowledge_items(
        session,
        business_id,
        actor_user_id,
        limit=limit,
        offset=offset,
    )