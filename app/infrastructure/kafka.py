"""Kafka producer adapter for submitted loan applications."""

from app.domain.entities import LoanApplication
from app.infrastructure.serialization import application_to_json


class KafkaApplicationPublisher:
    """Publish applications to Kafka using aiokafka."""

    def __init__(self, bootstrap_servers: str, topic: str) -> None:
        self._bootstrap_servers = bootstrap_servers
        self._topic = topic
        self._producer = None

    async def start(self) -> None:
        """Create and start the Kafka producer."""
        from aiokafka import AIOKafkaProducer

        self._producer = AIOKafkaProducer(
            bootstrap_servers=self._bootstrap_servers,
        )
        await self._producer.start()

    async def stop(self) -> None:
        """Stop the Kafka producer if it has been started."""
        if self._producer is not None:
            await self._producer.stop()

    async def publish(self, application: LoanApplication) -> None:
        """Publish an application message keyed by applicant id."""
        if self._producer is None:
            await self.start()
        await self._producer.send_and_wait(
            self._topic,
            application_to_json(application),
            key=application.applicant_id.encode("utf-8"),
        )
