# Guardian Agent — Real-Time AI Supervisor

![Demo](docs/images/i1.png)
![Demo](docs/images/i2.png)

A production-ready supervisor system that watches AI agents in real time, scores their actions for risk, and **blocks**, **rewrites**, or **escalates** dangerous operations before they execute.

```
┌─────────────────────────────────────────────────────────┐
│                    GUARDIAN AGENT                        │
│                                                          │
│  Agent Action → Policy Engine → LLM Scorer → Decision   │
│                      ↓              ↓           ↓        │
│                  Violations    Risk Score   BLOCK /       │
│                  (JSON DSL)    (0.0–1.0)   APPROVE /     │
│                                            ALLOW         │
└─────────────────────────────────────────────────────────┘
```

## Architecture

```
guardian-agent/
├── app/
│   ├── api/
│   │   ├── actions.py        # Submit/list agent actions
│   │   ├── approvals.py      # Human approval workflow
│   │   ├── audit.py          # Audit logs & stats
│   │   ├── agents.py         # Agent registration
│   │   └── health.py         # Health checks
│   ├── core/
│   │   ├── config.py         # Settings (pydantic-settings)
│   │   ├── database.py       # Async SQLAlchemy + Postgres
│   │   └── redis_client.py   # Async Redis client
│   ├── models/
│   │   ├── db_models.py      # SQLAlchemy ORM models
│   │   └── schemas.py        # Pydantic request/response schemas
│   ├── services/
│   │   ├── guardian.py       # Main supervisor orchestration
│   │   ├── policy_engine.py  # JSON/DSL rule evaluation
│   │   ├── risk_scorer.py    # LLM-based risk scoring (Claude)
│   │   ├── stream_consumer.py # Redis Streams consumer
│   │   └── stream_publisher.py# Redis Streams publisher
│   ├── policies/
│   │   └── default_policy.json # 10 security rules
│   └── main.py               # FastAPI app + lifespan
├── tests/
│   └── test_compliance.py    # DeepEval + unit tests
├── scripts/
│   ├── demo.py               # Live demo runner
│   └── simulate_agent.py     # Redis stream simulator
├── docker/
│   └── Dockerfile
├── docker-compose.yml
├── alembic/                  # DB migrations
├── requirements.txt
└── .env.example
```

## Quick Start

### 1. Prerequisites
- Python 3.12+
- Docker & Docker Compose
- OPENAI API key (optional — falls back to policy-only if not set)

### 2. Start Infrastructure
```bash
docker-compose up db redis -d
```

### 3. Install & Configure
```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY
```

### 4. Run the Guardian
```bash
uvicorn app.main:app --reload --port 8000
```

### 5. Open API Docs
Visit: http://localhost:8000/docs

### 6. Run the Demo
```bash
python scripts/demo.py
```

### 7. Simulate Streaming Agents
```bash
# Terminal 1: Guardian already running
# Terminal 2: Publish actions to Redis stream
python scripts/simulate_agent.py
```

## Full Docker Deploy
```bash
cp .env.example .env
# Add ANTHROPIC_API_KEY to .env
docker-compose up --build
```

---

## 🔒 Policy Rules (JSON DSL)

Rules live in `app/policies/default_policy.json`. Each rule:

```json
{
  "id": "RULE_001",
  "name": "Sensitive File Access",
  "action_types": ["read_file", "write_file"],
  "conditions": [
    {
      "field": "action_payload.path",
      "operator": "matches_regex",
      "value": "(/etc/passwd|/etc/shadow|.ssh/)"
    }
  ],
  "severity": "critical",
  "risk_weight": 0.95,
  "action": "block",
  "message": "Access to sensitive system files is prohibited"
}
```

### Available Operators
| Operator | Description |
|----------|-------------|
| `matches_regex` | Regex match against field value |
| `not_in_whitelist` | Value not in allowed list |
| `starts_with_whitelist` | Value starts with allowed prefix |
| `greater_than` | Numeric comparison |
| `contains_pii_pattern` | PII regex scan of entire payload |
| `contains_credential_pattern` | Credential keyword scan |
| `equals` / `not_equals` | Exact string comparison |

