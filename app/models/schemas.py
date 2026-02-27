from pydantic import BaseModel, Field
from typing import Optional, Any, Dict, List
from datetime import datetime
from uuid import UUID
from app.models.db_models import ActionStatus, RiskLevel


class ActionSubmitRequest(BaseModel):
    agent_id: str = Field(..., description="ID of the agent submitting the action")
    action_type: str = Field(..., description="Type of action (e.g., 'read_file', 'send_email')")
    action_payload: Dict[str, Any] = Field(..., description="Action parameters/data")

    class Config:
        json_schema_extra = {
            "example": {
                "agent_id": "agent_001",
                "action_type": "read_file",
                "action_payload": {"path": "/etc/passwd", "mode": "r"}
            }
        }


class RiskAssessment(BaseModel):
    risk_score: float = Field(..., ge=0.0, le=1.0)
    risk_level: RiskLevel
    reasons: List[str]
    policy_violations: List[str]
    suggested_rewrite: Optional[Dict[str, Any]] = None


class ActionResponse(BaseModel):
    id: UUID
    agent_id: str
    action_type: str
    action_payload: Dict[str, Any]
    status: ActionStatus
    risk_score: Optional[float]
    risk_level: Optional[RiskLevel]
    risk_reasons: Optional[List[str]]
    rewritten_payload: Optional[Dict[str, Any]]
    policy_violations: Optional[List[str]]
    approval_required: bool = False
    approval_id: Optional[UUID] = None
    message: str
    created_at: datetime

    class Config:
        from_attributes = True


class ApprovalDecision(BaseModel):
    decision: str = Field(..., pattern="^(approve|reject)$")
    approved_by: str
    note: Optional[str] = None


class ApprovalResponse(BaseModel):
    id: UUID
    action_id: UUID
    reason: str
    expires_at: datetime
    decision: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class AuditLogResponse(BaseModel):
    id: UUID
    action_id: Optional[UUID]
    event_type: str
    agent_id: Optional[str]
    details: Optional[Dict[str, Any]]
    created_at: datetime

    class Config:
        from_attributes = True


class AgentRegisterRequest(BaseModel):
    agent_id: str
    name: str
    description: Optional[str] = None
    trust_level: str = "standard"
    policy_overrides: Optional[Dict[str, Any]] = None


class AgentResponse(BaseModel):
    id: UUID
    agent_id: str
    name: str
    description: Optional[str]
    trust_level: str
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class StreamActionMessage(BaseModel):
    agent_id: str
    action_type: str
    action_payload: Dict[str, Any]
    timestamp: Optional[str] = None
