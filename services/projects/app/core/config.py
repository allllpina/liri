from pathlib import Path
from typing import ClassVar

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]
_ENV_FILE_CONFIG = SettingsConfigDict(
    env_file=BASE_DIR / ".env",
    env_file_encoding="utf-8",
    extra="ignore",
)


class _MongoSettings(BaseSettings):
    """The MongoDB connection: shared by the API and the worker."""

    database_host: str
    database_port: int
    database_name: SecretStr
    database_user: SecretStr | None = None  # None = connect without authentication
    database_password: SecretStr | None = None


class Settings(_MongoSettings):
    frontend_url: str

    jwt_key: SecretStr
    algorithm: ClassVar[str] = "HS256"

    redis_url: SecretStr  # contains the password: redis://:<password>@redis:6379/0

    google_ai_api_key: SecretStr
    google_model: str

    log_level: str = "INFO"

    # Object storage (any S3-compatible server)
    s3_endpoint_url: str
    s3_access_key: SecretStr
    s3_secret_key: SecretStr
    s3_bucket: str = "liri-documents"
    s3_region: str = "us-east-1"

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


class WorkerSettings(_MongoSettings):
    """What the ai_worker container needs, and nothing more: it does not get the
    JWT key, the frontend URL or the Google keys of the API."""

    redis_url: SecretStr
    log_level: str = "INFO"
    # How long a job may run before the worker stops it.
    job_timeout_seconds: int = 300
    # How long a job may wait in the queue before it is given up on.
    job_queue_ttl_seconds: int = 3600
    # Start rate of tasks for this worker (Celery syntax: "30/m", "2/s").
    job_rate_limit: str = "30/m"
    # How often the worker looks for jobs that were left behind.
    job_reap_interval_seconds: int = 60

    model_config = _ENV_FILE_CONFIG


def get_settings() -> Settings:
    settings = Settings()  # type: ignore[call-arg]
    return settings


def get_worker_settings() -> WorkerSettings:
    return WorkerSettings()  # type: ignore[call-arg]
