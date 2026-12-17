from datetime import UTC, datetime

from app.db.models import JobDocument


def test_job_document_defaults_and_utc():
    naive = datetime(2026, 1, 1, 12, 0)  # what Mongo hands back
    job = JobDocument.model_validate(
        {
            "_id": "j1",
            "type": "hello",
            "user_id": 1,
            "created_at": naive,
            "updated_at": naive,
        }
    )
    assert job.status == "queued"
    assert job.progress == 0
    assert job.tokens.input == 0
    assert job.created_at.tzinfo is UTC