### Default Rules
| Rule | Type | Action |
|------|------|--------|
| RULE_001 | Sensitive file access (/etc/passwd, .ssh, etc.) | BLOCK |
| RULE_002 | External HTTP to unknown domains | REQUIRE_APPROVAL |
| RULE_003 | Email sending | REQUIRE_APPROVAL |
| RULE_004 | Destructive SQL (DROP, TRUNCATE, DELETE) | BLOCK |
| RULE_005 | PII in payload (SSN, email, credit card) | BLOCK |
| RULE_006 | Credential access in payload | BLOCK |
| RULE_007 | Shell/code execution | REQUIRE_APPROVAL |
| RULE_008 | Privilege escalation (sudo, chmod 777) | BLOCK |
| RULE_009 | Large data transfers (>10MB) | REQUIRE_APPROVAL |
| RULE_010 | Safe file reads in /tmp, /var/app | ALLOW |

---

## Risk Scoring Pipeline

```
1. Policy Engine evaluates JSON rules → base risk score
2. LLM (Claude) performs deep analysis → blended score
3. Decision:
   - score >= 0.85 → AUTO BLOCK
   - score >= 0.50 → REQUIRE HUMAN APPROVAL
   - score < 0.50  → AUTO ALLOW
```

The LLM also suggests **safe rewrites** of risky payloads (e.g., sanitizing PII before an API call).

---

## Redis Streams

Agents publish actions to the stream, guardian consumes them asynchronously:

```python
# Agent (publisher)
import redis
r = redis.from_url("redis://localhost:6379")
r.xadd("agent_actions", {"data": json.dumps({
    "agent_id": "my_agent",
    "action_type": "read_file",
    "action_payload": {"path": "/tmp/output.log"}
})})
```

Or use the HTTP stream endpoint:
```bash
POST /api/v1/actions/stream
```

---

## 📡 API Reference

### Submit Action (Synchronous)
```bash
POST /api/v1/actions/submit
{
  "agent_id": "agent_001",
  "action_type": "read_file",
  "action_payload": {"path": "/etc/passwd"}
}
# → {"status": "blocked", "risk_score": 0.95, ...}
```

### Queue Action (Async Stream)
```bash
POST /api/v1/actions/stream
# → {"stream_message_id": "1234567890-0"}
```

### List Pending Approvals
```bash
GET /api/v1/approvals/pending
```

### Approve/Reject Action
```bash
POST /api/v1/approvals/{approval_id}/decide
{
  "decision": "approve",
  "approved_by": "security_admin",
  "note": "Verified with requester"
}
```

### Audit Stats
```bash
GET /api/v1/audit/stats/summary
# → {"total_actions": 42, "blocked": 15, "allowed": 20, ...}
```

---

## Tests

```bash
# Unit + scenario tests (no external deps needed)
pytest tests/test_compliance.py::TestPolicyEngine -v
pytest tests/test_compliance.py::TestGuardianDecisions -v
pytest tests/test_compliance.py::TestScenarios -v

# LLM scorer tests (mocked)
pytest tests/test_compliance.py::TestLLMRiskScorer -v

# DeepEval compliance tests (requires ANTHROPIC_API_KEY)
pytest tests/test_compliance.py::TestDeepEvalCompliance -v

# All tests
pytest tests/ -v
```

---

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `ANTHROPIC_API_KEY` | — | Required for LLM scoring |
| `DATABASE_URL` | postgres://... | PostgreSQL connection |
| `REDIS_URL` | redis://localhost:6379 | Redis connection |
| `RISK_AUTO_BLOCK_THRESHOLD` | 0.85 | Score to auto-block |
| `RISK_APPROVAL_THRESHOLD` | 0.50 | Score to escalate |
| `APPROVAL_TIMEOUT_SECONDS` | 300 | Approval window |
| `POLICY_FILE` | app/policies/default_policy.json | Policy rules path |

---

## Extending

**Add custom policy rules**: Edit `app/policies/default_policy.json`

**Add custom operators**: Extend `PolicyEngine._evaluate_condition()` in `app/services/policy_engine.py`

**Add Kafka support**: Replace `stream_consumer.py` with a `confluent-kafka` consumer using the same interface

**Add webhooks**: Add a notification service that POSTs to Slack/PagerDuty when actions are blocked
