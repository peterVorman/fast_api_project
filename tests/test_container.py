from decimal import Decimal

from app.config import Settings
from app.infrastructure.container import ApplicationContainer


class FakeRepository:
    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        self.started = False
        self.stopped = False

    async def start(self) -> None:
        self.started = True

    async def stop(self) -> None:
        self.stopped = True


class FakeCache:
    def __init__(self, redis_url: str, ttl_seconds: int) -> None:
        self.redis_url = redis_url
        self.ttl_seconds = ttl_seconds
        self.started = False
        self.stopped = False

    async def start(self) -> None:
        self.started = True

    async def stop(self) -> None:
        self.stopped = True


class FakePublisher:
    def __init__(self, bootstrap_servers: str, topic: str) -> None:
        self.bootstrap_servers = bootstrap_servers
        self.topic = topic
        self.started = False
        self.stopped = False

    async def start(self) -> None:
        self.started = True

    async def stop(self) -> None:
        self.stopped = True


def make_settings() -> Settings:
    return Settings(
        app_name="Loans",
        kafka_bootstrap_servers="kafka:19092",
        kafka_applications_topic="applications",
        database_url="postgresql+asyncpg://test:test@postgres/test",
        redis_url="redis://redis:6379/1",
        cache_ttl_seconds=120,
        auto_approve_max_amount=Decimal("5000"),
    )


async def test_start_and_stop_manage_all_api_adapters(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.infrastructure.container.SqlAlchemyApplicationRepository",
        FakeRepository,
    )
    monkeypatch.setattr("app.infrastructure.container.RedisApplicationStatusCache", FakeCache)
    monkeypatch.setattr("app.infrastructure.container.KafkaApplicationPublisher", FakePublisher)
    container = ApplicationContainer(make_settings())

    await container.start()
    await container.stop()

    assert container.repository.started
    assert container.cache.started
    assert container.publisher.started
    assert container.repository.stopped
    assert container.cache.stopped
    assert container.publisher.stopped


async def test_consumer_container_does_not_start_publisher(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.infrastructure.container.SqlAlchemyApplicationRepository",
        FakeRepository,
    )
    monkeypatch.setattr("app.infrastructure.container.RedisApplicationStatusCache", FakeCache)
    monkeypatch.setattr("app.infrastructure.container.KafkaApplicationPublisher", FakePublisher)
    container = ApplicationContainer(make_settings(), start_publisher=False)

    await container.start()

    assert container.repository.started
    assert container.cache.started
    assert not container.publisher.started
