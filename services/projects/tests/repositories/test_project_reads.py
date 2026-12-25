"""Reading a whole project's boards or tasks in one query."""

import asyncio

from app.db.client import create_mongo_client
from app.repositories import BoardRepository, TaskRepository
from tests.conftest import MONGO_HOST, MONGO_PORT, TEST_DB_NAME


def _board(board_id: str, project_id: str) -> dict:
    return {
        "_id": board_id,
        "project_id": project_id,
        "page_id": f"page-of-{project_id}",
        "name": board_id,
        "description": "",
    }


def _task(task_id: str, project_id: str, board_id: str) -> dict:
    return {
        "_id": task_id,
        "project_id": project_id,
        "board_id": board_id,
        "name": task_id,
        "description": "",
        "collaborators": [],
        "status": "not_done",
        "tags": [],
        "custom_fields": [],
    }


def with_db(scenario):
    """Runs `scenario(db)` with a client created inside the event loop."""

    async def main():
        client = create_mongo_client(MONGO_HOST, MONGO_PORT, TEST_DB_NAME)
        try:
            return await scenario(client.get_database(TEST_DB_NAME))
        finally:
            client.close()

    return asyncio.run(main())


def test_boards_of_a_project_are_read_without_the_boards_of_others():
    async def scenario(db):
        repo = BoardRepository(db)
        await repo.create(_board("b1", "p1"))
        await repo.create(_board("b2", "p1"))
        await repo.create(_board("b3", "p2"))
        return [b.id for b in await repo.get_by_project_id("p1")]

    assert sorted(with_db(scenario)) == ["b1", "b2"]


def test_tasks_of_a_project_are_read_across_its_boards_only():
    async def scenario(db):
        repo = TaskRepository(db)
        await repo.create(_task("t1", "p1", "b1"))
        await repo.create(_task("t2", "p1", "b2"))
        await repo.create(_task("t3", "p2", "b3"))
        return [t.id for t in await repo.get_by_project_id("p1")]

    assert sorted(with_db(scenario)) == ["t1", "t2"]


def test_a_project_without_boards_or_tasks_reads_as_empty():
    async def scenario(db):
        return (
            await BoardRepository(db).get_by_project_id("nothing"),
            await TaskRepository(db).get_by_project_id("nothing"),
        )

    assert with_db(scenario) == ([], [])
