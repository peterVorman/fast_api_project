"""Configuration loading for the loan application service."""

import os
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class Settings(BaseModel):
    """Runtime settings used to wire infrastructure and business policy."""

    model_config = ConfigDict(frozen=True)

    app_name: str
    kafka_bootstrap_servers: str
    kafka_applications_topic: str
    database_url: str
    redis_url: str
    cache_ttl_seconds: int
    auto_approve_max_amount: Decimal


def load_settings() -> Settings:
    """Build service settings from environment variables."""
    return Settings(
        app_name=os.getenv("APP_NAME", "Loan Application Processing Service"),
        kafka_bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"),
        kafka_applications_topic=os.getenv("KAFKA_APPLICATIONS_TOPIC", "loan-applications"),
        database_url=os.getenv(
            "DATABASE_URL",
            "postgresql+asyncpg://loan:loan@localhost:5432/loan_applications",
        ),
        redis_url=os.getenv("REDIS_URL", "redis://localhost:6379/0"),
        cache_ttl_seconds=int(os.getenv("CACHE_TTL_SECONDS", "3600")),
        auto_approve_max_amount=Decimal(os.getenv("AUTO_APPROVE_MAX_AMOUNT", "10000")),
    )
