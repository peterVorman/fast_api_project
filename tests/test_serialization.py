from decimal import Decimal

from app.domain.entities import ApplicationStatus, LoanApplication, LoanDecision
from app.infrastructure.serialization import (
    application_from_json,
    application_to_json,
    decision_from_json,
    decision_to_json,
)


def test_application_json_round_trip_preserves_domain_fields() -> None:
    application = LoanApplication(
        applicant_id="applicant-1",
        amount=Decimal("1200.50"),
        term_months=18,
    )

    restored = application_from_json(application_to_json(application))

    assert restored == application


def test_decision_json_round_trip_preserves_domain_fields() -> None:
    decision = LoanDecision(
        application_id=LoanApplication(
            applicant_id="applicant-2",
            amount=Decimal("25000"),
            term_months=36,
        ).application_id,
        applicant_id="applicant-2",
        amount=Decimal("25000"),
        term_months=36,
        status=ApplicationStatus.REJECTED,
        reason="amount exceeds automatic approval limit",
    )

    restored = decision_from_json(decision_to_json(decision))

    assert restored == decision
