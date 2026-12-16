from pathlib import Path
from typing import ClassVar

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    google_client_id: SecretStr
    google_client_secret: SecretStr

    jwt_key: SecretStr
    algorithm: ClassVar[str] = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 30
    # The path the BROWSER sees (nginx serves the auth service under /auth).
    refresh_cookie_path: str = "/auth"
    cookie_secure: bool = False  # set COOKIE_SECURE=true when served over HTTPS

    frontend_url: str

    session_middleware_secret: SecretStr

    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        # change to env_file=".env"
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


def get_settings() -> Settings:
    settings = Settings()
    return settings


class DatabaseSettings(BaseSettings):
    """Everything needed to reach PostgreSQL.

    A separate class so that jobs that only touch the database (migrations) do
    not need the JWT key or the Google secrets.
    """

    postgres_user: SecretStr
    postgres_password: SecretStr
    postgres_db: SecretStr
    postgres_host: str
    postgres_port: int

    sql_echo: bool = False  # set SQL_ECHO=true in .env to log every query

    @property
    def database_url(self) -> URL:
        # URL.create escapes special characters in the password for us
        return URL.create(
            drivername="postgresql+asyncpg",
            username=self.postgres_user.get_secret_value(),
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db.get_secret_value(),
        )

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


def get_database_settings() -> DatabaseSettings:
    return DatabaseSettings()
