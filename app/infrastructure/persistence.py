"""PostgreSQL persistence adapter for processed loan decisions."""

from datetime import datetime
from decimal import Decimal
from typing import TypeAlias
from uuid import UUID

from sqlalchemy import DateTime, Integer, Numeric, String, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.domain.entities import ApplicationStatus, LoanDecision


class Base(DeclarativeBase):
    """Base class for SQLAlchemy table mappings."""


class ApplicationRecord(Base):
    """Database row for a processed loan application decision."""

    __tablename__ = "loan_application_results"

    application_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    applicant_id: Mapped[str] = mapped_column(String(128), index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    term_months: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(32))
    reason: Mapped[str] = mapped_column(String(255))
    processed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


SessionFactory: TypeAlias = async_sessionmaker[AsyncSession]


def _decision_to_values(decision: LoanDecision) -> dict[str, object]:
    """Convert a domain decision into database column values."""
    return {
        "application_id": str(decision.application_id),
        "applicant_id": decision.applicant_id,
        "amount": decision.amount,
        "term_months": decision.term_months,
        "status": decision.status.value,
        "reason": decision.reason,
        "processed_at": decision.processed_at,
    }


def _record_to_decision(record: ApplicationRecord) -> LoanDecision:
    """Convert a database row into a domain decision."""
    return LoanDecision(
        application_id=UUID(record.application_id),
        applicant_id=record.applicant_id,
        amount=record.amount,
        term_months=record.term_months,
        status=ApplicationStatus(record.status),
        reason=record.reason,
        processed_at=record.processed_at,
    )


class SqlAlchemyApplicationRepository:
    """Persist and query loan decisions using SQLAlchemy async sessions."""

    def __init__(self, database_url: str) -> None:
        self._database_url = database_url
        self._engine: AsyncEngine | None = None
        self._session_factory: SessionFactory | None = None

    async def start(self) -> None:
        """Initialize the SQLAlchemy engine, session factory, and table metadata."""
        if self._session_factory is not None:
            return

        self._engine = create_async_engine(self._database_url, pool_pre_ping=True)
        self._session_factory = async_sessionmaker(self._engine, expire_on_commit=False)

        async with self._engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    async def stop(self) -> None:
        """Dispose the SQLAlchemy engine connection pool."""
        if self._engine is not None:
            await self._engine.dispose()
            self._engine = None
            self._session_factory = None

    async def save(self, decision: LoanDecision) -> None:
        """Insert a processed loan decision once, tolerating Kafka retries."""
        session_factory = await self._get_session_factory()
        statement = (
            insert(ApplicationRecord)
            .values(**_decision_to_values(decision))
            .on_conflict_do_nothing(index_elements=[ApplicationRecord.application_id])
        )

        async with session_factory() as session:
            await session.execute(statement)
            await session.commit()

    async def get_latest_by_applicant_id(self, applicant_id: str) -> LoanDecision | None:
        """Query the newest processed decision for an applicant."""
        session_factory = await self._get_session_factory()
        statement = (
            select(ApplicationRecord)
            .where(ApplicationRecord.applicant_id == applicant_id)
            .order_by(ApplicationRecord.processed_at.desc())
            .limit(1)
        )

        async with session_factory() as session:
            result = await session.execute(statement)
            record = result.scalar_one_or_none()

        if record is None:
            return None
        return _record_to_decision(record)

    async def _get_session_factory(self) -> SessionFactory:
        """Return an initialized session factory."""
        if self._session_factory is None:
            await self.start()
        if self._session_factory is None:
            raise RuntimeError("SQLAlchemy session factory was not initialized")
        return self._session_factory
