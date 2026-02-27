import asyncio
import json
import logging
from datetime import datetime
from typing import Dict

import redis.asyncio as redis

from app.core.config import settings
from app.core.redis_client import get_redis
from app.core.database import AsyncSessionLocal
from app.models.schemas import ActionSubmitRequest
from app.services.guardian import guardian

logger = logging.getLogger(__name__)


class StreamConsumer:
    """Consumes agent actions from Redis Streams in real-time."""

    def __init__(self):
        self.running = False
        self.task: asyncio.Task = None

    async def start(self):
        self.running = True
        self.task = asyncio.create_task(self._consume_loop())
        logger.info(f"Stream consumer started on '{settings.REDIS_STREAM_KEY}'")

    async def stop(self):
        self.running = False
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
        logger.info("Stream consumer stopped")

    async def _consume_loop(self):
        """Main consumption loop with Redis Streams XREADGROUP."""
        r = await get_redis()

        # Create stream and consumer group if not exists
        try:
            await r.xgroup_create(
                settings.REDIS_STREAM_KEY,
                settings.REDIS_CONSUMER_GROUP,
                id="0",
                mkstream=True,
            )
            logger.info(f"Created consumer group '{settings.REDIS_CONSUMER_GROUP}'")
        except redis.ResponseError as e:
            if "BUSYGROUP" not in str(e):
                logger.error(f"Failed to create consumer group: {e}")

        while self.running:
            try:
                messages = await r.xreadgroup(
                    groupname=settings.REDIS_CONSUMER_GROUP,
                    consumername=settings.REDIS_CONSUMER_NAME,
                    streams={settings.REDIS_STREAM_KEY: ">"},
                    count=10,
                    block=1000,
                )

                if messages:
                    for stream_name, entries in messages:
                        for msg_id, msg_data in entries:
                            await self._process_message(r, msg_id, msg_data)

            except redis.ConnectionError as e:
                logger.error(f"Redis connection error: {e}. Retrying in 5s...")
                await asyncio.sleep(5)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Unexpected error in consume loop: {e}")
                await asyncio.sleep(1)

    async def _process_message(self, r: redis.Redis, msg_id: str, msg_data: Dict):
        """Process a single stream message."""
        try:
            payload = json.loads(msg_data.get("data", "{}"))

            request = ActionSubmitRequest(
                agent_id=payload.get("agent_id", "unknown"),
                action_type=payload.get("action_type", "unknown"),
                action_payload=payload.get("action_payload", {}),
            )

            async with AsyncSessionLocal() as db:
                result = await guardian.evaluate_action(request, db, stream_msg_id=msg_id)
                logger.info(f"Stream action processed: {result.id} -> {result.status}")

            # Acknowledge message
            await r.xack(settings.REDIS_STREAM_KEY, settings.REDIS_CONSUMER_GROUP, msg_id)

        except Exception as e:
            logger.error(f"Failed to process stream message {msg_id}: {e}")
            # Don't ack - will be reprocessed



