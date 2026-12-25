import asyncio

import pytest

from app.ai.llm import (
    LLMConfigError,
    LLMError,
    LLMOutputError,
    LLMRateLimitError,
    LLMTransientError,
)
from app.ai.retry import RetryingLLM
from tests.ai.helpers import Answer
from tests.fakes import FakeLLM

OK = Answer(x=1)


class Sleeps:
    """Stands in for asyncio.sleep: records the waits instead of waiting."""

    def __init__(self):
        self.waits: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.waits.append(seconds)


def make(script, sleeps=None, **options):
    inner = FakeLLM(script)
    sleeps = sleeps or Sleeps()
    return RetryingLLM(inner, sleep=sleeps, **options), inner, sleeps


def call(llm):
    return asyncio.run(llm.generate_structured(system="S", user="U", schema=Answer))


def test_a_good_call_passes_through_without_waiting():
    llm, inner, sleeps = make([OK])

    result = call(llm)

    assert result.parsed == OK and (result.input_tokens, result.output_tokens) == (
        10,
        5,
    )
    assert len(inner.calls) == 1 and sleeps.waits == []


def test_a_rate_limit_waits_as_long_as_the_provider_said_plus_a_margin():
    llm, inner, sleeps = make([LLMRateLimitError("slow", retry_after=7), OK])

    call(llm)

    assert sleeps.waits == [8.0]
    assert len(inner.calls) == 2


def test_failures_without_a_stated_delay_back_off_exponentially():
    llm, _, sleeps = make(
        [LLMTransientError("5xx"), LLMRateLimitError("slow"), OK], max_attempts=3
    )

    call(llm)

    assert sleeps.waits == [2.0, 4.0]


def test_it_gives_up_after_the_last_attempt_with_the_last_error():
    last = LLMTransientError("still down")
    llm, inner, sleeps = make(
        [LLMTransientError("down"), LLMTransientError("down"), last], max_attempts=3
    )

    with pytest.raises(LLMTransientError) as caught:
        call(llm)

    assert caught.value is last
    assert len(inner.calls) == 3 and sleeps.waits == [2.0, 4.0]


@pytest.mark.parametrize(
    "failure",
    [LLMError("rejected"), LLMConfigError("no key"), LLMOutputError("bad shape")],
)
def test_failures_that_would_repeat_are_not_retried(failure):
    llm, inner, sleeps = make([failure, OK])

    with pytest.raises(type(failure)):
        call(llm)

    assert len(inner.calls) == 1 and sleeps.waits == []


def test_a_provider_that_asks_for_a_long_pause_fails_the_job_at_once():
    llm, inner, sleeps = make(
        [LLMRateLimitError("daily limit", retry_after=3600), OK], max_wait=60
    )

    with pytest.raises(LLMRateLimitError):
        call(llm)

    assert len(inner.calls) == 1 and sleeps.waits == []


def test_the_waiting_budget_is_shared_by_all_calls_of_one_job():
    llm, inner, sleeps = make(
        [LLMRateLimitError("slow", retry_after=39), OK]
        + [LLMRateLimitError("slow", retry_after=39), OK],
        max_wait=60,
    )

    call(llm)  # waits 40 of 60
    with pytest.raises(LLMRateLimitError):
        call(llm)  # another 40 would not fit

    assert sleeps.waits == [40.0]


def test_at_least_one_attempt_is_required():
    with pytest.raises(ValueError):
        RetryingLLM(FakeLLM([]), max_attempts=0)
