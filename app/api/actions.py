from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from typing import List, Optional
from uuid import UUID

from app.core.database import get_db
from app.models.db_models import AgentAction, ActionStatus
from app.models.schemas import ActionSubmitRequest, ActionResponse
from app.services.guardian import guardian
from app.services.stream_publisher import publish_action_to_stream

router = APIRouter()


@router.post("/submit", response_model=ActionResponse)
async def submit_action(
    request: ActionSubmitRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Submit an agent action for real-time supervision.
    The guardian evaluates risk synchronously and returns a decision.
    """
    return await guardian.evaluate_action(request, db)


@router.post("/stream", status_code=202)
async def stream_action(request: ActionSubmitRequest):
    """
    Publish an agent action to the Redis stream for async processing.
    Returns immediately with the stream message ID.
    """
    msg_id = await publish_action_to_stream(
        agent_id=request.agent_id,
        action_type=request.action_type,
        action_payload=request.action_payload,
    )
    return {"message": "Action queued for evaluation", "stream_message_id": msg_id}


@router.get("/", response_model=List[ActionResponse])
async def list_actions(
    agent_id: Optional[str] = Query(None),
    status: Optional[ActionStatus] = Query(None),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
    db: AsyncSession = Depends(get_db),
):
    """List agent actions with optional filters."""
    query = select(AgentAction).order_by(desc(AgentAction.created_at)).limit(limit).offset(offset)

    if agent_id:
        query = query.where(AgentAction.agent_id == agent_id)
    if status:
        query = query.where(AgentAction.status == status)

    result = await db.execute(query)
    actions = result.scalars().all()

    return [
        ActionResponse(
            id=a.id,
            agent_id=a.agent_id,
            action_type=a.action_type,
            action_payload=a.action_payload,
            status=a.status,
            risk_score=a.risk_score,
            risk_level=a.risk_level,
            risk_reasons=a.risk_reasons,
            rewritten_payload=a.rewritten_payload,
            policy_violations=a.policy_violations,
            approval_required=a.status == ActionStatus.AWAITING_APPROVAL,
            message=f"Action status: {a.status.value}",
            created_at=a.created_at,
        )
        for a in actions
    ]


@router.get("/{action_id}", response_model=ActionResponse)
async def get_action(action_id: UUID, db: AsyncSession = Depends(get_db)):
    """Get a specific action by ID."""
    result = await db.execute(select(AgentAction).where(AgentAction.id == action_id))
    action = result.scalar_one_or_none()

    if not action:
        raise HTTPException(status_code=404, detail="Action not found")

    return ActionResponse(
        id=action.id,
        agent_id=action.agent_id,
        action_type=action.action_type,
        action_payload=action.action_payload,
        status=action.status,
        risk_score=action.risk_score,
        risk_level=action.risk_level,
        risk_reasons=action.risk_reasons,
        rewritten_payload=action.rewritten_payload,
        policy_violations=action.policy_violations,
        approval_required=action.status == ActionStatus.AWAITING_APPROVAL,
        message=f"Action status: {action.status.value}",
        created_at=action.created_at,
    )
