"""The worker's "prioritize" job, with a fake model and a fake reporter."""

import asyncio

import pytest

from app.ai.llm import (
    LLMConfigError,
    LLMError,
    LLMOutputError,
    LLMRateLimitError,
    LLMTransientError,
)
from app.ai.prioritization import PrioritizationAnswer, PriorityItem
from app.core.exceptions import JobError
from app.db.models import JobDocument
from app.jobs.prioritize import prioritize_work
from tests.fakes import FakeLLM
from tests.schemas.test_snapshot import snapshot, task


class Reporter:
    def __init__(self):
        self.progress: list[int] = []
        self.tokens: list[tuple[int, int]] = []

    async def __call__(self, progress: int) -> None:
        self.progress.append(progress)

    async def add_tokens(self, input_tokens: int, output_tokens: int) -> None:
        self.tokens.append((input_tokens, output_tokens))


def make_job(with_input: bool = True) -> JobDocument:
    tasks = [task("id-a", name="Fix login"), task("id-b", name="Write docs")]
    return JobDocument.model_validate(
        {
            "_id": "j1",
            "type": "prioritize",
            "user_id": 1,
            "project_id": "proj-1",
            "input": {"snapshot": snapshot(tasks).model_dump()} if with_input else None,
            "created_at": "2026-01-01T12:00:00Z",
            "updated_at": "2026-01-01T12:00:00Z",
        }
    )


def answer() -> PrioritizationAnswer:
    items = [("t1", "high"), ("t2", "low")]
    return PrioritizationAnswer(
        items=[PriorityItem(ref=r, priority=p, reason="because") for r, p in items]
    )


def run(llm_or_factory, job=None, reporter=None):
    factory = llm_or_factory if callable(llm_or_factory) else (lambda: llm_or_factory)
    reporter = reporter or Reporter()
    work = prioritize_work(factory)
    result = asyncio.run(work(job or make_job(), reporter))
    return result, reporter


def test_the_result_is_the_proposal_and_the_tokens_are_reported():
    result, reporter = run(FakeLLM([answer()]))

    assert result["kind"] == "prioritization"
    assert [(i["task_id"], i["task_name"], i["priority"]) for i in result["items"]] == [
        ("id-a", "Fix login", "high"),
        ("id-b", "Write docs", "low"),
    ]
    assert result["skipped_task_ids"] == []
    assert reporter.tokens == [(10, 5)]
    assert reporter.progress == [10, 20, 70, 90]


def test_a_job_without_input_is_a_bug_not_a_message_for_the_user():
    with pytest.raises(ValueError, match="no input"):
        run(FakeLLM([]), job=make_job(with_input=False))


@pytest.mark.parametrize(
    ("failure", "expected"),
    [
        (LLMRateLimitError("slow", retry_after=5), "busy right now"),
        (LLMTransientError("down"), "temporarily unavailable"),
        (LLMError("rejected"), "not available"),
    ],
)
def test_a_provider_failure_becomes_a_message_for_the_user(failure, expected):
    with pytest.raises(JobError, match=expected) as caught:
        run(FakeLLM([failure]))

    assert caught.value.__cause__ is failure  # the real reason stays in the log


def test_a_model_that_cannot_be_created_fails_the_job_not_the_task():
    def broken():
        raise LLMConfigError("LLM_PROVIDER=groq needs these settings: GROQ_API_KEY")

    work = prioritize_work(broken)  # nothing is created yet

    with pytest.raises(JobError, match="not available"):
        asyncio.run(work(make_job(), Reporter()))


def test_the_settings_problem_is_not_shown_to_the_user():
    def broken():
        raise LLMConfigError("LLM_PROVIDER=groq needs these settings: GROQ_API_KEY")

    with pytest.raises(JobError) as caught:
        run(broken)

    assert "GROQ_API_KEY" not in str(caught.value)


def test_unusable_answers_fail_the_job_but_their_tokens_are_reported():
    bad = LLMOutputError("bad", input_tokens=7, output_tokens=3)
    reporter = Reporter()

    with pytest.raises(JobError, match="usable answer"):
        run(FakeLLM([bad, bad, bad]), reporter=reporter)

    assert reporter.tokens == [(21, 9)]
