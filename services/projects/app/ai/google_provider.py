"""Google AI Studio through langchain-google-genai."""

from typing import Any

import httpx
from langchain_core.exceptions import (
    LangChainException,
    ModelConnectionError,
    ModelRateLimitError,
    ModelTimeoutError,
)
from langchain_google_genai import ChatGoogleGenerativeAI

from app.ai.langchain_client import LangChainLLM, parse_retry_after
from app.ai.llm import LLMError, LLMRateLimitError, LLMTransientError
from app.core.config import WorkerSettings


def _retry_delay(cause: BaseException | None) -> float | None:
    """Google puts the delay in error.details[] as a RetryInfo with "retryDelay"."""
    body = getattr(cause, "details", None)
    if not isinstance(body, dict):
        return None
    error = body.get("error")
    for detail in error.get("details", []) if isinstance(error, dict) else []:
        if isinstance(detail, dict) and "retryDelay" in detail:
            return parse_retry_after(detail["retryDelay"])
    return None


def translate_google_error(exc: Exception) -> LLMError | None:
    if isinstance(exc, ModelRateLimitError):
        return LLMRateLimitError(
            "Google AI rate limit reached", retry_after=_retry_delay(exc.__cause__)
        )
    # Connection failures reach us as plain httpx errors, not wrapped by LangChain.
    if isinstance(exc, ModelTimeoutError | ModelConnectionError | httpx.TransportError):
        return LLMTransientError("Could not reach Google AI")
    if isinstance(exc, LangChainException):
        status = getattr(exc.__cause__, "code", None)
        if isinstance(status, int) and status >= 500:
            return LLMTransientError(f"Google AI failed (HTTP {status})")
        return LLMError("Google AI rejected the request")
    return None


def create_google_llm(
    settings: WorkerSettings, *, client_args: dict[str, Any] | None = None
) -> LangChainLLM:
    """`client_args` is for tests: they plug in a fake HTTP transport."""
    assert (
        settings.google_model and settings.google_ai_api_key
    )  # checked by the factory
    # Temperature is not set: langchain-google-genai leaves it out for Gemini 3+
    # models, which are tuned for their default.
    model = ChatGoogleGenerativeAI(
        model=settings.google_model,
        api_key=settings.google_ai_api_key,
        max_output_tokens=settings.llm_max_output_tokens,
        reasoning_effort=settings.llm_reasoning_effort,
        timeout=settings.llm_timeout_seconds,
        max_retries=0,  # retries are ours: they must respect the delay and the job timeout
        client_args=client_args,
    )
    return LangChainLLM(model, translate_error=translate_google_error)
