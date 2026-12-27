"""The "prioritize" job: the worker's side of AI prioritization."""

import logging
from collections.abc import Callable

from app.ai.llm import (
    LLMClient,
)
from app.ai.prioritization import run_prioritization
from app.db.models import JobDocument
from app.jobs.llm_errors import llm_errors_as_job_errors
from app.jobs.runner import ReportProgress, Work

logger = logging.getLogger(__name__)


def prioritize_work(create_llm: Callable[[], LLMClient]) -> Work:
    """The work of a "prioritize" job. `create_llm` is called inside the job, so
    a configuration problem fails this job instead of the task around it."""

    async def prioritize(job: JobDocument, report_progress: ReportProgress) -> dict:
        if not job.input:
            raise ValueError(
                f"Job {job.id} has no input"
            )  # a bug of ours, not the model's

        async with llm_errors_as_job_errors(report_progress):
            run = await run_prioritization(
                job.input, create_llm(), report_progress=report_progress
            )

        await report_progress.add_tokens(run.input_tokens, run.output_tokens)
        logger.info(
            "Job %s: %d attempt(s), %d input and %d output tokens",
            job.id,
            run.attempts,
            run.input_tokens,
            run.output_tokens,
        )
        return run.proposal.model_dump()

    return prioritize
