"""The "document_to_project" job: the worker's side.

Reads the uploaded file, validates its size, and extracts structured
requirements via LLM.
"""

import asyncio
import logging
from collections.abc import Callable
from pathlib import PurePosixPath
from typing import Protocol

from app.ai.llm import LLMClient
from app.ai.planning import plan_project
from app.ai.requirements import extract_requirements
from app.core.documents import DocumentError
from app.core.exceptions import JobError, StorageUnavailableError
from app.core.tokens import (
    ASCII_CHARS_PER_TOKEN,
    OTHER_CHARS_PER_TOKEN,
    estimate_tokens,
)
from app.db.models import JobDocument
from app.jobs.extraction import read_text
from app.jobs.llm_errors import llm_errors_as_job_errors
from app.jobs.runner import ReportProgress, Work

logger = logging.getLogger(__name__)

PREVIEW_CHARS = 500


class FileSource(Protocol):
    def get(self, key: str) -> bytes: ...


def document_work(
    create_storage: Callable[[], FileSource],
    create_llms: Callable[[], tuple[LLMClient, LLMClient]],
) -> Work:
    async def analyze_document(
        job: JobDocument, report_progress: ReportProgress
    ) -> dict:
        if not job.input or not job.file_key:
            raise ValueError(f"Job {job.id} has no input or file")  # our bug

        try:
            content = await asyncio.to_thread(create_storage().get, job.file_key)
        except StorageUnavailableError as exc:
            raise JobError(
                "The uploaded file could not be read. Please upload it again."
            ) from exc
        await report_progress(10)

        limit = job.input["max_tokens"]
        # A token is at most about 3 characters, so a text cut here is still
        # over the limit, and nothing longer is ever read.
        # No text of this length fits the budget, so nothing longer is ever read.
        max_chars = limit * ASCII_CHARS_PER_TOKEN + 1
        try:
            text = await read_text(
                content, PurePosixPath(job.file_key).suffix, max_chars
            )
        except DocumentError as exc:
            raise JobError(str(exc)) from exc

        tokens = estimate_tokens(text)
        if tokens > limit:
            # No count of "your" tokens: the text may have been cut while reading.
            raise JobError(
                "The document is too long for the AI: the limit is about "
                f"{limit * ASCII_CHARS_PER_TOKEN:,} characters of English text or "
                f"{int(limit * OTHER_CHARS_PER_TOKEN):,} of Cyrillic. "
                "Shorten it or upload a part of it."
            )

        await report_progress(20)
        async with llm_errors_as_job_errors(report_progress):
            extract_llm, plan_llm = create_llms()
            run = await extract_requirements(
                text, extract_llm, report_progress=report_progress
            )
        await report_progress.add_tokens(run.input_tokens, run.output_tokens)
        logger.info(
            "Job %s, requirements: %d found, %d attempt(s), %d input and %d output tokens",
            job.id,
            len(run.requirements),
            run.attempts,
            run.input_tokens,
            run.output_tokens,
        )
        if not run.requirements:
            raise JobError("No project requirements were found in this document.")

        async with llm_errors_as_job_errors(report_progress):
            planned = await plan_project(
                run.requirements, plan_llm, report_progress=report_progress
            )
        await report_progress.add_tokens(planned.input_tokens, planned.output_tokens)
        logger.info(
            "Job %s, plan: %d of %d requirements covered, %d attempt(s), "
            "retried because %s, %d input and %d output tokens",
            job.id,
            len(run.requirements) - len(planned.uncovered),
            len(run.requirements),
            planned.attempts,
            planned.retried_because,
            planned.input_tokens,
            planned.output_tokens,
        )
        return {
            "kind": "project_proposal",
            "characters": len(text),
            "estimated_tokens": tokens,
            "preview": text[:PREVIEW_CHARS],
            "requirements": [item.model_dump() for item in run.requirements],
            "plan": planned.plan.model_dump(),
            "uncovered_requirement_ids": planned.uncovered,
        }

    return analyze_document
