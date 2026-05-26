"""Ports that isolate use cases from infrastructure details."""

from typing import Protocol

from app.domain.entities import LoanApplication, LoanDecision


class ApplicationPublisher(Protocol):
    """Outbound port for publishing submitted applications."""

    async def publish(self, application: LoanApplication) -> None:
        """Publish an application for asynchronous processing."""
        pass


class ApplicationRepository(Protocol):
    """Persistence port for processed loan decisions."""

    async def save(self, decision: LoanDecision) -> None:
        """Persist a processed loan decision."""
        pass

    async def get_latest_by_applicant_id(self, applicant_id: str) -> LoanDecision | None:
        """Return the newest decision for an applicant, if one exists."""
        pass


class ApplicationStatusCache(Protocol):
    """Cache port for latest applicant status lookups."""

    async def get_latest(self, applicant_id: str) -> LoanDecision | None:
        """Return the cached latest decision for an applicant, if present."""
        pass

    async def set_latest(self, decision: LoanDecision) -> None:
        """Cache the latest decision for its applicant."""
        pass
