"""Use case for accepting new loan applications."""

from app.domain.entities import LoanApplication
from app.domain.services import LoanPolicy
from app.usecases.ports import ApplicationPublisher


class SubmitLoanApplication:
    """Validate and publish a loan application for async processing."""

    def __init__(self, publisher: ApplicationPublisher, policy: LoanPolicy) -> None:
        self._publisher = publisher
        self._policy = policy

    async def execute(self, application: LoanApplication) -> LoanApplication:
        """Validate a domain application and publish it."""
        self._policy.validate(application)
        await self._publisher.publish(application)
        return application
