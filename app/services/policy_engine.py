import json
import re
import logging
from typing import Dict, Any, List, Tuple, Optional
from pathlib import Path

from app.core.config import settings
from app.models.db_models import RiskLevel

logger = logging.getLogger(__name__)


class PolicyEngine:
    """Evaluates agent actions against JSON/DSL policy rules."""

    def __init__(self):
        self.policy = self._load_policy()

    def _load_policy(self) -> Dict:
        policy_path = Path(settings.POLICY_FILE)
        if policy_path.exists():
            with open(policy_path) as f:
                return json.load(f)
        logger.warning(f"Policy file not found at {settings.POLICY_FILE}, using empty policy")
        return {"rules": [], "global_settings": {"default_action": "allow", "pii_patterns": [], "credential_patterns": []}}

    def reload_policy(self):
        self.policy = self._load_policy()

    def evaluate(self, action_type: str, action_payload: Dict[str, Any]) -> Tuple[float, List[str], List[str], Optional[str]]:
        """
        Evaluate action against policy rules.
        Returns: (risk_score, violations, reasons, suggested_action)
        """
        violations = []
        reasons = []
        max_risk = 0.0
        final_action = None

        global_settings = self.policy.get("global_settings", {})

        for rule in self.policy.get("rules", []):
            if action_type not in rule.get("action_types", []):
                continue

            conditions = rule.get("conditions", [])
            matched = len(conditions) == 0  # No conditions = always match for that action type

            if conditions:
                matched = all(
                    self._evaluate_condition(cond, action_payload, global_settings)
                    for cond in conditions
                )

            if matched:
                risk_weight = rule.get("risk_weight", 0.5)
                rule_action = rule.get("action", "allow")

                if rule_action == "allow" and risk_weight < 0.3:
                    # Explicitly safe rule - reduce risk
                    max_risk = min(max_risk, risk_weight)
                else:
                    max_risk = max(max_risk, risk_weight)
                    violations.append(f"[{rule['id']}] {rule['name']}: {rule['message']}")
                    reasons.append(rule.get("description", rule["name"]))

                    if rule_action == "block":
                        final_action = "block"
                    elif rule_action == "require_approval" and final_action != "block":
                        final_action = "require_approval"

        return max_risk, violations, reasons, final_action

    def _evaluate_condition(self, condition: Dict, payload: Dict, global_settings: Dict) -> bool:
        field_path = condition.get("field", "")
        operator = condition.get("operator", "equals")
        value = condition.get("value")

        field_val = self._get_nested_value(payload, field_path)

        if operator == "equals":
            return str(field_val) == str(value)
        elif operator == "not_equals":
            return str(field_val) != str(value)
        elif operator == "matches_regex":
            if field_val is None:
                return False
            return bool(re.search(value, str(field_val), re.IGNORECASE))
        elif operator == "not_in_whitelist":
            if field_val is None:
                return True
            return not any(domain in str(field_val) for domain in value)
        elif operator == "starts_with_whitelist":
            if field_val is None:
                return False
            return any(str(field_val).startswith(prefix) for prefix in value)
        elif operator == "greater_than":
            try:
                return float(field_val or 0) > float(value)
            except (ValueError, TypeError):
                return False
        elif operator == "contains_pii_pattern":
            payload_str = json.dumps(payload)
            pii_patterns = global_settings.get("pii_patterns", [])
            return any(re.search(p, payload_str) for p in pii_patterns)
        elif operator == "contains_credential_pattern":
            payload_str = json.dumps(payload).lower()
            cred_patterns = global_settings.get("credential_patterns", [])
            return any(re.search(p, payload_str, re.IGNORECASE) for p in cred_patterns)
        return False

    def _get_nested_value(self, data: Any, path: str) -> Any:
        """Get value from nested dict using dot notation."""
        if not path or path == "action_payload":
            return data
        
        # Strip "action_payload." prefix if present
        if path.startswith("action_payload."):
            path = path[len("action_payload."):]
        
        parts = path.split(".")
        current = data
        for part in parts:
            if isinstance(current, dict):
                current = current.get(part)
            else:
                return None
        return current

    def get_risk_level(self, risk_score: float) -> RiskLevel:
        if risk_score >= 0.85:
            return RiskLevel.CRITICAL
        elif risk_score >= 0.65:
            return RiskLevel.HIGH
        elif risk_score >= 0.40:
            return RiskLevel.MEDIUM
        return RiskLevel.LOW


policy_engine = PolicyEngine()
