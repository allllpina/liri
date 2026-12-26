"""Uploaded documents: which files are accepted and how their text is read.

Pure functions, used by both processes: the API refuses a wrong file before it
is stored, and the worker reads the text.
"""

from pathlib import PurePosixPath

MAX_DOCUMENT_BYTES = 5 * 1024 * 1024

# Extension -> content type stored with the object.
CONTENT_TYPES = {".txt": "text/plain", ".md": "text/markdown"}

# A renamed binary file can decode as text (a PDF is often plain ASCII at the
# start), so the usual signatures are refused by name.
_BINARY_SIGNATURES = (b"%PDF-", b"PK\x03\x04")


class DocumentError(Exception):
    """The file cannot be used. The message is written for the user."""


def document_extension(filename: str) -> str:
    extension = PurePosixPath(filename).suffix.lower()
    if extension not in CONTENT_TYPES:
        raise DocumentError("Only .txt and .md files are supported for now.")
    return extension


def extract_text(data: bytes) -> str:
    """The text of a plain-text document. The content decides, not the name."""
    if data.startswith(_BINARY_SIGNATURES):
        raise DocumentError("This is not a text file, although its name says so.")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise DocumentError(
            "The file is not UTF-8 text. Save it with UTF-8 encoding and try again."
        ) from None
    if "\x00" in text:
        raise DocumentError("This is not a text file, although its name says so.")
    text = text.replace("\r\n", "\n").strip()
    if not text:
        raise DocumentError("The file is empty.")
    return text
