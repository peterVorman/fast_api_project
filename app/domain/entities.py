"""Domain entities for loan applications and decisions."""

from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from functools import partial
from uuid import UUID, uuid4

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


_now_utc = partial(datetime.now, UTC)


class ApplicationStatus(StrEnum):
    """Possible terminal statuses for a processed loan application."""

    APPROVED = "approved"
    REJECTED = "rejected"


class DomainModel(BaseModel):
    """Base class for immutable Pydantic domain models."""

    model_config = ConfigDict(frozen=True)


class LoanApplication(DomainModel):
    """A loan application submitted by a client before processing."""

    applicant_id: str
    amount: Decimal
    term_months: int
    application_id: UUID = Field(default_factory=uuid4)
    created_at: AwareDatetime = Field(default_factory=_now_utc)


class LoanDecision(DomainModel):
    """The persisted processing result for a loan application."""

    application_id: UUID
    applicant_id: str
    amount: Decimal
    term_months: int
    status: ApplicationStatus
    reason: str
    processed_at: AwareDatetime = Field(default_factory=_now_utc)
