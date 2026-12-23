"""Picks the model provider from the settings (LLM_PROVIDER=groq|google)."""

from app.ai.llm import LLMClient, LLMConfigError
from app.ai.retry import RetryingLLM
from app.core.config import WorkerSettings


def _require(provider: str, **values: object) -> None:
    missing = [name.upper() for name, value in values.items() if not value]
    if missing:
        raise LLMConfigError(
            f"LLM_PROVIDER={provider} needs these settings: {', '.join(missing)}"
        )


def create_llm(settings: WorkerSettings) -> LLMClient:
    """The model a job uses: the chosen provider, retrying failures that may pass.

    Call it once per job: the waiting budget belongs to the instance."""
    return RetryingLLM(
        create_provider_llm(settings),
        max_attempts=settings.llm_max_attempts,
        max_wait=settings.llm_max_wait_seconds,
    )


def create_provider_llm(settings: WorkerSettings) -> LLMClient:
    # The provider modules are imported here, not at the top: the worker loads
    # only the SDK it uses, which keeps its memory and start-up time down.
    if settings.llm_provider == "groq":
        _require(
            "groq", groq_api_key=settings.groq_api_key, groq_model=settings.groq_model
        )
        from app.ai.groq_provider import create_groq_llm

        return create_groq_llm(settings)

    _require(
        "google",
        google_ai_api_key=settings.google_ai_api_key,
        google_model=settings.google_model,
    )
    from app.ai.google_provider import create_google_llm

    return create_google_llm(settings)
