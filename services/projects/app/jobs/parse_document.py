"""Turns a PDF or DOCX into text. Runs as its own short-lived process:

    python -m app.jobs.parse_document .pdf 10000 < file

The file comes from a stranger, and parsers can be made to eat memory or loop.
Here that kills this process only, never the worker. The answer is one JSON
object on stdout: {"text": ...} or {"error": <message for the user>}.
"""

import io
import json
import resource
import sys

from docx import Document
from docx.oxml.ns import qn
from pypdf import PdfReader

from app.core.documents import DocumentError

MEMORY_LIMIT_BYTES = 512 * 1024 * 1024
DAMAGED = "The file could not be read: it is damaged or too complex."


def pdf_text(data: bytes, max_chars: int) -> str:
    reader = PdfReader(io.BytesIO(data))
    # Many PDFs are encrypted only to forbid copying: the empty password opens them.
    if reader.is_encrypted and not reader.decrypt(""):
        raise DocumentError("The PDF is password-protected. Remove the password.")
    pages, length = [], 0
    for page in reader.pages:
        pages.append(page.extract_text().strip())
        length += len(pages[-1])
        if length > max_chars:  # too long anyway: do not read the rest
            break
    text = "\n".join(pages)
    if not text.strip():
        raise DocumentError(
            "The PDF has no selectable text. Scanned documents are not supported."
        )
    return text


def docx_text(data: bytes, max_chars: int) -> str:
    # Walks the XML itself: python-docx's `paragraphs` skips tables, content
    # controls and text inserted with "track changes".
    body = Document(io.BytesIO(data)).element.body
    text = "\n".join(_blocks(body))
    if not text.strip():
        raise DocumentError("The document has no text.")
    return text


# Text that is not part of the document: deleted or moved away, settings of a
# paragraph or a run, and the old-format copy of a text box.
_SKIPPED = {
    qn("w:del"),
    qn("w:moveFrom"),
    qn("w:pPr"),
    qn("w:rPr"),
    "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback",
}


def _blocks(element):
    """The lines of the document: one per paragraph, one per table row."""
    for child in element:
        if child.tag == qn("w:p"):
            yield _inline(child)
        elif child.tag == qn("w:tr"):
            yield " | ".join(
                " ".join(_blocks(cell)) for cell in child.iterchildren(qn("w:tc"))
            )
        elif child.tag not in _SKIPPED:
            yield from _blocks(child)


def _inline(element) -> str:
    parts = []
    for child in element:
        if child.tag == qn("w:t"):
            parts.append(child.text or "")
        elif child.tag == qn("w:tab"):
            parts.append("\t")
        elif child.tag in (qn("w:br"), qn("w:cr")):
            parts.append("\n")
        elif child.tag == qn("w:p"):  # a paragraph of a text box
            parts.append(f" {_inline(child)} ")
        elif child.tag not in _SKIPPED:
            parts.append(_inline(child))
    return "".join(parts)


PARSERS = {".pdf": pdf_text, ".docx": docx_text}


def clean(text: str) -> str:
    # PDFs can yield NULs and lone surrogates, which cannot be stored.
    text = text.encode("utf-8", "replace").decode("utf-8")
    return text.replace("\x00", "").replace("\r\n", "\n").strip()


def parse(data: bytes, extension: str, max_chars: int) -> dict:
    try:
        text = clean(PARSERS[extension](data, max_chars))
    except DocumentError as err:
        return {"error": str(err)}
    except Exception:  # parsers fail on broken files in many ways
        return {"error": DAMAGED}
    return {"text": text[:max_chars]}


def main() -> None:
    extension, max_chars = sys.argv[1], int(sys.argv[2])
    if sys.platform == "linux":
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
    result = parse(sys.stdin.buffer.read(), extension, max_chars)
    sys.stdout.write(json.dumps(result))


if __name__ == "__main__":
    main()
