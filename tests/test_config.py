from decimal import Decimal

from app.config import load_settings


def test_load_settings_uses_defaults(monkeypatch) -> None:
    monkeypatch.delenv("APP_NAME", raising=False)
    monkeypatch.delenv("KAFKA_BOOTSTRAP_SERVERS", raising=False)
    monkeypatch.delenv("KAFKA_APPLICATIONS_TOPIC", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("REDIS_URL", raising=False)
    monkeypatch.delenv("CACHE_TTL_SECONDS", raising=False)
    monkeypatch.delenv("AUTO_APPROVE_MAX_AMOUNT", raising=False)

    settings = load_settings()

    assert settings.app_name == "Loan Application Processing Service"
    assert settings.kafka_bootstrap_servers == "localhost:9092"
    assert settings.kafka_applications_topic == "loan-applications"
    assert settings.redis_url == "redis://localhost:6379/0"
    assert settings.cache_ttl_seconds == 3600
    assert settings.auto_approve_max_amount == Decimal("10000")


def test_load_settings_uses_environment_values(monkeypatch) -> None:
    environment = {
        "APP_NAME": "Loans",
        "KAFKA_BOOTSTRAP_SERVERS": "kafka:19092",
        "KAFKA_APPLICATIONS_TOPIC": "applications",
        "DATABASE_URL": "postgresql+asyncpg://test:test@postgres/test",
        "REDIS_URL": "redis://redis:6379/1",
        "CACHE_TTL_SECONDS": "120",
        "AUTO_APPROVE_MAX_AMOUNT": "5000.50",
    }
    for name, value in environment.items():
        monkeypatch.setenv(name, value)

    settings = load_settings()

    assert settings.app_name == "Loans"
    assert settings.kafka_bootstrap_servers == "kafka:19092"
    assert settings.kafka_applications_topic == "applications"
    assert settings.database_url == "postgresql+asyncpg://test:test@postgres/test"
    assert settings.redis_url == "redis://redis:6379/1"
    assert settings.cache_ttl_seconds == 120
    assert settings.auto_approve_max_amount == Decimal("5000.50")
