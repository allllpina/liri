import asyncio

import pytest

from app.core.tokens import estimate_tokens
from app.services.exceptions import InputTooLargeError, NotFoundError
from app.services.snapshot_service import SnapshotService
from tests.schemas.test_snapshot import board, page, project, task


class Repo:
    """Answers like a repository, and counts the queries it receives."""

    def __init__(self, found):
        self.found = found
        self.queries = 0

    async def get_by_id(self, _id):
        self.queries += 1
        return self.found

    async def get_by_project_id(self, _id):
        self.queries += 1
        return self.found


def make_service(max_tokens=10_000, tasks=None, proj=...):
    tasks = [task("t1"), task("t2")] if tasks is None else tasks
    repos = {
        "project_repo": Repo(project() if proj is ... else proj),
        "page_repo": Repo([page()]),
        "board_repo": Repo([board(task_ids=[t.id for t in tasks])]),
        "task_repo": Repo(tasks),
    }
    return SnapshotService(max_tokens=max_tokens, **repos), repos


def test_builds_the_snapshot_of_the_whole_project():
    service, _ = make_service()

    snapshot = asyncio.run(service.build("proj-1"))

    assert snapshot.name == "Website"
    assert [t.ref for t in snapshot.tasks()] == ["t1", "t2"]


def test_reads_the_project_with_four_queries_however_big_it_is():
    many = [task(f"t{i}") for i in range(50)]
    service, repos = make_service(tasks=many)

    asyncio.run(service.build("proj-1"))

    assert sum(repo.queries for repo in repos.values()) == 4


def test_an_unknown_project_is_not_found():
    service, _ = make_service(proj=None)

    with pytest.raises(NotFoundError):
        asyncio.run(service.build("missing"))


def test_a_project_over_the_budget_is_refused_and_says_by_how_much():
    big = [task(f"t{i}", name="x" * 100) for i in range(30)]
    service, _ = make_service(max_tokens=500, tasks=big)

    with pytest.raises(InputTooLargeError, match=r"about \d+ tokens, the limit is 500"):
        asyncio.run(service.build("proj-1"))


def test_the_budget_is_checked_against_the_text_the_model_will_read():
    service, _ = make_service()
    snapshot = asyncio.run(service.build("proj-1"))
    exact = estimate_tokens(snapshot.to_prompt_json())

    fits, _ = make_service(max_tokens=exact)
    over, _ = make_service(max_tokens=exact - 1)

    asyncio.run(fits.build("proj-1"))
    with pytest.raises(InputTooLargeError):
        asyncio.run(over.build("proj-1"))
