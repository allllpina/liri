"""Retries for provider failures that may pass: rate limits, 5xx, lost connections."""

import asyncio
from collections.abc import Awaitable, Callable

from pydantic import BaseModel

from app.ai.llm import LLMClient, LLMRateLimitError, LLMResult, LLMTransientError

BACKOFF_BASE_SECONDS = 2.0
# Retry-After is rounded and clocks differ: wait a little longer than it says.
RETRY_AFTER_MARGIN_SECONDS = 1.0


class RetryingLLM:
    """Wraps an LLMClient: waits and tries again when a failure may pass.

    Only LLMTransientError (so also LLMRateLimitError) is retried. A rejected
    key or request, or an answer in the wrong shape, would fail again, and the
    graph already handles bad answers.

    The time spent waiting is capped by `max_wait`, and one instance serves one
    job, so a job never waits longer than that in total. A provider that asks
    for a longer pause (a daily limit, say) fails the job at once instead of
    holding a worker for minutes.
    """

    def __init__(
        self,
        inner: LLMClient,
        *,
        max_attempts: int = 3,
        max_wait: float = 60.0,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ):
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        self.inner = inner
        self._max_attempts = max_attempts
        self._max_wait = max_wait
        self._waited = 0.0
        self._sleep = sleep

    async def generate_structured[T: BaseModel](
        self, *, system: str, user: str, schema: type[T]
    ) -> LLMResult[T]:
        attempt = 0
        while True:
            attempt += 1
            try:
                return await self.inner.generate_structured(
                    system=system, user=user, schema=schema
                )
            except LLMTransientError as exc:
                delay = self._delay(exc, attempt)
                if (
                    attempt >= self._max_attempts
                    or self._waited + delay > self._max_wait
                ):
                    raise
                self._waited += delay
                await self._sleep(delay)

    @staticmethod
    def _delay(exc: LLMTransientError, attempt: int) -> float:
        if isinstance(exc, LLMRateLimitError) and exc.retry_after is not None:
            return exc.retry_after + RETRY_AFTER_MARGIN_SECONDS
        return BACKOFF_BASE_SECONDS * 2 ** (attempt - 1)
