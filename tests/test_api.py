from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi import HTTPException, status

from app.domain.entities import ApplicationStatus, LoanApplication, LoanDecision
from app.domain.exceptions import DomainValidationError
from app.interfaces.api.dependencies import (
    get_application_status_usecase,
    get_container,
    get_submit_application_usecase,
)
from app.interfaces.api.routes import get_application_status, submit_application
from app.interfaces.api.schemas import LoanApplicationRequest


class FakeSubmitApplicationUseCase:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.received: list[LoanApplication] = []

    async def execute(self, application: LoanApplication) -> LoanApplication:
        self.received.append(application)
        if self.error is not None:
            raise self.error
        return application


class FakeGetApplicationStatusUseCase:
    def __init__(self, decision: LoanDecision | None) -> None:
        self.decision = decision
        self.received: list[str] = []

    async def execute(self, applicant_id: str) -> LoanDecision | None:
        self.received.append(applicant_id)
        return self.decision


def make_decision(applicant_id: str = "applicant-1") -> LoanDecision:
    application = LoanApplication(
        applicant_id=applicant_id,
        amount=Decimal("1000"),
        term_months=12,
    )
    return LoanDecision(
        application_id=application.application_id,
        applicant_id=application.applicant_id,
        amount=application.amount,
        term_months=application.term_months,
        status=ApplicationStatus.APPROVED,
        reason="amount within automatic approval limit",
    )


async def test_submit_application_returns_accepted_response() -> None:
    usecase = FakeSubmitApplicationUseCase()
    payload = LoanApplicationRequest(
        applicant_id="applicant-1",
        amount=Decimal("1000"),
        term_months=12,
    )

    response = await submit_application(payload, usecase)

    assert response.status == "accepted"
    assert response.applicant_id == "applicant-1"
    assert usecase.received[0].applicant_id == "applicant-1"


async def test_submit_application_maps_domain_validation_to_422() -> None:
    usecase = FakeSubmitApplicationUseCase(
        error=DomainValidationError("invalid application")
    )
    payload = LoanApplicationRequest(
        applicant_id="applicant-1",
        amount=Decimal("1000"),
        term_months=12,
    )

    with pytest.raises(HTTPException) as raised:
        await submit_application(payload, usecase)

    assert raised.value.status_code == 422
    assert raised.value.detail == "invalid application"


async def test_get_application_status_returns_status_response() -> None:
    decision = make_decision("applicant-2")
    usecase = FakeGetApplicationStatusUseCase(decision)

    response = await get_application_status("applicant-2", usecase)

    assert response.application_id == decision.application_id
    assert response.applicant_id == "applicant-2"
    assert response.status == ApplicationStatus.APPROVED
    assert usecase.received == ["applicant-2"]


async def test_get_application_status_returns_404_when_missing() -> None:
    usecase = FakeGetApplicationStatusUseCase(None)

    with pytest.raises(HTTPException) as raised:
        await get_application_status("missing-applicant", usecase)

    assert raised.value.status_code == status.HTTP_404_NOT_FOUND
    assert raised.value.detail == "application status not found"


def test_dependency_functions_resolve_container_members() -> None:
    container = SimpleNamespace(
        submit_application=object(),
        get_application_status=object(),
    )
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(container=container)))

    assert get_container(request) is container
    assert get_submit_application_usecase(request) is container.submit_application
    assert get_application_status_usecase(request) is container.get_application_status
