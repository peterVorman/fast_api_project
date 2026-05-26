from decimal import Decimal

import pytest

from app.domain.entities import ApplicationStatus, LoanApplication
from app.domain.exceptions import DomainValidationError
from app.domain.services import LoanPolicy


@pytest.fixture
def policy() -> LoanPolicy:
    return LoanPolicy(auto_approve_max_amount=Decimal("10000"))


def test_approves_amount_at_threshold(policy: LoanPolicy) -> None:
    decision = policy.decide(
        LoanApplication(
            applicant_id="applicant-1",
            amount=Decimal("10000"),
            term_months=12,
        )
    )

    assert decision.status == ApplicationStatus.APPROVED


def test_rejects_amount_above_threshold(policy: LoanPolicy) -> None:
    decision = policy.decide(
        LoanApplication(
            applicant_id="applicant-1",
            amount=Decimal("10000.01"),
            term_months=12,
        )
    )

    assert decision.status == ApplicationStatus.REJECTED


def test_rejects_blank_applicant_id(policy: LoanPolicy) -> None:
    application = LoanApplication(
        applicant_id="   ",
        amount=Decimal("1000"),
        term_months=12,
    )

    with pytest.raises(DomainValidationError, match="applicant_id"):
        policy.validate(application)


def test_rejects_non_positive_amount(policy: LoanPolicy) -> None:
    application = LoanApplication(
        applicant_id="applicant-1",
        amount=Decimal("0"),
        term_months=12,
    )

    with pytest.raises(DomainValidationError, match="amount"):
        policy.validate(application)


@pytest.mark.parametrize("term_months", [0, 61])
def test_rejects_term_outside_supported_range(
    policy: LoanPolicy,
    term_months: int,
) -> None:
    application = LoanApplication(
        applicant_id="applicant-1",
        amount=Decimal("1000"),
        term_months=term_months,
    )

    with pytest.raises(DomainValidationError, match="term_months"):
        policy.validate(application)
