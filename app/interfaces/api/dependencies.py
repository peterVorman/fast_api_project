"""FastAPI dependency providers for application use cases."""

from fastapi import Request

from app.infrastructure.container import ApplicationContainer
from app.usecases.get_application_status import GetApplicationStatus
from app.usecases.submit_application import SubmitLoanApplication


def get_container(request: Request) -> ApplicationContainer:
    """Return the request application's dependency container."""
    return request.app.state.container


def get_submit_application_usecase(request: Request) -> SubmitLoanApplication:
    """Return the use case that accepts and publishes applications."""
    return get_container(request).submit_application


def get_application_status_usecase(request: Request) -> GetApplicationStatus:
    """Return the use case that reads latest application status."""
    return get_container(request).get_application_status
