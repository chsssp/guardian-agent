from sqlalchemy import Column, String, Float, DateTime, Text, JSON, Enum, ForeignKey, Boolean
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid
import enum

from app.core.database import Base


class ActionStatus(str, enum.Enum):
    PENDING = "pending"
    ALLOWED = "allowed"
    BLOCKED = "blocked"
    REWRITTEN = "rewritten"
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    REJECTED = "rejected"


class RiskLevel(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AgentAction(Base):
    __tablename__ = "agent_actions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_id = Column(String(255), nullable=False, index=True)
    action_type = Column(String(100), nullable=False)
    action_payload = Column(JSON, nullable=False)
    status = Column(Enum(ActionStatus), default=ActionStatus.PENDING, nullable=False)
    risk_score = Column(Float, nullable=True)
    risk_level = Column(Enum(RiskLevel), nullable=True)
    risk_reasons = Column(JSON, nullable=True)
    rewritten_payload = Column(JSON, nullable=True)
    policy_violations = Column(JSON, nullable=True)
    stream_message_id = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    approval = relationship("ApprovalRequest", back_populates="action", uselist=False)
    audit_logs = relationship("AuditLog", back_populates="action")


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    action_id = Column(UUID(as_uuid=True), ForeignKey("agent_actions.id"), nullable=False)
    reason = Column(Text, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    approved_by = Column(String(255), nullable=True)
    decision = Column(String(50), nullable=True)
    decision_note = Column(Text, nullable=True)
    decided_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    action = relationship("AgentAction", back_populates="approval")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    action_id = Column(UUID(as_uuid=True), ForeignKey("agent_actions.id"), nullable=True)
    event_type = Column(String(100), nullable=False)
    agent_id = Column(String(255), nullable=True)
    details = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    action = relationship("AgentAction", back_populates="audit_logs")


class RegisteredAgent(Base):
    __tablename__ = "registered_agents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_id = Column(String(255), unique=True, nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    trust_level = Column(String(50), default="standard")
    is_active = Column(Boolean, default=True)
    policy_overrides = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
