import asyncio
from datetime import UTC, datetime

import pytest

from app.core.exceptions import JobError, StorageUnavailableError
from app.core.tokens import estimate_tokens
from app.db.models import JobDocument
from app.jobs.documents import PREVIEW_CHARS, document_work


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

    async def __call__(self, progress: int) -> None:
        self.values.append(progress)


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


def run(source: FakeSource, max_tokens: int = 3500, progress: Progress | None = None):
    work = document_work(lambda: source)
    return asyncio.run(work(job(max_tokens), progress or Progress()))


def test_the_result_describes_the_text_of_the_stored_file():
    text = "а" * (PREVIEW_CHARS + 20)
    source, progress = FakeSource(text.encode()), Progress()

    result = run(source, progress=progress)

    assert source.keys == ["documents/1/j1.txt"]
    assert result == {
        "characters": len(text),
        "estimated_tokens": estimate_tokens(text),
        "preview": "а" * PREVIEW_CHARS,
    }
    assert progress.values == [50]


def test_a_document_exactly_at_the_budget_is_accepted_and_one_over_is_not():
    content = b"a" * 30  # estimated as 10 tokens
    assert run(FakeSource(content), max_tokens=10)["estimated_tokens"] == 10
    with pytest.raises(JobError, match="at least 10 tokens, and the limit is 9"):
        run(FakeSource(content), max_tokens=9)


def test_a_storage_failure_tells_the_user_to_upload_again():
    with pytest.raises(JobError, match="upload it again"):
        run(FakeSource(StorageUnavailableError("down")))


def test_an_unusable_file_fails_with_its_reason():
    with pytest.raises(JobError, match="empty"):
        run(FakeSource(b"   "))


def test_a_long_text_is_cut_and_still_refused():
    with pytest.raises(JobError, match="at least 11 tokens"):
        run(FakeSource(b"a" * 1000), max_tokens=10)
