import logging
from decimal import Decimal

import pytest

from app.domain.entities import LoanApplication
from app.infrastructure.serialization import application_to_json
from app.interfaces.consumers.loan_application_consumer import KafkaLoanApplicationConsumer


class FakeMessage:
    def __init__(self, value: bytes) -> None:
        self.value = value
        self.topic = "applications"
        self.partition = 0
        self.offset = 1


class FakeAiokafkaConsumer:
    instances: list["FakeAiokafkaConsumer"] = []

    def __init__(self, *topics: str, **kwargs) -> None:
        self.topics = topics
        self.kwargs = kwargs
        self.messages: list[FakeMessage] = []
        self.commits = 0
        self.started = False
        self.stopped = False
        self.instances.append(self)

    async def start(self) -> None:
        self.started = True

    async def stop(self) -> None:
        self.stopped = True

    def __aiter__(self):
        self._message_iter = iter(self.messages)
        return self

    async def __anext__(self) -> FakeMessage:
        try:
            return next(self._message_iter)
        except StopIteration:
            raise StopAsyncIteration

    async def commit(self) -> None:
        self.commits += 1


class FakeProcessor:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.processed: list[LoanApplication] = []

    async def execute(self, application: LoanApplication) -> None:
        self.processed.append(application)
        if self.error is not None:
            raise self.error


def make_application() -> LoanApplication:
    return LoanApplication(
        applicant_id="applicant-1",
        amount=Decimal("1000"),
        term_months=12,
    )


async def test_start_creates_configured_consumer_and_stop_closes_it(monkeypatch) -> None:
    FakeAiokafkaConsumer.instances = []
    monkeypatch.setattr("aiokafka.AIOKafkaConsumer", FakeAiokafkaConsumer)
    consumer = KafkaLoanApplicationConsumer(
        bootstrap_servers="kafka:19092",
        topic="applications",
        group_id="processor",
        container=object(),
    )

    await consumer.start()
    await consumer.stop()

    aiokafka_consumer = FakeAiokafkaConsumer.instances[0]
    assert aiokafka_consumer.topics == ("applications",)
    assert aiokafka_consumer.kwargs["bootstrap_servers"] == "kafka:19092"
    assert aiokafka_consumer.kwargs["group_id"] == "processor"
    assert aiokafka_consumer.kwargs["enable_auto_commit"] is False
    assert aiokafka_consumer.started
    assert aiokafka_consumer.stopped


async def test_run_forever_processes_valid_message_and_commits() -> None:
    processor = FakeProcessor()
    container = type("Container", (), {"processor": processor})()
    consumer = KafkaLoanApplicationConsumer(
        bootstrap_servers="kafka:19092",
        topic="applications",
        group_id="processor",
        container=container,
    )
    aiokafka_consumer = FakeAiokafkaConsumer("applications")
    application = make_application()
    aiokafka_consumer.messages = [FakeMessage(application_to_json(application))]
    consumer._consumer = aiokafka_consumer

    await consumer.run_forever()

    assert processor.processed == [application]
    assert aiokafka_consumer.commits == 1


async def test_run_forever_discards_invalid_message_and_commits(caplog) -> None:
    processor = FakeProcessor()
    container = type("Container", (), {"processor": processor})()
    consumer = KafkaLoanApplicationConsumer(
        bootstrap_servers="kafka:19092",
        topic="applications",
        group_id="processor",
        container=container,
    )
    aiokafka_consumer = FakeAiokafkaConsumer("applications")
    aiokafka_consumer.messages = [FakeMessage(b"not-json")]
    consumer._consumer = aiokafka_consumer

    with caplog.at_level(
        logging.ERROR,
        logger="app.interfaces.consumers.loan_application_consumer",
    ):
        await consumer.run_forever()

    assert "Discarding invalid loan application message" in caplog.text
    assert processor.processed == []
    assert aiokafka_consumer.commits == 1


async def test_run_forever_reraises_processing_failure_without_commit(caplog) -> None:
    processor = FakeProcessor(error=RuntimeError("database unavailable"))
    container = type("Container", (), {"processor": processor})()
    consumer = KafkaLoanApplicationConsumer(
        bootstrap_servers="kafka:19092",
        topic="applications",
        group_id="processor",
        container=container,
    )
    aiokafka_consumer = FakeAiokafkaConsumer("applications")
    aiokafka_consumer.messages = [FakeMessage(application_to_json(make_application()))]
    consumer._consumer = aiokafka_consumer

    with caplog.at_level(
        logging.ERROR,
        logger="app.interfaces.consumers.loan_application_consumer",
    ), pytest.raises(RuntimeError, match="database unavailable"):
        await consumer.run_forever()

    assert "Failed to process loan application message" in caplog.text
    assert aiokafka_consumer.commits == 0
