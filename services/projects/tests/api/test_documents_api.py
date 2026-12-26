import pytest

from app.api.deps import get_file_store, get_job_queue
from app.core.documents import MAX_DOCUMENT_BYTES
from app.core.exceptions import StorageUnavailableError
from app.main import app
from tests.api.test_jobs_api import RecordingQueue


class MemoryFiles:
    def __init__(self):
        self.objects: dict[str, bytes] = {}
        self.fail = False

    def put(self, key: str, data: bytes, content_type: str) -> None:
        if self.fail:
            raise StorageUnavailableError(
                "File storage is unavailable, try again later"
            )
        self.objects[key] = data


@pytest.fixture
def files():
    """Replaces Garage and the Celery queue."""
    store, queue = MemoryFiles(), RecordingQueue()
    app.dependency_overrides[get_file_store] = lambda: store
    app.dependency_overrides[get_job_queue] = lambda: queue
    yield store
    app.dependency_overrides.pop(get_file_store, None)
    app.dependency_overrides.pop(get_job_queue, None)


def upload(client, headers, name="spec.md", content=b"# Plan"):
    return client.post(
        "/documents", headers=headers, files={"file": (name, content, "text/plain")}
    )


def test_an_upload_answers_202_and_only_its_author_reads_the_job(
    client, alice, bob, files
):
    resp = upload(client, alice)

    assert resp.status_code == 202
    assert list(files.objects.values()) == [b"# Plan"]
    url = f"/jobs/{resp.json()['job_id']}"
    job = client.get(url, headers=alice).json()
    assert job["type"] == "document_to_project"
    assert "file_key" not in job and "input" not in job
    assert client.get(url, headers=bob).status_code == 403


def test_an_upload_needs_a_signed_in_user(client, files):
    assert upload(client, {}).status_code in (401, 403)
    assert files.objects == {}


@pytest.mark.parametrize(
    ("name", "content", "status"),
    [
        pytest.param("spec.pdf", b"text", 400, id="wrong_extension"),
        pytest.param("spec.txt", b"", 400, id="empty_file"),
        pytest.param(
            "spec.txt",
            b"a" * (MAX_DOCUMENT_BYTES + 1),
            413,
            id="too_large",
        ),
    ],
)
def test_a_refused_file_gets_a_readable_answer(
    client, alice, files, name, content, status
):
    resp = upload(client, alice, name, content)

    assert resp.status_code == status
    assert isinstance(resp.json()["detail"], str)
    assert files.objects == {}


def test_storage_being_down_answers_503(client, alice, files):
    files.fail = True
    assert upload(client, alice).status_code == 503
