import json
import logging
from typing import Dict, Any, Optional

from app.core.config import settings
from app.core.redis_client import get_redis

logger = logging.getLogger(__name__)


async def publish_action_to_stream(
    agent_id: str,
    action_type: str,
    action_payload: Dict[str, Any],
    metadata: Optional[Dict] = None,
) -> str:
    """Publish an agent action to the Redis stream."""
    r = await get_redis()

    message = {
        "data": json.dumps({
            "agent_id": agent_id,
            "action_type": action_type,
            "action_payload": action_payload,
            "metadata": metadata or {},
        })
    }

    msg_id = await r.xadd(settings.REDIS_STREAM_KEY, message)
    logger.info(f"Published action to stream: {msg_id}")
    return msg_id
