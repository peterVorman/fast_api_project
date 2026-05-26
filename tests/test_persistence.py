from decimal import Decimal

import pytest

from app.domain.entities import ApplicationStatus, LoanApplication, LoanDecision
from app.infrastructure.persistence import (
    ApplicationRecord,
    SqlAlchemyApplicationRepository,
    _decision_to_values,
    _record_to_decision,
)


class FakeResult:
    def __init__(self, record: ApplicationRecord | None) -> None:
        self._record = record

    def scalar_one_or_none(self) -> ApplicationRecord | None:
        return self._record


class FakeSession:
    def __init__(self, record: ApplicationRecord | None = None) -> None:
        self.record = record
        self.executed: list[object] = []
        self.committed = False

    async def __aenter__(self) -> "FakeSession":
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        return None

    async def execute(self, statement) -> FakeResult:
        self.executed.append(statement)
        return FakeResult(self.record)

    async def commit(self) -> None:
        self.committed = True


class FakeSessionFactory:
    def __init__(self, record: ApplicationRecord | None = None) -> None:
        self.sessions: list[FakeSession] = []
        self.record = record

    def __call__(self) -> FakeSession:
        session = FakeSession(self.record)
        self.sessions.append(session)
        return session


class FakeConnection:
    def __init__(self) -> None:
        self.synced = False

    async def __aenter__(self) -> "FakeConnection":
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        return None

    async def run_sync(self, fn) -> None:
        self.synced = True


class FakeEngine:
    def __init__(self) -> None:
        self.connection = FakeConnection()
        self.disposed = False

    def begin(self) -> FakeConnection:
        return self.connection

    async def dispose(self) -> None:
        self.disposed = True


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
        reason="approved",
    )


def test_decision_to_values_and_record_to_decision_round_trip() -> None:
    decision = make_decision()
    values = _decision_to_values(decision)
    record = ApplicationRecord(**values)

    restored = _record_to_decision(record)

    assert values["application_id"] == str(decision.application_id)
    assert restored == decision


async def test_start_initializes_engine_session_factory_and_metadata(monkeypatch) -> None:
    engine = FakeEngine()
    session_factory = FakeSessionFactory()
    create_engine_calls = []

    def fake_create_async_engine(database_url: str, pool_pre_ping: bool):
        create_engine_calls.append((database_url, pool_pre_ping))
        return engine

    monkeypatch.setattr(
        "app.infrastructure.persistence.create_async_engine",
        fake_create_async_engine,
    )
    monkeypatch.setattr(
        "app.infrastructure.persistence.async_sessionmaker",
        lambda *args, **kwargs: session_factory,
    )
    repository = SqlAlchemyApplicationRepository("postgresql+asyncpg://test")

    await repository.start()
    await repository.start()
    await repository.stop()

    assert create_engine_calls == [("postgresql+asyncpg://test", True)]
    assert engine.connection.synced
    assert engine.disposed


async def test_save_executes_idempotent_insert_and_commits() -> None:
    repository = SqlAlchemyApplicationRepository("postgresql+asyncpg://test")
    session_factory = FakeSessionFactory()
    repository._session_factory = session_factory

    await repository.save(make_decision())

    session = session_factory.sessions[0]
    assert len(session.executed) == 1
    assert session.committed


async def test_get_latest_returns_domain_decision_when_record_exists() -> None:
    decision = make_decision("applicant-2")
    record = ApplicationRecord(**_decision_to_values(decision))
    repository = SqlAlchemyApplicationRepository("postgresql+asyncpg://test")
    repository._session_factory = FakeSessionFactory(record)

    restored = await repository.get_latest_by_applicant_id("applicant-2")

    assert restored == decision


async def test_get_latest_returns_none_when_record_is_missing() -> None:
    repository = SqlAlchemyApplicationRepository("postgresql+asyncpg://test")
    repository._session_factory = FakeSessionFactory(None)

    restored = await repository.get_latest_by_applicant_id("missing-applicant")

    assert restored is None


async def test_get_session_factory_raises_if_start_does_not_initialize() -> None:
    class BrokenRepository(SqlAlchemyApplicationRepository):
        async def start(self) -> None:
            return None

    repository = BrokenRepository("postgresql+asyncpg://test")

    with pytest.raises(RuntimeError, match="session factory"):
        await repository._get_session_factory()
