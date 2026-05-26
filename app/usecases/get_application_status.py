"""Use case for reading the latest loan application status."""

from app.domain.entities import LoanDecision
from app.usecases.ports import ApplicationRepository, ApplicationStatusCache


class GetApplicationStatus:
    """Resolve latest application status using cache-first lookup."""

    def __init__(
        self,
        repository: ApplicationRepository,
        cache: ApplicationStatusCache,
    ) -> None:
        self._repository = repository
        self._cache = cache

    async def execute(self, applicant_id: str) -> LoanDecision | None:
        """Return the latest status for an applicant, or None when missing."""
        decision = await self._cache.get_latest(applicant_id)
        if decision is None:
            decision = await self._repository.get_latest_by_applicant_id(applicant_id)
            if decision is not None:
                await self._cache.set_latest(decision)

        return decision
