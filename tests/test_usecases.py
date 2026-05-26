from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.domain.entities import ApplicationStatus, LoanApplication, LoanDecision
from app.domain.exceptions import DomainValidationError
from app.domain.services import LoanPolicy
from app.usecases.get_application_status import GetApplicationStatus
from app.usecases.process_application import ProcessLoanApplication
from app.usecases.submit_application import SubmitLoanApplication


class FakeApplicationPublisher:
    """Test double for the application publisher port."""

    def __init__(self, processor: ProcessLoanApplication | None = None) -> None:
        self._processor = processor
        self.published: list[LoanApplication] = []

    async def publish(self, application: LoanApplication) -> None:
        self.published.append(application)
        if self._processor is not None:
            await self._processor.execute(application)


class FakeApplicationRepository:
    """Test double for the application repository port."""

    def __init__(self) -> None:
        self._decisions: list[LoanDecision] = []
        self.get_calls: list[str] = []

    async def save(self, decision: LoanDecision) -> None:
        self._decisions.append(decision)

    async def get_latest_by_applicant_id(self, applicant_id: str) -> LoanDecision | None:
        self.get_calls.append(applicant_id)
        decisions = [
            decision
            for decision in self._decisions
            if decision.applicant_id == applicant_id
        ]
        if not decisions:
            return None
        return max(decisions, key=lambda decision: decision.processed_at)

    @property
    def saved(self) -> list[LoanDecision]:
        return self._decisions


class FakeStatusCache:
    """Test double for the application status cache port."""

    def __init__(self, ttl_seconds: int) -> None:
        self._ttl_seconds = ttl_seconds
        self._items: dict[str, tuple[LoanDecision, datetime]] = {}
        self.set_calls: list[LoanDecision] = []

    async def get_latest(self, applicant_id: str) -> LoanDecision | None:
        item = self._items.get(applicant_id)
        if item is None:
            return None

        decision, expires_at = item
        if expires_at <= datetime.now(UTC):
            self._items.pop(applicant_id, None)
            return None
        return decision

    async def set_latest(self, decision: LoanDecision) -> None:
        self.set_calls.append(decision)
        expires_at = datetime.now(UTC) + timedelta(seconds=self._ttl_seconds)
        self._items[decision.applicant_id] = (decision, expires_at)


def make_policy() -> LoanPolicy:
    return LoanPolicy(auto_approve_max_amount=Decimal("10000"))


def make_decision(
    applicant_id: str,
    status: ApplicationStatus = ApplicationStatus.APPROVED,
    processed_at: datetime | None = None,
) -> LoanDecision:
    return LoanDecision(
        application_id=LoanApplication(
            applicant_id=applicant_id,
            amount=Decimal("1000"),
            term_months=12,
        ).application_id,
        applicant_id=applicant_id,
        amount=Decimal("1000"),
        term_months=12,
        status=status,
        reason="test decision",
        processed_at=processed_at or datetime.now(UTC),
    )


async def test_submit_publishes_valid_application() -> None:
    publisher = FakeApplicationPublisher()
    usecase = SubmitLoanApplication(
        publisher=publisher,
        policy=make_policy(),
    )

    accepted = await usecase.execute(
        LoanApplication(
            applicant_id="applicant-1",
            amount=Decimal("1000"),
            term_months=12,
        )
    )

    assert accepted.applicant_id == "applicant-1"
    assert len(publisher.published) == 1


async def test_submit_rejects_invalid_application_before_publishing() -> None:
    publisher = FakeApplicationPublisher()
    usecase = SubmitLoanApplication(
        publisher=publisher,
        policy=make_policy(),
    )

    with pytest.raises(DomainValidationError):
        await usecase.execute(
            LoanApplication(
                applicant_id="applicant-1",
                amount=Decimal("-1"),
                term_months=12,
            )
        )

    assert publisher.published == []


async def test_processes_and_caches_latest_status() -> None:
    repository = FakeApplicationRepository()
    cache = FakeStatusCache(ttl_seconds=3600)
    processor = ProcessLoanApplication(
        repository=repository,
        cache=cache,
        policy=make_policy(),
    )
    publisher = FakeApplicationPublisher(processor=processor)
    submit = SubmitLoanApplication(
        publisher=publisher,
        policy=make_policy(),
    )
    get_status = GetApplicationStatus(repository=repository, cache=cache)

    await submit.execute(
        LoanApplication(
            applicant_id="applicant-1",
            amount=Decimal("500"),
            term_months=24,
        )
    )

    status = await get_status.execute("applicant-1")

    assert status is not None
    assert status.status == ApplicationStatus.APPROVED


async def test_rejects_when_amount_exceeds_threshold() -> None:
    repository = FakeApplicationRepository()
    cache = FakeStatusCache(ttl_seconds=3600)
    processor = ProcessLoanApplication(
        repository=repository,
        cache=cache,
        policy=make_policy(),
    )
    publisher = FakeApplicationPublisher(processor=processor)
    submit = SubmitLoanApplication(
        publisher=publisher,
        policy=make_policy(),
    )
    get_status = GetApplicationStatus(repository=repository, cache=cache)

    await submit.execute(
        LoanApplication(
            applicant_id="applicant-2",
            amount=Decimal("25000"),
            term_months=36,
        )
    )

    status = await get_status.execute("applicant-2")

    assert status is not None
    assert status.status == ApplicationStatus.REJECTED


async def test_invalid_application_is_persisted_and_cached_as_rejected() -> None:
    repository = FakeApplicationRepository()
    cache = FakeStatusCache(ttl_seconds=3600)
    processor = ProcessLoanApplication(
        repository=repository,
        cache=cache,
        policy=make_policy(),
    )

    decision = await processor.execute(
        LoanApplication(
            applicant_id="applicant-3",
            amount=Decimal("-10"),
            term_months=12,
        )
    )

    assert decision.status == ApplicationStatus.REJECTED
    assert "invalid input" in decision.reason
    assert repository.saved == [decision]
    assert cache.set_calls == [decision]


async def test_returns_cached_decision_without_database_lookup() -> None:
    repository = FakeApplicationRepository()
    cache = FakeStatusCache(ttl_seconds=3600)
    cached_decision = make_decision("applicant-4")
    await cache.set_latest(cached_decision)
    usecase = GetApplicationStatus(repository=repository, cache=cache)

    decision = await usecase.execute("applicant-4")

    assert decision == cached_decision
    assert repository.get_calls == []


async def test_falls_back_to_database_and_refreshes_cache() -> None:
    repository = FakeApplicationRepository()
    cache = FakeStatusCache(ttl_seconds=3600)
    stored_decision = make_decision("applicant-5")
    await repository.save(stored_decision)
    usecase = GetApplicationStatus(repository=repository, cache=cache)

    decision = await usecase.execute("applicant-5")

    assert decision == stored_decision
    assert repository.get_calls == ["applicant-5"]
    assert cache.set_calls == [stored_decision]


async def test_returns_none_when_status_is_missing() -> None:
    repository = FakeApplicationRepository()
    cache = FakeStatusCache(ttl_seconds=3600)
    usecase = GetApplicationStatus(repository=repository, cache=cache)

    decision = await usecase.execute("unknown-applicant")

    assert decision is None
    assert repository.get_calls == ["unknown-applicant"]
    assert cache.set_calls == []
