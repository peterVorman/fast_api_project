"""Redis cache adapter for latest loan application status."""

from app.domain.entities import LoanDecision
from app.infrastructure.serialization import decision_from_json, decision_to_json


class RedisApplicationStatusCache:
    """Cache latest loan decisions in Redis with a configured TTL."""

    def __init__(self, redis_url: str, ttl_seconds: int) -> None:
        self._redis_url = redis_url
        self._ttl_seconds = ttl_seconds
        self._client = None

    async def start(self) -> None:
        """Create the Redis async client."""
        from redis import asyncio as redis

        self._client = redis.from_url(self._redis_url, decode_responses=True)

    async def stop(self) -> None:
        """Close the Redis async client."""
        if self._client is not None:
            await self._client.aclose()

    async def get_latest(self, applicant_id: str) -> LoanDecision | None:
        """Return the cached latest decision for an applicant."""
        await self._ensure_started()
        raw = await self._client.get(self._key(applicant_id))
        if raw is None:
            return None
        return decision_from_json(raw)

    async def set_latest(self, decision: LoanDecision) -> None:
        """Cache the latest decision for an applicant."""
        await self._ensure_started()
        await self._client.set(
            self._key(decision.applicant_id),
            decision_to_json(decision),
            ex=self._ttl_seconds,
        )

    @staticmethod
    def _key(applicant_id: str) -> str:
        """Build the Redis key for an applicant status entry."""
        return f"loan-application-status:{applicant_id}"

    async def _ensure_started(self) -> None:
        """Lazy-start the Redis client if needed."""
        if self._client is None:
            await self.start()
