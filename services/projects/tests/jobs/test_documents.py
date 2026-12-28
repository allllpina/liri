import asyncio
from datetime import UTC, datetime

import pytest

from app.ai.llm import LLMOutputError, LLMRateLimitError
from app.ai.planning import (
    BoardOutline,
    BoardTasks,
    OutlineAnswer,
    PageOutline,
    TaskAnswer,
    TasksAnswer,
)
from app.ai.requirements import LINE_LIMIT, RequirementItem, RequirementsAnswer
from app.core.exceptions import JobError, StorageUnavailableError
from app.core.tokens import estimate_tokens
from app.db.models import JobDocument
from app.jobs.documents import PREVIEW_CHARS, document_work
from tests.fakes import FakeLLM


class FakeSource:
    def __init__(self, content: bytes | Exception):
        self.content = content
        self.keys: list[str] = []

    def get(self, key: str) -> bytes:
        self.keys.append(key)
        if isinstance(self.content, Exception):
            raise self.content
        return self.content


class Progress:
    def __init__(self):
        self.values: list[int] = []
        self.tokens: list[tuple[int, int]] = []

    async def __call__(self, progress: int) -> None:
        self.values.append(progress)

    async def add_tokens(self, input_tokens: int, output_tokens: int) -> None:
        self.tokens.append((input_tokens, output_tokens))


def found(*lines: int) -> RequirementsAnswer:
    return RequirementsAnswer(
        requirements=[RequirementItem(text="Need", lines=[n]) for n in lines]
    )


def outline() -> OutlineAnswer:
    board = BoardOutline(name="Board", requirements=["r1"])
    return OutlineAnswer(
        project_name="P",
        project_description="",
        pages=[PageOutline(name="Page", boards=[board])],
    )


def tasks() -> TasksAnswer:
    task = TaskAnswer(name="Do it", description="d", tags=[], requirements=["r1"])
    return TasksAnswer(boards=[BoardTasks(board="b1", tasks=[task])])


def job(max_tokens: int = 3500) -> JobDocument:
    now = datetime.now(UTC)
    return JobDocument(
        id="j1",
        type="document_to_project",
        user_id=1,
        file_key="documents/1/j1.txt",
        input={"max_tokens": max_tokens},
        created_at=now,
        updated_at=now,
    )


def run(
    source: FakeSource,
    max_tokens: int = 3500,
    progress: Progress | None = None,
    llm: FakeLLM | None = None,
):
    llm = llm or FakeLLM([found(1), outline(), tasks()])
    work = document_work(lambda: source, lambda: llm)
    return asyncio.run(work(job(max_tokens), progress or Progress()))


def test_the_result_describes_the_text_of_the_stored_file():
    text = "а" * (PREVIEW_CHARS + 20)
    source, progress = FakeSource(text.encode()), Progress()

    result = run(source, progress=progress)

    assert result == {
        "kind": "project_proposal",
        "plan": {
            "name": "P",
            "description": "",
            "pages": [
                {
                    "name": "Page",
                    "boards": [
                        {
                            "name": "Board",
                            "tasks": [
                                {
                                    "name": "Do it",
                                    "description": "d",
                                    "tags": [],
                                    "requirement_ids": ["r1"],
                                }
                            ],
                        }
                    ],
                }
            ],
        },
        "uncovered_requirement_ids": [],
        "characters": len(text),
        "estimated_tokens": estimate_tokens(text),
        "preview": "а" * PREVIEW_CHARS,
        "requirements": [{"id": "r1", "text": "Need", "quote": "а" * LINE_LIMIT}],
    }
    assert progress.values == [10, 20, 30, 50, 55, 60]
    assert progress.tokens == [(10, 5), (20, 10)]


def test_a_document_exactly_at_the_budget_is_accepted_and_one_over_is_not():
    content = b"a" * 40  # estimated as 10 tokens
    assert run(FakeSource(content), max_tokens=10)["estimated_tokens"] == 10
    with pytest.raises(
        JobError, match="about 36 characters of English text or 13 of Cyrillic"
    ):
        run(FakeSource(content), max_tokens=9)


def test_a_storage_failure_tells_the_user_to_upload_again():
    with pytest.raises(JobError, match="upload it again"):
        run(FakeSource(StorageUnavailableError("down")))


def test_an_unusable_file_fails_with_its_reason():
    with pytest.raises(JobError, match="empty"):
        run(FakeSource(b"   "))


def test_a_long_text_is_cut_and_still_refused():
    with pytest.raises(JobError, match="too long"):
        run(FakeSource(b"a" * 1000), max_tokens=10)


def test_a_document_without_requirements_says_so_and_still_counts_the_tokens():
    progress = Progress()
    with pytest.raises(JobError, match="No project requirements"):
        run(FakeSource(b"Hello"), progress=progress, llm=FakeLLM([found()]))
    assert progress.tokens == [(10, 5)]


def test_a_refused_document_never_reaches_the_model():
    llm = FakeLLM([])
    with pytest.raises(JobError, match="too long"):
        run(FakeSource(b"a" * 100), max_tokens=10, llm=llm)
    assert llm.calls == []


def test_a_busy_model_is_explained_to_the_user():
    with pytest.raises(JobError, match="busy"):
        run(FakeSource(b"text"), llm=FakeLLM([LLMRateLimitError("429")]))


def test_an_english_specification_of_eleven_thousand_characters_fits():
    # The size of a real document that the first, rougher estimate refused.
    text = b"The system shall work. " * 488  # 11,224 characters
    assert run(FakeSource(text))["characters"] > 11_000


def test_a_failed_plan_keeps_the_tokens_of_both_stages():
    progress = Progress()
    llm = FakeLLM([found(1), LLMOutputError("bad", 7, 3), LLMOutputError("bad", 7, 3)])
    with pytest.raises(JobError, match="usable answer"):
        run(FakeSource(b"text"), progress=progress, llm=llm)
    assert progress.tokens == [(10, 5), (14, 6)]
