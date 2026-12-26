"""Uploaded documents: which files are accepted and how their text is read.

Pure functions, used by both processes: the API refuses a wrong file before it
is stored, and the worker reads the text.
"""

from pathlib import PurePosixPath

MAX_DOCUMENT_BYTES = 5 * 1024 * 1024

# Extension -> content type stored with the object.
CONTENT_TYPES = {
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


# A renamed binary file can decode as text (a PDF is often plain ASCII at the
# start), so the usual signatures are refused by name.
_PDF_SIGNATURE = b"%PDF-"
_ZIP_SIGNATURE = b"PK\x03\x04"  # a .docx is a zip archive
# The old .doc format, and also what Word wraps a password-protected .docx in.
_OLE_SIGNATURE = b"\xd0\xcf\x11\xe0"


class DocumentError(Exception):
    """The file cannot be used. The message is written for the user."""


def document_extension(filename: str) -> str:
    extension = PurePosixPath(filename).suffix.lower()
    if extension not in CONTENT_TYPES:
        raise DocumentError("Only PDF, DOCX, TXT and MD files are supported.")
    return extension


def check_document(data: bytes, extension: str) -> None:
    """Refuses, cheaply, a file that is obviously not what its name says.

    PDF and DOCX are not parsed here: that is slow and risky, so it happens in
    a separate process of the worker (app.jobs.extraction).
    """
    if extension == ".pdf":
        if not data.startswith(_PDF_SIGNATURE):
            raise DocumentError("This is not a PDF file, although its name says so.")
    elif extension == ".docx":
        if data.startswith(_OLE_SIGNATURE):
            raise DocumentError(
                "This DOCX is password-protected or is an old .doc file. "
                "Save it as a DOCX without a password."
            )
        if not data.startswith(_ZIP_SIGNATURE):
            raise DocumentError("This is not a DOCX file, although its name says so.")
    else:
        extract_text(data)


def extract_text(data: bytes) -> str:
    """The text of a plain-text document. The content decides, not the name."""
    if data.startswith((_PDF_SIGNATURE, _ZIP_SIGNATURE, _OLE_SIGNATURE)):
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
