import asyncio
from datetime import UTC, datetime, timedelta

from app.db.models import JobDocument
from app.jobs.reaper import reap_stuck_jobs

NOW = datetime(2026, 6, 1, 12, 0, tzinfo=UTC)


def job(job_id: str, status: str, error: str) -> JobDocument:
    return JobDocument.model_validate(
        {
            "_id": job_id,
            "type": "hello",
            "status": status,
            "user_id": 7,
            "error": error,
            "created_at": NOW,
            "updated_at": NOW,
        }
    )


class FakeRepo:
    def __init__(self, interrupted=(), expired=()):
        self.answers = {"running": list(interrupted), "queued": list(expired)}
        self.calls: list[tuple[str, datetime, str]] = []

    async def fail_stale(self, status, *, before, error):
        self.calls.append((status, before, error))
        return self.answers[status]


def reap(repo):
    events: list[dict] = []

    async def publish(event: dict) -> None:
        events.append(event)

    count = asyncio.run(
        reap_stuck_jobs(
            repo,
            publish,
            running_timeout=timedelta(minutes=7),
            queue_ttl=timedelta(hours=1),
            now=NOW,
        )
    )
    return count, events


def test_the_reaper_uses_one_threshold_per_status():
    repo = FakeRepo()
    reap(repo)

    thresholds = {status: before for status, before, _ in repo.calls}
    assert thresholds["running"] == NOW - timedelta(minutes=7)
    assert thresholds["queued"] == NOW - timedelta(hours=1)


def test_every_reaped_job_is_announced_to_its_owner():
    repo = FakeRepo(
        interrupted=[job("a", "failed", "interrupted")],
        expired=[job("b", "failed", "not picked up")],
    )

    count, events = reap(repo)

    assert count == 2
    assert [(e["job_id"], e["status"], e["user_id"]) for e in events] == [
        ("a", "failed", 7),
        ("b", "failed", 7),
    ]


def test_nothing_to_reap_means_no_events():
    count, events = reap(FakeRepo())
    assert (count, events) == (0, [])
