"""Domain services that implement loan validation and decision policy."""

from decimal import Decimal

from app.domain.entities import ApplicationStatus, LoanApplication, LoanDecision
from app.domain.exceptions import DomainValidationError


class LoanPolicy:
    """Business policy for validating and deciding loan applications."""

    def __init__(self, auto_approve_max_amount: Decimal) -> None:
        self._auto_approve_max_amount = auto_approve_max_amount

    def validate(self, application: LoanApplication) -> None:
        """Validate loan application fields according to business rules."""
        if not application.applicant_id.strip():
            raise DomainValidationError("applicant_id must not be blank")
        if application.amount <= 0:
            raise DomainValidationError("amount must be greater than 0")
        if application.term_months < 1 or application.term_months > 60:
            raise DomainValidationError("term_months must be in range 1..60")

    def decide(self, application: LoanApplication) -> LoanDecision:
        """Return the approval or rejection decision for a valid application."""
        self.validate(application)

        if application.amount <= self._auto_approve_max_amount:
            return LoanDecision(
                application_id=application.application_id,
                applicant_id=application.applicant_id,
                amount=application.amount,
                term_months=application.term_months,
                status=ApplicationStatus.APPROVED,
                reason="amount within automatic approval limit",
            )

        return LoanDecision(
            application_id=application.application_id,
            applicant_id=application.applicant_id,
            amount=application.amount,
            term_months=application.term_months,
            status=ApplicationStatus.REJECTED,
            reason="amount exceeds automatic approval limit",
        )
