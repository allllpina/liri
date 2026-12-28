"""Groq through langchain-groq."""

from typing import Any

import groq
from langchain_groq import ChatGroq

from app.ai.langchain_client import LangChainLLM, parse_retry_after
from app.ai.llm import LLMError, LLMOutputError, LLMRateLimitError, LLMTransientError
from app.core.config import WorkerSettings


def translate_groq_error(exc: Exception) -> LLMError | None:
    if isinstance(exc, groq.RateLimitError):
        return LLMRateLimitError(
            "Groq rate limit reached",
            retry_after=parse_retry_after(exc.response.headers.get("retry-after")),
        )
    if isinstance(exc, groq.APIConnectionError):  # includes timeouts
        return LLMTransientError("Could not reach Groq")
    if isinstance(exc, groq.BadRequestError) and "json_validate_failed" in str(exc):
        # The request was fine, the answer was not: typically cut off by the
        # output limit (reasoning counts towards it). Worth asking again.
        return LLMOutputError("Groq: the answer was not valid JSON")
    if isinstance(exc, groq.APIStatusError):
        if exc.status_code >= 500 or exc.status_code == 408:
            return LLMTransientError(f"Groq failed (HTTP {exc.status_code})")
        return LLMError(f"Groq rejected the request (HTTP {exc.status_code})")
    if isinstance(exc, groq.APIError):
        return LLMError("Groq call failed")
    return None


def create_groq_llm(
    settings: WorkerSettings, *, http_async_client: Any | None = None
) -> LangChainLLM:
    """`http_async_client` is for tests: they plug in a fake HTTP transport."""
    assert settings.groq_model and settings.groq_api_key  # checked by the factory
    model = ChatGroq(
        model=settings.groq_model,
        api_key=settings.groq_api_key,
        temperature=0,
        reasoning_effort=settings.llm_reasoning_effort,
        max_tokens=settings.llm_max_output_tokens,
        timeout=settings.llm_timeout_seconds,
        max_retries=0,  # retries are ours: they must respect Retry-After and the job timeout
        http_async_client=http_async_client,
    )
    options: dict[str, Any] = {"method": settings.groq_structured_method}
    if settings.groq_structured_method == "json_schema":
        options["strict"] = True  # honoured by gpt-oss models, ignored by others
    return LangChainLLM(
        model, translate_error=translate_groq_error, structured_options=options
    )
