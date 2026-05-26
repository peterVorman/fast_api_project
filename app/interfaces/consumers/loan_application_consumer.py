"""Kafka consumer process for loan application processing."""

import asyncio
import logging
import os

from app.config import load_settings
from app.infrastructure.container import ApplicationContainer
from app.infrastructure.serialization import application_from_json


logger = logging.getLogger(__name__)


class KafkaLoanApplicationConsumer:
    """Consume application messages and pass them to the processing use case."""

    def __init__(
        self,
        bootstrap_servers: str,
        topic: str,
        group_id: str,
        container: ApplicationContainer,
    ) -> None:
        self._bootstrap_servers = bootstrap_servers
        self._topic = topic
        self._group_id = group_id
        self._container = container
        self._consumer = None

    async def start(self) -> None:
        """Create and start the Kafka consumer."""
        from aiokafka import AIOKafkaConsumer

        self._consumer = AIOKafkaConsumer(
            self._topic,
            bootstrap_servers=self._bootstrap_servers,
            group_id=self._group_id,
            enable_auto_commit=False,
        )
        await self._consumer.start()

    async def stop(self) -> None:
        """Stop the Kafka consumer if it has been started."""
        if self._consumer is not None:
            await self._consumer.stop()

    async def run_forever(self) -> None:
        """Process Kafka messages until the process is stopped."""
        if self._consumer is None:
            await self.start()

        async for message in self._consumer:
            try:
                application = application_from_json(message.value)
            except Exception:
                logger.exception(
                    "Discarding invalid loan application message",
                    extra={
                        "topic": message.topic,
                        "partition": message.partition,
                        "offset": message.offset,
                    },
                )
                await self._consumer.commit()
                continue

            try:
                await self._container.processor.execute(application)
            except Exception:
                logger.exception(
                    "Failed to process loan application message",
                    extra={
                        "topic": message.topic,
                        "partition": message.partition,
                        "offset": message.offset,
                        "application_id": str(application.application_id),
                    },
                )
                raise

            await self._consumer.commit()


async def main() -> None:
    """Run the standalone Kafka consumer process."""
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
    settings = load_settings()
    container = ApplicationContainer(settings, start_publisher=False)
    await container.start()
    consumer = KafkaLoanApplicationConsumer(
        bootstrap_servers=settings.kafka_bootstrap_servers,
        topic=settings.kafka_applications_topic,
        group_id="loan-application-processor",
        container=container,
    )
    await consumer.start()
    try:
        await consumer.run_forever()
    finally:
        await consumer.stop()
        await container.stop()


if __name__ == "__main__":
    asyncio.run(main())
