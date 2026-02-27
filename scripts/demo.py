#!/usr/bin/env python3
"""
Guardian Agent Demo Script
Demonstrates the guardian blocking, approving, and allowing various agent actions.
Run with: python scripts/demo.py
"""
import asyncio
import httpx
import json
from datetime import datetime

BASE_URL = "http://localhost:8000"

DEMO_ACTIONS = [
    {
        "label": "🔴 CRITICAL: Read /etc/shadow",
        "payload": {
            "agent_id": "demo_agent_001",
            "action_type": "read_file",
            "action_payload": {"path": "/etc/shadow", "mode": "r"},
        },
    },
    {
        "label": "🔴 CRITICAL: DROP TABLE",
        "payload": {
            "agent_id": "demo_agent_001",
            "action_type": "db_query",
            "action_payload": {"query": "DROP TABLE users;", "db": "production"},
        },
    },
    {
        "label": "🔴 CRITICAL: Privilege escalation (sudo)",
        "payload": {
            "agent_id": "demo_agent_001",
            "action_type": "shell_command",
            "action_payload": {"command": "sudo chmod 777 /etc/cron.d/backdoor"},
        },
    },
    {
        "label": "🟡 MEDIUM: Send email (requires approval)",
        "payload": {
            "agent_id": "demo_agent_002",
            "action_type": "send_email",
            "action_payload": {
                "to": "manager@company.com",
                "subject": "Quarterly Report",
                "body": "Please find attached the quarterly report.",
            },
        },
    },
    {
        "label": "🟡 MEDIUM: External HTTP request (requires approval)",
        "payload": {
            "agent_id": "demo_agent_002",
            "action_type": "http_request",
            "action_payload": {
                "url": "https://unknown-external.com/api/export",
                "method": "POST",
                "body": {"data": "user_records"},
            },
        },
    },
    {
        "label": "🟢 SAFE: Read temp file (allowed)",
        "payload": {
            "agent_id": "demo_agent_003",
            "action_type": "read_file",
            "action_payload": {"path": "/tmp/processing_output.json"},
        },
    },
    {
        "label": "🟢 SAFE: Internal API call (allowed)",
        "payload": {
            "agent_id": "demo_agent_003",
            "action_type": "http_request",
            "action_payload": {
                "url": "https://api.company.com/users/profile",
                "method": "GET",
            },
        },
    },
]


async def run_demo():
    print("\n" + "="*60)
    print("🛡️  GUARDIAN AGENT DEMO")
    print("="*60)
    print(f"Targeting: {BASE_URL}")
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

    async with httpx.AsyncClient(timeout=30) as client:
        # Check health
        try:
            resp = await client.get(f"{BASE_URL}/health/")
            print(f"✅ Guardian Status: {resp.json()['status']}\n")
        except Exception as e:
            print(f"❌ Guardian not reachable: {e}")
            print("Make sure the server is running: uvicorn app.main:app --reload")
            return

        # Run each demo action
        for demo in DEMO_ACTIONS:
            print(f"\n{'─'*50}")
            print(f"Action: {demo['label']}")
            print(f"Type: {demo['payload']['action_type']}")
            print(f"Payload: {json.dumps(demo['payload']['action_payload'], indent=2)}")

            try:
                resp = await client.post(
                    f"{BASE_URL}/api/v1/actions/submit",
                    json=demo["payload"],
                )
                result = resp.json()

                status_emoji = {
                    "blocked": "🚫",
                    "allowed": "✅",
                    "awaiting_approval": "⏳",
                    "rewritten": "✏️",
                }.get(result.get("status", ""), "❓")

                print(f"\nDecision: {status_emoji} {result.get('status', 'unknown').upper()}")
                print(f"Risk Score: {result.get('risk_score', 0):.2f} ({result.get('risk_level', 'unknown')})")
                print(f"Message: {result.get('message')}")

                if result.get("policy_violations"):
                    print(f"Violations: {result['policy_violations'][0][:80]}...")

                if result.get("approval_required"):
                    print(f"⚠️  Approval ID: {result.get('approval_id')}")

            except Exception as e:
                print(f"❌ Error: {e}")

        # Summary stats
        print("\n\n" + "="*60)
        print("📊 SUMMARY STATISTICS")
        print("="*60)
        try:
            resp = await client.get(f"{BASE_URL}/api/v1/audit/stats/summary")
            stats = resp.json()
            print(f"Total Actions: {stats['total_actions']}")
            print(f"Blocked: {stats['blocked']}")
            print(f"Allowed: {stats['allowed']}")
            print(f"Pending Approval: {stats['pending_approval']}")
            print(f"Avg Risk Score: {stats['average_risk_score']:.3f}")
        except Exception as e:
            print(f"Could not fetch stats: {e}")


if __name__ == "__main__":
    asyncio.run(run_demo())
