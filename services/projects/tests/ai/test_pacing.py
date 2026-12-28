import asyncio

import pytest

from app.ai.factory import PLAN_MAX_OUTPUT_TOKENS, create_document_llms
from app.ai.llm import LLMOutputError
from app.ai.pacing import PacedLLM, TokenPacer
from tests.ai.helpers import Answer, make_settings
from tests.fakes import FakeLLM


class FakeTime:
    """A clock that only moves when somebody sleeps (or a test says so)."""

    def __init__(self):
        self.now = 0.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def make_pacer(per_minute: int = 6000):  # 100 tokens a second
    clock = FakeTime()
    return TokenPacer(per_minute, clock=clock, sleep=clock.sleep), clock


def wait(pacer: TokenPacer, tokens: int) -> None:
    asyncio.run(pacer.wait_for(tokens))


def test_a_call_that_fits_does_not_wait():
    pacer, clock = make_pacer()
    pacer.record(4000)
    wait(pacer, 2000)
    assert clock.sleeps == []


def test_a_call_that_does_not_fit_waits_until_it_does():
    pacer, clock = make_pacer()
    pacer.record(4000)
    wait(pacer, 3000)
    assert clock.sleeps == [10.0]


def test_the_allowance_refills_with_time():
    pacer, clock = make_pacer()
    pacer.record(6000)
    clock.now += 45  # 4500 tokens back
    wait(pacer, 5000)
    assert clock.sleeps == [5.0]


def test_a_call_bigger_than_the_allowance_waits_only_for_a_full_one():
    pacer, clock = make_pacer()
    wait(pacer, 9000)  # nothing spent: go at once
    pacer.record(3000)
    wait(pacer, 9000)
    assert clock.sleeps == [30.0]


def test_zero_switches_the_pacing_off():
    pacer, clock = make_pacer(per_minute=0)
    pacer.record(10**6)
    wait(pacer, 10**6)
    assert clock.sleeps == []


def ask(llm: PacedLLM, system: str = "s", user: str = "u"):
    return asyncio.run(llm.generate_structured(system=system, user=user, schema=Answer))


def test_the_request_and_the_room_for_the_answer_are_both_counted():
    pacer, clock = make_pacer()
    fake = FakeLLM([Answer(x=1), Answer(x=2)], input_tokens=3000, output_tokens=1000)
    llm = PacedLLM(fake, pacer, max_output_tokens=1500)

    ask(llm)
    assert clock.sleeps == []
    ask(llm, user="u" * 4000)  # ~1000 tokens of request + 1500 of room

    # 4000 spent + about 2500 needed > 6000: a wait of a few seconds
    assert len(clock.sleeps) == 1 and 4 < clock.sleeps[0] < 7


def test_tokens_of_an_unusable_answer_count_too():
    pacer, clock = make_pacer()
    llm = PacedLLM(FakeLLM([LLMOutputError("bad", 5000, 1000)]), pacer, 10)

    with pytest.raises(LLMOutputError):
        ask(llm)
    wait(pacer, 1000)

    assert clock.sleeps == [10.0]


def test_the_two_models_of_a_document_share_the_allowance_and_differ_in_room():
    extract, plan = create_document_llms(make_settings(llm_tokens_per_minute=1234))

    assert extract._pacer is plan._pacer
    assert extract.inner.inner._model.max_tokens == 2048
    assert plan.inner.inner._model.max_tokens == PLAN_MAX_OUTPUT_TOKENS
