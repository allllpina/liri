import asyncio

from app.core.exceptions import JobError
from app.db.models import JobDocument
from app.jobs import hello as hello_module
from app.jobs.runner import run_job


class FakeRepo:
    """Just enough of JobRepository, with the same claim semantics."""

    def __init__(self, status: str = "queued"):
        now = "2026-01-01T12:00:00Z"
        self.doc = {
            "_id": "j1",
            "type": "hello",
            "status": status,
            "user_id": 7,
            "project_id": "p1",
            "created_at": now,
            "updated_at": now,
        }

    async def claim(self, job_id: str) -> bool:
        if job_id != "j1" or self.doc["status"] != "queued":
            return False
        self.doc["status"] = "running"
        return True

    async def get_by_id(self, job_id: str):
        return JobDocument.model_validate(self.doc)

    async def update(self, job_id: str, changes: dict) -> bool:
        self.doc.update(changes)
        return True


def run(repo, work, job_id="j1", timeout=5):
    events: list[dict] = []

    async def publish(event: dict) -> None:
        events.append(event)

    asyncio.run(run_job(job_id, repo, publish, work, timeout=timeout))
    return events


def test_a_successful_job_goes_queued_running_succeeded():
    async def work(job, report_progress):
        await report_progress(40)
        return {"answer": 42}

    repo = FakeRepo()
    events = run(repo, work)

    assert [(e["status"], e["progress"]) for e in events] == [
        ("running", 0),
        ("running", 40),
        ("succeeded", 100),
    ]
    assert repo.doc["result"] == {"answer": 42}
    assert repo.doc["finished_at"] is not None
    # the event says who and what, so the API can route it
    assert events[0]["type"] == "job_updated"
    assert events[0]["job_id"] == "j1"
    assert events[0]["user_id"] == 7
    assert events[0]["project_id"] == "p1"


def test_a_failing_job_is_marked_failed_without_leaking_the_error():
    async def work(job, report_progress):
        raise ValueError("secret internal detail")

    repo = FakeRepo()
    events = run(repo, work)  # must not raise

    assert repo.doc["status"] == "failed"
    assert repo.doc["finished_at"] is not None
    assert "secret internal detail" not in repo.doc["error"]
    assert events[-1]["status"] == "failed"
    assert "secret internal detail" not in str(events)


def test_a_job_that_is_not_queued_is_skipped():
    called = []

    async def work(job, report_progress):
        called.append(job.id)
        return {}

    for status in ("running", "succeeded", "failed"):
        repo = FakeRepo(status=status)
        assert run(repo, work) == []
        assert repo.doc["status"] == status
    assert called == []


def test_an_unknown_job_is_skipped():
    async def work(job, report_progress):
        raise AssertionError("must not run")

    assert run(FakeRepo(), work, job_id="missing") == []


def test_hello_reports_progress_and_returns_a_message(monkeypatch):
    monkeypatch.setattr(hello_module, "STEP_DELAY", 0)
    reported: list[int] = []

    async def report_progress(progress: int) -> None:
        reported.append(progress)

    job = JobDocument.model_validate(FakeRepo().doc)
    result = asyncio.run(hello_module.hello(job, report_progress))

    assert reported == [25, 50, 75]
    assert "j1" in result["message"]


def test_a_job_that_runs_too_long_is_stopped_and_marked_failed():
    async def work(job, report_progress):
        await asyncio.sleep(10)  # far longer than the timeout
        return {}

    repo = FakeRepo()
    events = run(repo, work, timeout=0.05)  # must return, not hang

    assert repo.doc["status"] == "failed"
    assert "too long" in repo.doc["error"]
    assert repo.doc["finished_at"] is not None
    assert events[-1]["status"] == "failed"


def test_the_tokens_a_job_spent_are_stored_with_its_result():
    async def work(job, report_progress):
        await report_progress.add_tokens(7, 3)
        await report_progress.add_tokens(1, 1)
        return {}

    repo = FakeRepo()
    run(repo, work)

    assert repo.doc["tokens"] == {"input": 8, "output": 4}


def test_a_job_that_spent_no_tokens_stores_none():
    async def work(job, report_progress):
        return {}

    repo = FakeRepo()
    run(repo, work)

    assert "tokens" not in repo.doc


def test_a_job_error_shows_its_message_and_keeps_the_tokens_spent():
    async def work(job, report_progress):
        await report_progress.add_tokens(5, 2)
        raise JobError("The AI service is busy right now.")

    repo = FakeRepo()
    events = run(repo, work)

    assert events[-1]["status"] == "failed"
    assert events[-1]["error"] == "The AI service is busy right now."
    assert repo.doc["error"] == "The AI service is busy right now."
    assert repo.doc["tokens"] == {"input": 5, "output": 2}


def test_any_other_error_stays_generic_but_keeps_the_tokens_spent():
    async def work(job, report_progress):
        await report_progress.add_tokens(5, 2)
        raise RuntimeError("secret detail: db password")

    repo = FakeRepo()
    run(repo, work)

    assert repo.doc["status"] == "failed"
    assert "secret detail" not in repo.doc["error"]
    assert repo.doc["tokens"] == {"input": 5, "output": 2}


def test_a_job_that_times_out_keeps_the_tokens_spent_so_far():
    async def work(job, report_progress):
        await report_progress.add_tokens(5, 2)
        await asyncio.sleep(10)

    repo = FakeRepo()
    run(repo, work, timeout=0.05)

    assert repo.doc["status"] == "failed"
    assert repo.doc["tokens"] == {"input": 5, "output": 2}
