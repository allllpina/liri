"""The "document_to_project" job: the worker's side.

For now it only reads the uploaded file and reports what it found; the graph
that turns the text into a project proposal comes next.
"""

import asyncio
from collections.abc import Callable
from typing import Protocol

from app.core.documents import DocumentError, extract_text
from app.core.exceptions import JobError, StorageUnavailableError
from app.core.tokens import estimate_tokens
from app.db.models import JobDocument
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

        try:
            text = extract_text(content)
        except DocumentError as exc:
            raise JobError(str(exc)) from exc

        tokens = estimate_tokens(text)
        limit = job.input["max_tokens"]
        if tokens > limit:
            raise JobError(
                f"The document is too long for the AI: about {tokens} tokens, "
                f"and the limit is {limit}. Shorten it or upload a part of it."
            )
        return {
            "characters": len(text),
            "estimated_tokens": tokens,
            "preview": text[:PREVIEW_CHARS],
        }

    return read_document
