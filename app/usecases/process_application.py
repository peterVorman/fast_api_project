"""Use case for validating, deciding, storing, and caching applications."""

from app.domain.entities import ApplicationStatus, LoanApplication, LoanDecision
from app.domain.exceptions import DomainValidationError
from app.domain.services import LoanPolicy
from app.usecases.ports import ApplicationRepository, ApplicationStatusCache


class ProcessLoanApplication:
    """Process a submitted application and store the resulting decision."""

    def __init__(
        self,
        repository: ApplicationRepository,
        cache: ApplicationStatusCache,
        policy: LoanPolicy,
    ) -> None:
        self._repository = repository
        self._cache = cache
        self._policy = policy

    async def execute(self, application: LoanApplication) -> LoanDecision:
        """Validate and decide an application, then persist and cache the result."""
        try:
            decision = self._policy.decide(application)
        except DomainValidationError as exc:
            decision = LoanDecision(
                application_id=application.application_id,
                applicant_id=application.applicant_id,
                amount=application.amount,
                term_months=application.term_months,
                status=ApplicationStatus.REJECTED,
                reason=f"invalid input: {exc}",
            )

        await self._repository.save(decision)
        await self._cache.set_latest(decision)
        return decision
