"""Pydantic schemas for the HTTP API boundary."""

from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.domain.entities import ApplicationStatus, LoanApplication, LoanDecision


class LoanApplicationRequest(BaseModel):
    """Request body for submitting a loan application."""

    applicant_id: str = Field(min_length=1, max_length=128)
    amount: Decimal = Field(gt=0)
    term_months: int = Field(ge=1, le=60)

    def to_domain(self) -> LoanApplication:
        """Convert the validated HTTP payload into a domain model."""
        return LoanApplication.model_validate(self.model_dump())


class ApplicationAcceptedResponse(BaseModel):
    """HTTP response returned when an application is accepted for processing."""

    application_id: UUID
    applicant_id: str
    status: str

    @classmethod
    def from_domain(cls, application: LoanApplication) -> "ApplicationAcceptedResponse":
        """Build an HTTP response from a submitted domain application."""
        return cls(
            application_id=application.application_id,
            applicant_id=application.applicant_id,
            status="accepted",
        )


class ApplicationStatusResponse(BaseModel):
    """HTTP response containing the latest processed application status."""

    model_config = ConfigDict(use_enum_values=True)

    application_id: UUID
    applicant_id: str
    amount: Decimal
    term_months: int
    status: ApplicationStatus
    reason: str

    @classmethod
    def from_domain(cls, decision: LoanDecision) -> "ApplicationStatusResponse":
        """Build an HTTP response from a processed domain decision."""
        return cls(
            application_id=decision.application_id,
            applicant_id=decision.applicant_id,
            amount=decision.amount,
            term_months=decision.term_months,
            status=decision.status,
            reason=decision.reason,
        )
