from pathlib import Path
from typing import ClassVar, Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]
_ENV_FILE_CONFIG = SettingsConfigDict(
    env_file=BASE_DIR / ".env",
    env_file_encoding="utf-8",
    extra="ignore",
)

LlmProvider = Literal["groq", "google"]
GroqStructuredMethod = Literal["function_calling", "json_schema", "json_mode"]
ReasoningEffort = Literal["low", "medium", "high"]


class _MongoSettings(BaseSettings):
    """The MongoDB connection: shared by the API and the worker."""

    database_host: str
    database_port: int
    database_name: SecretStr
    database_user: SecretStr | None = None  # None = connect without authentication
    database_password: SecretStr | None = None


class S3Settings(BaseSettings):
    """Object storage (any S3-compatible server): the API writes, the worker reads."""

    s3_endpoint_url: str
    s3_access_key: SecretStr
    s3_secret_key: SecretStr
    s3_bucket: str = "liri-documents"
    s3_region: str = "us-east-1"


class Settings(_MongoSettings, S3Settings):
    frontend_url: str

    jwt_key: SecretStr
    algorithm: ClassVar[str] = "HS256"

    redis_url: SecretStr  # contains the password: redis://:<password>@redis:6379/0

    log_level: str = "INFO"

    # The most a project snapshot may cost a model, in estimated tokens. The default
    # fits Groq's free tier (8K tokens per minute, shared by input and output).
    ai_input_max_tokens: int = 3500

    # AI jobs allowed per day (UTC), per user and in total. The total protects the
    # provider's own daily limit (Groq's free tier: 100 requests a day).
    ai_jobs_per_user_per_day: int = 10
    ai_jobs_per_day: int = 50

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


class WorkerSettings(_MongoSettings, S3Settings):
    """What the ai_worker container needs, and nothing more: it does not get the
    JWT key, the frontend URL or the Google keys of the API."""

    redis_url: SecretStr
    log_level: str = "INFO"

    # How long a job may run before the worker stops it.
    job_timeout_seconds: int = 600

    # How long a job may wait in the queue before it is given up on.
    job_queue_ttl_seconds: int = 3600

    # Start rate of tasks for this worker (Celery syntax: "30/m", "2/s").
    job_rate_limit: str = "30/m"

    # How often the worker looks for jobs that were left behind.
    job_reap_interval_seconds: int = 60

    # The language model. Only the worker talks to it, and only the selected
    # provider needs its key and model (checked by app.ai.factory.create_llm,
    # so jobs that need no model, like "hello", run without any LLM settings).
    llm_provider: LlmProvider = "groq"
    llm_timeout_seconds: float = 60

    # Calls per request when the provider fails in a way that may pass (429, 5xx),
    # and the most one job may spend waiting between them. A provider that asks
    # for a longer pause fails the job at once.
    llm_max_attempts: int = 3
    llm_max_wait_seconds: float = 60

    # The provider's limit (Groq free: 8000 for gpt-oss-20b); 0 = do not pace.
    llm_tokens_per_minute: int = 8000

    # Reasoning models spend part of this budget on thinking, so keep it generous.
    llm_max_output_tokens: int = 2048

    # How much the model thinks before answering. Thinking tokens are billed and
    # counted against the limits, and Gemini 4 thinks "high" unless told otherwise.
    llm_reasoning_effort: ReasoningEffort = "low"
    groq_api_key: SecretStr | None = None
    groq_model: str | None = None

    # How Groq is asked for structured output. json_schema runs in strict mode
    # (constrained decoding) on openai/gpt-oss-20b and -120b; other models may
    # need another method, so this is configurable.
    groq_structured_method: GroqStructuredMethod = "json_schema"
    google_ai_api_key: SecretStr | None = None
    google_model: str | None = None

    model_config = _ENV_FILE_CONFIG


def get_settings() -> Settings:
    settings = Settings()  # type: ignore[call-arg]
    return settings


def get_worker_settings() -> WorkerSettings:
    return WorkerSettings()  # type: ignore[call-arg]
