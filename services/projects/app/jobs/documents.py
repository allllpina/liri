"""The "document_to_project" job: the worker's side.

For now it only reads the uploaded file and reports what it found; the graph
that turns the text into a project proposal comes next.
"""

import asyncio
from collections.abc import Callable
from pathlib import PurePosixPath
from typing import Protocol

from app.core.documents import DocumentError
from app.core.exceptions import JobError, StorageUnavailableError
from app.core.tokens import estimate_tokens
from app.db.models import JobDocument
from app.jobs.extraction import read_text
from app.jobs.runner import ReportProgress, Work

PREVIEW_CHARS = 500


class FileSource(Protocol):
    def get(self, key: str) -> bytes: ...


def document_work(create_storage: Callable[[], FileSource]) -> Work:
    async def read_document(job: JobDocument, report_progress: ReportProgress) -> dict:
        if not job.input or not job.file_key:
            raise ValueError(f"Job {job.id} has no input or file")  # our bug

        try:
            content = await asyncio.to_thread(create_storage().get, job.file_key)
        except StorageUnavailableError as exc:
            raise JobError(
                "The uploaded file could not be read. Please upload it again."
            ) from exc
        await report_progress(50)

        limit = job.input["max_tokens"]
        # A token is at most about 3 characters, so a text cut here is still
        # over the limit, and nothing longer is ever read.
        max_chars = limit * 3 + 1
        try:
            text = await read_text(
                content, PurePosixPath(job.file_key).suffix, max_chars
            )
        except DocumentError as exc:
            raise JobError(str(exc)) from exc

        tokens = estimate_tokens(text)
        if tokens > limit:
            raise JobError(
                f"The document is too long for the AI: at least {tokens} tokens, "
                f"and the limit is {limit}. Shorten it or upload a part of it."
            )
        return {
            "characters": len(text),
            "estimated_tokens": tokens,
            "preview": text[:PREVIEW_CHARS],
        }

    return read_document
