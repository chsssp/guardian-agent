from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # App
    APP_NAME: str = "Guardian Agent"
    DEBUG: bool = False

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://guardian:guardian@localhost:5432/guardian_db"

    # Redis
    REDIS_URL: str = "redis://localhost:6379"
    REDIS_STREAM_KEY: str = "agent_actions"
    REDIS_CONSUMER_GROUP: str = "guardian_supervisors"
    REDIS_CONSUMER_NAME: str = "supervisor_1"

    # OPENAI (LLM for risk scoring)
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"

    # Risk thresholds
    RISK_AUTO_BLOCK_THRESHOLD: float = 0.85
    RISK_APPROVAL_THRESHOLD: float = 0.50
    RISK_AUTO_ALLOW_THRESHOLD: float = 0.50

    # Approval timeout (seconds)
    APPROVAL_TIMEOUT_SECONDS: int = 300

    # Policy file path
    POLICY_FILE: str = "app/policies/default_policy.json"

    class Config:
        env_file = ".env"


settings = Settings()
