import pytest

from app.core.documents import (
    DocumentError,
    check_document,
    document_extension,
    extract_text,
)


@pytest.mark.parametrize(
    ("filename", "extension"), [("spec.txt", ".txt"), ("Звіт.MD", ".md")]
)
def test_a_supported_extension_is_recognised(filename, extension):
    assert document_extension(filename) == extension


@pytest.mark.parametrize("filename", ["spec.doc", "spec", "", ".md", "a.md.exe"])
def test_other_file_names_are_refused(filename):
    with pytest.raises(DocumentError, match="Only PDF, DOCX"):
        document_extension(filename)


def test_text_is_read_without_the_byte_order_mark_and_windows_line_ends():
    assert extract_text("\ufeff  Вимоги\r\nдругий \n".encode()) == "Вимоги\nдругий"


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"%PDF-1.7 plain ascii", "not a text file"),
        (b"PK\x03\x04rest", "not a text file"),
        (b"abc\x00def", "not a text file"),
        ("Вимоги".encode("cp1251"), "not UTF-8"),
        ("Вимоги".encode("utf-16"), "not UTF-8"),
        (b"", "empty"),
        (b" \r\n\t ", "empty"),
    ],
)
def test_unusable_content_is_refused_with_a_reason(data, message):
    with pytest.raises(DocumentError, match=message):
        extract_text(data)


@pytest.mark.parametrize(
    ("extension", "data"),
    [(".pdf", b"%PDF-1.7"), (".docx", b"PK\x03\x04"), (".md", b"# x")],
)
def test_a_file_that_looks_like_its_name_passes_the_cheap_check(extension, data):
    check_document(data, extension)


@pytest.mark.parametrize(
    ("extension", "data", "message"),
    [
        (".pdf", b"plain text", "not a PDF"),
        (".docx", b"plain text", "not a DOCX"),
        (".docx", b"\xd0\xcf\x11\xe0rest", "password-protected"),
        (".txt", b"%PDF-1.7", "not a text file"),
    ],
)
def test_the_cheap_check_refuses_a_wrong_file(extension, data, message):
    with pytest.raises(DocumentError, match=message):
        check_document(data, extension)
