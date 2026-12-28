from __future__ import annotations

from fastapi import APIRouter, Depends

from pkg.http import get_actor_user_id
from pkg.models.knowledge import IngestTextBody, ItemStatus, KnowledgeItemResponse
from services.admin.deps import get_knowledge
from services.admin.knowledge.service import KnowledgeItemView, KnowledgeService


def _response(view: KnowledgeItemView) -> KnowledgeItemResponse:
    return KnowledgeItemResponse(
        id=view.id,
        business_id=view.business_id,
        kind=view.kind,
        title=view.title,
        language_tag=view.language_tag,
        status=view.status,
        extracted_text=view.extracted_text,
    )


def create_knowledge_router() -> APIRouter:
    router = APIRouter(prefix="/knowledge", tags=["knowledge"])

    @router.post(
        "/businesses/{business_id}/items/text",
        response_model=KnowledgeItemResponse,
    )
    def ingest_text(
        business_id: str,
        body: IngestTextBody,
        actor_user_id: str = Depends(get_actor_user_id),
        svc: KnowledgeService = Depends(get_knowledge),
    ) -> KnowledgeItemResponse:
        return _response(
            svc.ingest_text(
                actor_user_id=actor_user_id,
                business_id=business_id,
                title=body.title,
                kind=body.kind,
                language_tag=body.language_tag,
                text=body.text,
            )
        )

    @router.post("/items/{item_id}/mark-ready", response_model=KnowledgeItemResponse)
    def mark_ready(
        item_id: str,
        actor_user_id: str = Depends(get_actor_user_id),
        svc: KnowledgeService = Depends(get_knowledge),
    ) -> KnowledgeItemResponse:
        return _response(svc.mark_ready(actor_user_id=actor_user_id, item_id=item_id))

    @router.post("/items/{item_id}/withdraw", response_model=KnowledgeItemResponse)
    def withdraw(
        item_id: str,
        actor_user_id: str = Depends(get_actor_user_id),
        svc: KnowledgeService = Depends(get_knowledge),
    ) -> KnowledgeItemResponse:
        return _response(svc.withdraw(actor_user_id=actor_user_id, item_id=item_id))

    @router.get(
        "/businesses/{business_id}/items",
        response_model=list[KnowledgeItemResponse],
    )
    def list_items(
        business_id: str,
        status: ItemStatus | None = None,
        actor_user_id: str = Depends(get_actor_user_id),
        svc: KnowledgeService = Depends(get_knowledge),
    ) -> list[KnowledgeItemResponse]:
        return [
            _response(item)
            for item in svc.list_items(
                actor_user_id=actor_user_id,
                business_id=business_id,
                status=status,
            )
        ]

    return router
