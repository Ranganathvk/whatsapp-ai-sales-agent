from __future__ import annotations

from fastapi import APIRouter, Depends

from pkg.http import get_actor_user_id
from pkg.models.workspace import AddMemberBody, BusinessResponse, CreateBusinessBody
from services.admin.deps import get_workspace
from services.admin.workspace.service import BusinessView, WorkspaceService


def _response(view: BusinessView) -> BusinessResponse:
    return BusinessResponse(
        id=view.id,
        name=view.name,
        timezone=view.timezone,
        assistant_state=view.assistant_state,
        monthly_reply_cap=view.monthly_reply_cap,
        fallback_language=view.fallback_language,
        has_ready_knowledge=view.has_ready_knowledge,
        owner_test_passed=view.owner_test_passed,
        extra_escalation_topics=view.extra_escalation_topics,
    )


def create_workspace_router() -> APIRouter:
    router = APIRouter(prefix="/workspace", tags=["workspace"])

    @router.post("/businesses", response_model=BusinessResponse)
    def create_business(
        body: CreateBusinessBody,
        actor_user_id: str = Depends(get_actor_user_id),
        svc: WorkspaceService = Depends(get_workspace),
    ) -> BusinessResponse:
        return _response(
            svc.create_business(
                actor_user_id=actor_user_id,
                name=body.name,
                timezone=body.timezone,
            )
        )

    @router.get("/businesses/{business_id}", response_model=BusinessResponse)
    def get_business(
        business_id: str,
        actor_user_id: str = Depends(get_actor_user_id),
        svc: WorkspaceService = Depends(get_workspace),
    ) -> BusinessResponse:
        return _response(
            svc.get_business(business_id=business_id, actor_user_id=actor_user_id)
        )

    @router.post("/businesses/{business_id}/members")
    def add_member(
        business_id: str,
        body: AddMemberBody,
        actor_user_id: str = Depends(get_actor_user_id),
        svc: WorkspaceService = Depends(get_workspace),
    ) -> dict[str, str]:
        svc.add_member(
            actor_user_id=actor_user_id,
            business_id=business_id,
            member_user_id=body.user_id,
            role=body.role,
        )
        return {"status": "ok"}

    return router
