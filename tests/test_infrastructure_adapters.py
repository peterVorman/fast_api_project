from decimal import Decimal

from app.domain.entities import ApplicationStatus, LoanApplication, LoanDecision
from app.infrastructure.kafka import KafkaApplicationPublisher
from app.infrastructure.redis_cache import RedisApplicationStatusCache


class FakeKafkaProducer:
    instances: list["FakeKafkaProducer"] = []

    def __init__(self, bootstrap_servers: str) -> None:
        self.bootstrap_servers = bootstrap_servers
        self.started = False
        self.stopped = False
        self.sent: list[tuple[str, bytes, bytes]] = []
        self.instances.append(self)

    async def start(self) -> None:
        self.started = True

    async def stop(self) -> None:
        self.stopped = True

    async def send_and_wait(self, topic: str, value: bytes, key: bytes) -> None:
        self.sent.append((topic, value, key))


class FakeRedisClient:
    def __init__(self) -> None:
        self.values: dict[str, str] = {}
        self.ttls: dict[str, int] = {}
        self.closed = False

    async def get(self, key: str) -> str | None:
        return self.values.get(key)

    async def set(self, key: str, value: str, ex: int) -> None:
        self.values[key] = value
        self.ttls[key] = ex

    async def aclose(self) -> None:
        self.closed = True


def make_application(applicant_id: str = "applicant-1") -> LoanApplication:
    return LoanApplication(
        applicant_id=applicant_id,
        amount=Decimal("1000"),
        term_months=12,
    )


def make_decision(applicant_id: str = "applicant-1") -> LoanDecision:
    application = make_application(applicant_id)
    return LoanDecision(
        application_id=application.application_id,
        applicant_id=application.applicant_id,
        amount=application.amount,
        term_months=application.term_months,
        status=ApplicationStatus.APPROVED,
        reason="approved",
    )


async def test_publish_lazy_starts_producer_and_sends_keyed_message(monkeypatch) -> None:
    FakeKafkaProducer.instances = []
    monkeypatch.setattr("aiokafka.AIOKafkaProducer", FakeKafkaProducer)
    publisher = KafkaApplicationPublisher(
        bootstrap_servers="kafka:19092",
        topic="applications",
    )
    application = make_application("applicant-1")

    await publisher.publish(application)
    await publisher.stop()

    producer = FakeKafkaProducer.instances[0]
    assert producer.started
    assert producer.stopped
    assert producer.bootstrap_servers == "kafka:19092"
    assert producer.sent[0][0] == "applications"
    assert producer.sent[0][2] == b"applicant-1"


async def test_set_and_get_latest_round_trips_decision_with_ttl(monkeypatch) -> None:
    client = FakeRedisClient()
    calls = []

    def fake_from_url(redis_url: str, decode_responses: bool):
        calls.append((redis_url, decode_responses))
        return client

    monkeypatch.setattr("redis.asyncio.from_url", fake_from_url)
    cache = RedisApplicationStatusCache(
        redis_url="redis://redis:6379/0",
        ttl_seconds=3600,
    )
    decision = make_decision("applicant-2")

    await cache.set_latest(decision)
    restored = await cache.get_latest("applicant-2")
    await cache.stop()

    assert restored == decision
    assert client.ttls["loan-application-status:applicant-2"] == 3600
    assert client.closed
    assert calls == [("redis://redis:6379/0", True)]


async def test_get_latest_returns_none_on_cache_miss(monkeypatch) -> None:
    client = FakeRedisClient()
    monkeypatch.setattr("redis.asyncio.from_url", lambda *args, **kwargs: client)
    cache = RedisApplicationStatusCache(
        redis_url="redis://redis:6379/0",
        ttl_seconds=3600,
    )

    decision = await cache.get_latest("missing-applicant")

    assert decision is None
