"""JSON serialization helpers for Kafka messages and Redis cache values."""

from app.domain.entities import LoanApplication, LoanDecision


def application_to_json(application: LoanApplication) -> bytes:
    """Serialize a loan application into UTF-8 JSON bytes."""
    return application.model_dump_json().encode("utf-8")


def application_from_json(raw: bytes) -> LoanApplication:
    """Deserialize UTF-8 JSON bytes into a loan application."""
    return LoanApplication.model_validate_json(raw)


def decision_to_json(decision: LoanDecision) -> str:
    """Serialize a loan decision into a JSON string."""
    return decision.model_dump_json()


def decision_from_json(raw: str) -> LoanDecision:
    """Deserialize a JSON string into a loan decision."""
    return LoanDecision.model_validate_json(raw)
