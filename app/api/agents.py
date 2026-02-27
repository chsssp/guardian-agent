from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from uuid import UUID

from app.core.database import get_db
from app.models.db_models import RegisteredAgent
from app.models.schemas import AgentRegisterRequest, AgentResponse

router = APIRouter()


@router.post("/register", response_model=AgentResponse)
async def register_agent(request: AgentRegisterRequest, db: AsyncSession = Depends(get_db)):
    """Register a new agent with the guardian."""
    # Check if agent already exists
    existing = await db.execute(
        select(RegisteredAgent).where(RegisteredAgent.agent_id == request.agent_id)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail=f"Agent '{request.agent_id}' already registered")

    agent = RegisteredAgent(
        agent_id=request.agent_id,
        name=request.name,
        description=request.description,
        trust_level=request.trust_level,
        policy_overrides=request.policy_overrides,
    )
    db.add(agent)
    await db.commit()
    await db.refresh(agent)

    return AgentResponse(
        id=agent.id,
        agent_id=agent.agent_id,
        name=agent.name,
        description=agent.description,
        trust_level=agent.trust_level,
        is_active=agent.is_active,
        created_at=agent.created_at,
    )


@router.get("/", response_model=List[AgentResponse])
async def list_agents(db: AsyncSession = Depends(get_db)):
    """List all registered agents."""
    result = await db.execute(select(RegisteredAgent))
    agents = result.scalars().all()
    return [
        AgentResponse(
            id=a.id,
            agent_id=a.agent_id,
            name=a.name,
            description=a.description,
            trust_level=a.trust_level,
            is_active=a.is_active,
            created_at=a.created_at,
        )
        for a in agents
    ]


@router.delete("/{agent_id}")
async def deactivate_agent(agent_id: str, db: AsyncSession = Depends(get_db)):
    """Deactivate a registered agent."""
    result = await db.execute(
        select(RegisteredAgent).where(RegisteredAgent.agent_id == agent_id)
    )
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    agent.is_active = False
    await db.commit()
    return {"message": f"Agent '{agent_id}' deactivated"}
