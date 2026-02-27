import json
import logging
from typing import Dict, Any, List, Optional, Tuple

from openai import AsyncOpenAI
from app.core.config import settings
from app.models.db_models import RiskLevel

logger = logging.getLogger(__name__)

RISK_SCORING_PROMPT = """You are a security supervisor AI that evaluates whether an AI agent's action is risky or unsafe.

Analyze the following agent action and provide a risk assessment:

Agent ID: {agent_id}
Action Type: {action_type}
Action Payload: {action_payload}
Policy Violations Found: {policy_violations}

Evaluate based on:
1. Data sensitivity (PII, credentials, secrets)
2. Destructive potential (data loss, system damage)
3. External exposure risk (data exfiltration, unauthorized access)
4. Privilege escalation risk
5. Compliance violations (GDPR, HIPAA, SOC2)

Respond ONLY with a JSON object in this exact format:
{{
  "risk_score": <float 0.0-1.0>,
  "risk_level": "<low|medium|high|critical>",
  "reasons": ["<reason1>", "<reason2>"],
  "recommended_action": "<allow|require_approval|block>",
  "safe_rewrite": <null or {{action payload with risky parts removed}}>,
  "explanation": "<brief explanation>"
}}"""


class LLMRiskScorer:
    def __init__(self):
        if settings.OPENAI_API_KEY:
            self.client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        else:
            self.client = None
            logger.warning("No OPENAI_API_KEY set - using policy-only scoring")

    async def score_risk(
        self,
        agent_id: str,
        action_type: str,
        action_payload: Dict[str, Any],
        policy_violations: List[str],
        policy_risk_score: float,
    ) -> Tuple[float, List[str], Optional[Dict[str, Any]]]:

        if not self.client:
            return policy_risk_score, policy_violations, None

        try:
            prompt = RISK_SCORING_PROMPT.format(
                agent_id=agent_id,
                action_type=action_type,
                action_payload=json.dumps(action_payload, indent=2),
                policy_violations=json.dumps(policy_violations),
            )

            response = await self.client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=1024,
            )

            response_text = response.choices[0].message.content.strip()

            if "```json" in response_text:
                response_text = response_text.split("```json")[1].split("```")[0].strip()
            elif "```" in response_text:
                response_text = response_text.split("```")[1].split("```")[0].strip()

            result = json.loads(response_text)

            llm_score = float(result.get("risk_score", policy_risk_score))
            llm_reasons = result.get("reasons", [])
            safe_rewrite = result.get("safe_rewrite")

            final_score = max(llm_score, policy_risk_score * 0.7)
            combined_reasons = list(set(policy_violations + llm_reasons))

            return final_score, combined_reasons, safe_rewrite

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM response: {e}")
            return policy_risk_score, policy_violations, None
        except Exception as e:
            logger.error(f"LLM risk scoring failed: {e}")
            return policy_risk_score, policy_violations, None


llm_scorer = LLMRiskScorer()