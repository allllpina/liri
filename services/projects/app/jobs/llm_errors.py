"""One place that turns model failures into messages for the user."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from app.ai.llm import (
    LLMError,
    LLMOutputError,
    LLMRateLimitError,
    LLMTransientError,
)
from app.core.exceptions import JobError
from app.jobs.runner import ReportProgress


@asynccontextmanager
async def llm_errors_as_job_errors(
    report_progress: ReportProgress,
) -> AsyncGenerator[None]:
    try:
        yield
    except LLMOutputError as exc:
        await report_progress.add_tokens(exc.input_tokens, exc.output_tokens)
        raise JobError(
            "The AI could not produce a usable answer. Please try again."
        ) from exc
    except LLMRateLimitError as exc:
        raise JobError(
            "The AI service is busy right now. Please try again in a few minutes."
        ) from exc
    except LLMTransientError as exc:
        raise JobError(
            "The AI service is temporarily unavailable. Please try again later."
        ) from exc
    except LLMError as exc:  # bad key or settings, a rejected request
        raise JobError("The AI service is not available.") from exc
