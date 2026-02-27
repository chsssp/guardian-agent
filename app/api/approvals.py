from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from typing import List
from uuid import UUID

from app.core.database import get_db
from app.models.db_models import ApprovalRequest, ActionStatus
from app.models.schemas import ApprovalDecision, ApprovalResponse
from app.services.guardian import guardian

router = APIRouter()


@router.get("/pending", response_model=List[ApprovalResponse])
async def list_pending_approvals(db: AsyncSession = Depends(get_db)):
    """List all pending approval requests."""
    result = await db.execute(
        select(ApprovalRequest)
        .where(ApprovalRequest.decision.is_(None))
        .order_by(desc(ApprovalRequest.created_at))
    )
    approvals = result.scalars().all()
    return [
        ApprovalResponse(
            id=a.id,
            action_id=a.action_id,
            reason=a.reason,
            expires_at=a.expires_at,
            decision=a.decision,
            created_at=a.created_at,
        )
        for a in approvals
    ]


@router.get("/{approval_id}", response_model=ApprovalResponse)
async def get_approval(approval_id: UUID, db: AsyncSession = Depends(get_db)):
    """Get approval request details."""
    result = await db.execute(
        select(ApprovalRequest).where(ApprovalRequest.id == approval_id)
    )
    approval = result.scalar_one_or_none()
    if not approval:
        raise HTTPException(status_code=404, detail="Approval request not found")

    return ApprovalResponse(
        id=approval.id,
        action_id=approval.action_id,
        reason=approval.reason,
        expires_at=approval.expires_at,
        decision=approval.decision,
        created_at=approval.created_at,
    )


@router.post("/{approval_id}/decide", response_model=ApprovalResponse)
async def decide_approval(
    approval_id: UUID,
    decision: ApprovalDecision,
    db: AsyncSession = Depends(get_db),
):
    """
    Approve or reject a pending action.
    
    - `decision`: "approve" or "reject"
    - `approved_by`: identifier of the approver
    - `note`: optional note
    """
    approval = await guardian.process_approval_decision(
        approval_id=approval_id,
        decision=decision.decision,
        approved_by=decision.approved_by,
        note=decision.note,
        db=db,
    )

    if not approval:
        raise HTTPException(status_code=404, detail="Approval request not found")

    return ApprovalResponse(
        id=approval.id,
        action_id=approval.action_id,
        reason=approval.reason,
        expires_at=approval.expires_at,
        decision=approval.decision,
        created_at=approval.created_at,
    )
