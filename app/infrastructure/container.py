"""Dependency container that wires use cases to concrete adapters."""

from decimal import Decimal

from app.config import Settings
from app.domain.services import LoanPolicy
from app.infrastructure.kafka import KafkaApplicationPublisher
from app.infrastructure.persistence import SqlAlchemyApplicationRepository
from app.infrastructure.redis_cache import RedisApplicationStatusCache
from app.usecases.get_application_status import GetApplicationStatus
from app.usecases.process_application import ProcessLoanApplication
from app.usecases.submit_application import SubmitLoanApplication


class ApplicationContainer:
    """Small composition root for API and consumer processes."""

    def __init__(self, settings: Settings, *, start_publisher: bool = True) -> None:
        self.settings = settings
        self._start_publisher = start_publisher
        self.policy = LoanPolicy(Decimal(settings.auto_approve_max_amount))

        self.repository = SqlAlchemyApplicationRepository(settings.database_url)
        self.cache = RedisApplicationStatusCache(
            redis_url=settings.redis_url,
            ttl_seconds=settings.cache_ttl_seconds,
        )
        self.processor = ProcessLoanApplication(
            repository=self.repository,
            cache=self.cache,
            policy=self.policy,
        )
        self.publisher = KafkaApplicationPublisher(
            bootstrap_servers=settings.kafka_bootstrap_servers,
            topic=settings.kafka_applications_topic,
        )

        self.submit_application = SubmitLoanApplication(
            publisher=self.publisher,
            policy=self.policy,
        )
        self.get_application_status = GetApplicationStatus(
            repository=self.repository,
            cache=self.cache,
        )

    async def start(self) -> None:
        """Start adapters that manage external resources."""
        services = [self.repository, self.cache]
        if self._start_publisher:
            services.append(self.publisher)

        for service in services:
            start = getattr(service, "start", None)
            if start is not None:
                await start()

    async def stop(self) -> None:
        """Stop adapters that manage external resources."""
        for service in (self.publisher, self.cache, self.repository):
            stop = getattr(service, "stop", None)
            if stop is not None:
                await stop()
