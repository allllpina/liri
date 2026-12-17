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


class Settings(BaseSettings):
    database_host: str
    database_port: int
    database_name: SecretStr

    frontend_url: str

    jwt_key: SecretStr
    algorithm: ClassVar[str] = "HS256"

    redis_url: SecretStr  # contains the password: redis://:<password>@redis:6379/0

    google_ai_api_key: SecretStr
    google_model: str

    database_user: SecretStr | None = None  # None = connect without authentication
    database_password: SecretStr | None = None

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


class WorkerSettings(BaseSettings):
    """What the ai_worker container needs, and nothing more: it does not get the
    JWT key, the Google keys or the database password of the API."""

    redis_url: SecretStr
    log_level: str = "INFO"

    model_config = _ENV_FILE_CONFIG


def get_settings() -> Settings:
    settings = Settings()  # type: ignore[call-arg]
    return settings


def get_worker_settings() -> WorkerSettings:
    return WorkerSettings()  # type: ignore[call-arg]
