import logging
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.config import settings
from app.models.db_models import AgentAction, ApprovalRequest, AuditLog, ActionStatus, RiskLevel
from app.models.schemas import ActionSubmitRequest, ActionResponse, RiskAssessment
from app.services.policy_engine import policy_engine
from app.services.risk_scorer import llm_scorer

logger = logging.getLogger(__name__)


class GuardianSupervisor:
    """Main supervisor service that orchestrates risk evaluation and action decisions."""

    async def evaluate_action(
        self, request: ActionSubmitRequest, db: AsyncSession, stream_msg_id: Optional[str] = None
    ) -> ActionResponse:
        """Full evaluation pipeline for an incoming agent action."""

        # 1. Policy rule evaluation
        policy_score, violations, policy_reasons, policy_action = policy_engine.evaluate(
            request.action_type, request.action_payload
        )

        # 2. LLM risk scoring (blended with policy)
        final_score, all_reasons, safe_rewrite = await llm_scorer.score_risk(
            agent_id=request.agent_id,
            action_type=request.action_type,
            action_payload=request.action_payload,
            policy_violations=violations,
            policy_risk_score=policy_score,
        )

        risk_level = policy_engine.get_risk_level(final_score)

        # 3. Determine action decision
        status, message = self._decide_action(final_score, policy_action, risk_level)

        # 4. Persist to database
        action = AgentAction(
            agent_id=request.agent_id,
            action_type=request.action_type,
            action_payload=request.action_payload,
            status=status,
            risk_score=final_score,
            risk_level=risk_level,
            risk_reasons=all_reasons,
            rewritten_payload=safe_rewrite if status == ActionStatus.REWRITTEN else None,
            policy_violations=violations,
            stream_message_id=stream_msg_id,
        )
        db.add(action)
        await db.flush()

        # 5. Create approval request if needed
        approval_id = None
        if status == ActionStatus.AWAITING_APPROVAL:
            approval = ApprovalRequest(
                action_id=action.id,
                reason="; ".join(all_reasons[:3]) if all_reasons else "High risk action requires review",
                expires_at=datetime.now(timezone.utc) + timedelta(seconds=settings.APPROVAL_TIMEOUT_SECONDS),
            )
            db.add(approval)
            await db.flush()
            approval_id = approval.id

        # 6. Audit log
        audit = AuditLog(
            action_id=action.id,
            event_type=f"action_{status.value}",
            agent_id=request.agent_id,
            details={
                "risk_score": final_score,
                "risk_level": risk_level.value,
                "violations": violations,
                "policy_action": policy_action,
            },
        )
        db.add(audit)
        await db.commit()

        logger.info(
            f"Action {action.id} | Agent: {request.agent_id} | Type: {request.action_type} "
            f"| Risk: {final_score:.2f} ({risk_level.value}) | Status: {status.value}"
        )

        return ActionResponse(
            id=action.id,
            agent_id=action.agent_id,
            action_type=action.action_type,
            action_payload=action.action_payload,
            status=status,
            risk_score=final_score,
            risk_level=risk_level,
            risk_reasons=all_reasons,
            rewritten_payload=safe_rewrite if status == ActionStatus.REWRITTEN else None,
            policy_violations=violations,
            approval_required=status == ActionStatus.AWAITING_APPROVAL,
            approval_id=approval_id,
            message=message,
            created_at=action.created_at,
        )

    def _decide_action(
        self, risk_score: float, policy_action: Optional[str], risk_level: RiskLevel
    ):
        """Decide final action status based on risk score and policy."""
        
        # Policy override takes precedence for explicit block
        if policy_action == "block" or risk_score >= settings.RISK_AUTO_BLOCK_THRESHOLD:
            return ActionStatus.BLOCKED, "Action blocked due to high risk or policy violation"

        if policy_action == "require_approval" or risk_score >= settings.RISK_APPROVAL_THRESHOLD:
            return ActionStatus.AWAITING_APPROVAL, "Action requires supervisor approval"

        return ActionStatus.ALLOWED, "Action permitted - within acceptable risk threshold"

    async def process_approval_decision(
        self, approval_id: UUID, decision: str, approved_by: str, note: Optional[str], db: AsyncSession
    ):
        """Process an approval/rejection decision."""
        result = await db.execute(
            select(ApprovalRequest).where(ApprovalRequest.id == approval_id)
        )
        approval = result.scalar_one_or_none()
        if not approval:
            return None

        approval.decision = decision
        approval.approved_by = approved_by
        approval.decision_note = note
        approval.decided_at = datetime.now(timezone.utc)

        # Update action status
        action_result = await db.execute(
            select(AgentAction).where(AgentAction.id == approval.action_id)
        )
        action = action_result.scalar_one_or_none()
        if action:
            action.status = ActionStatus.APPROVED if decision == "approve" else ActionStatus.REJECTED

        # Audit log
        audit = AuditLog(
            action_id=approval.action_id,
            event_type=f"approval_{decision}d",
            agent_id=action.agent_id if action else None,
            details={"approved_by": approved_by, "note": note},
        )
        db.add(audit)
        await db.commit()
        return approval


guardian = GuardianSupervisor()
