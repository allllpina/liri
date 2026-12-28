"""Keeps the calls of a job within the provider's tokens-per-minute limit.

Waiting before a call is cheaper than being refused by it. The allowance is
taken as refilling continuously, which is how Groq describes it; a 429 that
still happens (another job, say) is handled by RetryingLLM.
"""

import asyncio
import json
import time
from collections.abc import Awaitable, Callable

from pydantic import BaseModel

from app.ai.llm import LLMClient, LLMOutputError, LLMResult
from app.core.tokens import estimate_tokens


class TokenPacer:
    """What was spent lately. One per job, shared by all its model clients."""

    def __init__(
        self,
        per_minute: int,  # 0 switches the pacing off
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ):
        self._per_minute = per_minute
        self._clock = clock
        self._sleep = sleep
        self._spent = 0.0  # not yet refilled
        self._at = clock()

    def _refill(self) -> None:
        now = self._clock()
        refilled = (now - self._at) * self._per_minute / 60
        self._spent = max(0.0, self._spent - refilled)
        self._at = now

    async def wait_for(self, tokens: int) -> None:
        if not self._per_minute:
            return
        self._refill()
        # A call larger than the whole allowance can only wait for a full one.
        over = self._spent + min(tokens, self._per_minute) - self._per_minute
        if over > 0:
            await self._sleep(over * 60 / self._per_minute)

    def record(self, tokens: int) -> None:
        self._refill()
        self._spent += tokens


class PacedLLM:
    def __init__(self, inner: LLMClient, pacer: TokenPacer, max_output_tokens: int):
        self.inner = inner
        self._pacer = pacer
        self._max_output_tokens = max_output_tokens

    async def generate_structured[T: BaseModel](
        self, *, system: str, user: str, schema: type[T]
    ) -> LLMResult[T]:
        request = system + user + json.dumps(schema.model_json_schema())
        # The room for the answer is reserved in full: it is what may be spent.
        await self._pacer.wait_for(estimate_tokens(request) + self._max_output_tokens)
        try:
            result = await self.inner.generate_structured(
                system=system, user=user, schema=schema
            )
        except LLMOutputError as exc:
            self._pacer.record(exc.input_tokens + exc.output_tokens)
            raise
        self._pacer.record(result.input_tokens + result.output_tokens)
        return result
