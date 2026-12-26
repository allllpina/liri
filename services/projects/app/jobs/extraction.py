"""Gets the text of an uploaded file, whatever its format."""

import asyncio
import json
import logging
import sys
from pathlib import Path

from app.core.documents import DocumentError, extract_text

logger = logging.getLogger(__name__)

PARSE_TIMEOUT_SECONDS = 60
# Where `app` can be imported from.
_SERVICE_DIR = Path(__file__).resolve().parents[2]


async def read_text(data: bytes, extension: str, max_chars: int) -> str:
    """The text of the document, cut at `max_chars`. Raises DocumentError."""
    if extension in (".txt", ".md"):
        return extract_text(data)[:max_chars]
    return await _parse_in_a_process(data, extension, max_chars)


async def _parse_in_a_process(data: bytes, extension: str, max_chars: int) -> str:
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "app.jobs.parse_document",
        extension,
        str(max_chars),
        cwd=_SERVICE_DIR,
        env={},  # the parser needs no secrets, so it gets none
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        async with asyncio.timeout(PARSE_TIMEOUT_SECONDS):
            output, errors = await process.communicate(data)
    except TimeoutError:
        raise DocumentError("Reading the file took too long.") from None
    finally:
        if process.returncode is None:  # timed out, or the job was cancelled
            process.kill()
            await process.wait()

    if process.returncode != 0:  # out of memory, or the parser crashed
        logger.warning("Parser exited with %s: %s", process.returncode, errors[-500:])
        raise DocumentError("The file could not be read: it is damaged or too complex.")

    result = json.loads(output)
    if "error" in result:
        raise DocumentError(result["error"])
    return result["text"]
