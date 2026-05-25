"""HTTP routes for loan application submission and status lookup."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.domain.exceptions import DomainValidationError
from app.interfaces.api.schemas import (
    ApplicationAcceptedResponse,
    ApplicationStatusResponse,
    LoanApplicationRequest,
)
from app.usecases.get_application_status import GetApplicationStatus
from app.usecases.submit_application import SubmitLoanApplication

from .dependencies import (
    get_application_status_usecase,
    get_submit_application_usecase,
)

router = APIRouter(tags=["applications"])


@router.post(
    "/application",
    response_model=ApplicationAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def submit_application(
    payload: LoanApplicationRequest,
    usecase: SubmitLoanApplication = Depends(get_submit_application_usecase),
) -> ApplicationAcceptedResponse:
    """Accept a loan application and enqueue it for processing."""
    try:
        accepted = await usecase.execute(payload.to_domain())
    except DomainValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    return ApplicationAcceptedResponse.from_domain(accepted)


@router.get(
    "/application/{applicant_id}",
    response_model=ApplicationStatusResponse,
)
async def get_application_status(
    applicant_id: str,
    usecase: GetApplicationStatus = Depends(get_application_status_usecase),
) -> ApplicationStatusResponse:
    """Return the latest processed status for an applicant."""
    result = await usecase.execute(applicant_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="application status not found",
        )

    return ApplicationStatusResponse.from_domain(result)
