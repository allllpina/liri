import asyncio
import io
import json
import subprocess
import sys

import pytest
from docx import Document
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.core.documents import DocumentError
from app.jobs import extraction, parse_document
from app.jobs.extraction import read_text


def make_pdf(*pages: str, password: str | None = None, owner: str | None = None):
    """A PDF with one line of Latin text per page."""
    writer = PdfWriter()
    for text in pages:
        page = writer.add_blank_page(width=600, height=800)
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        fonts = DictionaryObject({NameObject("/F1"): writer._add_object(font)})
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): fonts})
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 50 700 Td ({text}) Tj ET".encode())
        page[NameObject("/Contents")] = writer._add_object(stream)
    if password is not None:
        writer.encrypt(password, owner_password=owner, algorithm="AES-256")
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def saved(document) -> bytes:
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def read(data: bytes, extension: str, max_chars: int = 1000) -> str:
    return asyncio.run(read_text(data, extension, max_chars))


def test_the_pages_of_a_pdf_are_read():
    assert read(make_pdf("First page", "Second"), ".pdf") == "First page\nSecond"


def test_a_pdf_that_only_restricts_copying_is_read():
    assert read(make_pdf("Open", password="", owner="secret"), ".pdf") == "Open"


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (make_pdf("Hidden", password="secret"), "password-protected"),
        (make_pdf(""), "no selectable text"),
        (b"%PDF-1.7 and then nonsense", "damaged"),
    ],
)
def test_an_unreadable_pdf_is_refused_with_a_reason(data, message):
    with pytest.raises(DocumentError, match=message):
        read(data, ".pdf")


def test_reading_stops_once_the_text_is_over_the_limit(monkeypatch):
    calls = []
    original = parse_document.PdfReader

    class Counting(original):
        @property
        def pages(self):
            for page in super().pages:
                calls.append(1)
                yield page

    monkeypatch.setattr(parse_document, "PdfReader", Counting)

    result = parse_document.parse(make_pdf("abcdef", "ghijkl", "mnopqr"), ".pdf", 4)

    assert result == {"text": "abcd"} and len(calls) == 1


def test_a_docx_keeps_the_order_and_the_table_rows():
    document = Document()
    document.add_heading("Вимоги", level=1)
    paragraph = document.add_paragraph("Крок")
    paragraph.add_run().add_tab()
    paragraph.add_run("перший")
    paragraph.paragraph_format.tab_stops.add_tab_stop(914400)  # not a tab in the text
    table = document.add_table(rows=2, cols=2)
    for cell, text in zip(table._cells, ["Задача", "Строк", "API", "2 дні"]):
        cell.text = text
    document.add_paragraph("Кінець")

    assert read(saved(document), ".docx") == (
        "Вимоги\nКрок\tперший\nЗадача | Строк\nAPI | 2 дні\nКінець"
    )


def test_tracked_changes_show_the_document_as_it_will_be():
    document = Document()
    paragraph = document.add_paragraph("Було ")
    for xml in (
        f"<w:ins {nsdecls('w')}><w:r><w:t>додане</w:t></w:r></w:ins>",
        f"<w:del {nsdecls('w')}><w:r><w:delText>видалене</w:delText></w:r></w:del>",
        f"<w:moveFrom {nsdecls('w')}><w:r><w:t>перенесене</w:t></w:r></w:moveFrom>",
    ):
        paragraph._p.append(parse_xml(xml))

    assert read(saved(document), ".docx") == "Було додане"


@pytest.mark.parametrize(
    ("data", "message"),
    [(saved(Document()), "no text"), (b"PK\x03\x04 not a zip", "damaged")],
)
def test_an_unreadable_docx_is_refused_with_a_reason(data, message):
    with pytest.raises(DocumentError, match=message):
        read(data, ".docx")


def test_a_parser_that_runs_too_long_is_stopped(monkeypatch):
    monkeypatch.setattr(extraction, "PARSE_TIMEOUT_SECONDS", 0.01)
    with pytest.raises(DocumentError, match="too long"):
        read(make_pdf("x"), ".pdf")


def test_a_parser_that_dies_is_reported_as_an_unreadable_file(monkeypatch, tmp_path):
    # Started where there is no `app` package, the process exits with an error.
    monkeypatch.setattr(extraction, "_SERVICE_DIR", tmp_path)
    with pytest.raises(DocumentError, match="damaged or too complex"):
        read(make_pdf("x"), ".pdf")


@pytest.mark.skipif(sys.platform != "linux", reason="RLIMIT_AS is Linux only")
def test_the_parser_process_cannot_take_more_memory_than_its_limit():
    # The real entry point, with a parser that asks for as much as the limit.
    code = (
        "from app.jobs import parse_document as p;"
        "p.PARSERS['.pdf'] = lambda data, n: str(len(bytearray(p.MEMORY_LIMIT_BYTES)));"
        "p.main()"
    )
    run = subprocess.run(
        [sys.executable, "-c", code, ".pdf", "100"], input=b"", capture_output=True
    )

    # Usually Python gets a MemoryError and answers; some kernels kill it instead.
    refused = {"error": parse_document.DAMAGED}
    assert run.returncode != 0 or json.loads(run.stdout) == refused
