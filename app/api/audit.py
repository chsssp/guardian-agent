from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func
from typing import List, Optional

from app.core.database import get_db
from app.models.db_models import AuditLog, AgentAction, ActionStatus
from app.models.schemas import AuditLogResponse

router = APIRouter()


@router.get("/", response_model=List[AuditLogResponse])
async def list_audit_logs(
    agent_id: Optional[str] = Query(None),
    event_type: Optional[str] = Query(None),
    limit: int = Query(100, le=500),
    offset: int = Query(0),
    db: AsyncSession = Depends(get_db),
):
    """List audit logs with optional filters."""
    query = select(AuditLog).order_by(desc(AuditLog.created_at)).limit(limit).offset(offset)

    if agent_id:
        query = query.where(AuditLog.agent_id == agent_id)
    if event_type:
        query = query.where(AuditLog.event_type == event_type)

    result = await db.execute(query)
    logs = result.scalars().all()

    return [
        AuditLogResponse(
            id=log.id,
            action_id=log.action_id,
            event_type=log.event_type,
            agent_id=log.agent_id,
            details=log.details,
            created_at=log.created_at,
        )
        for log in logs
    ]


@router.get("/stats/summary")
async def get_stats_summary(db: AsyncSession = Depends(get_db)):
    """Get summary statistics of supervised actions."""
    total = await db.execute(select(func.count(AgentAction.id)))
    blocked = await db.execute(
        select(func.count(AgentAction.id)).where(AgentAction.status == ActionStatus.BLOCKED)
    )
    allowed = await db.execute(
        select(func.count(AgentAction.id)).where(AgentAction.status == ActionStatus.ALLOWED)
    )
    pending_approval = await db.execute(
        select(func.count(AgentAction.id)).where(AgentAction.status == ActionStatus.AWAITING_APPROVAL)
    )
    avg_risk = await db.execute(select(func.avg(AgentAction.risk_score)))

    return {
        "total_actions": total.scalar(),
        "blocked": blocked.scalar(),
        "allowed": allowed.scalar(),
        "pending_approval": pending_approval.scalar(),
        "average_risk_score": round(float(avg_risk.scalar() or 0), 3),
    }
