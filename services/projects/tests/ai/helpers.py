from pydantic import BaseModel

from app.core.config import WorkerSettings


class Answer(BaseModel):
    """A tiny output schema for the provider tests."""

    x: int


def make_settings(**overrides) -> WorkerSettings:
    """Worker settings that ignore any local .env file."""
    values = {
        "database_host": "localhost",
        "database_port": 27017,
        "database_name": "test",
        "redis_url": "redis://localhost:6379/15",
        "groq_api_key": "test-groq-key",
        "groq_model": "openai/gpt-oss-20b",
        "google_ai_api_key": "test-google-key",
        "google_model": "gemini-4-hydrogen",
    }
    values.update(overrides)
    return WorkerSettings(_env_file=None, **values)
