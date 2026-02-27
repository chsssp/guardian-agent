from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging

from app.api import actions, approvals, audit, health, agents
from app.core.config import settings
from app.core.database import engine, Base
from app.services.stream_consumer import StreamConsumer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

stream_consumer: StreamConsumer = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global stream_consumer
    logger.info("Starting Guardian Agent...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    stream_consumer = StreamConsumer()
    await stream_consumer.start()
    yield
    await stream_consumer.stop()
    logger.info("Guardian Agent stopped.")


app = FastAPI(
    title="Guardian Agent - Supervisor API",
    description="Real-time agent supervisor that watches, scores, and blocks risky actions",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/health", tags=["health"])
app.include_router(actions.router, prefix="/api/v1/actions", tags=["actions"])
app.include_router(approvals.router, prefix="/api/v1/approvals", tags=["approvals"])
app.include_router(audit.router, prefix="/api/v1/audit", tags=["audit"])
app.include_router(agents.router, prefix="/api/v1/agents", tags=["agents"])
