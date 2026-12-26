import pytest

from app.core.documents import DocumentError, document_extension, extract_text


@pytest.mark.parametrize(
    ("filename", "extension"), [("spec.txt", ".txt"), ("Звіт.MD", ".md")]
)
def test_a_supported_extension_is_recognised(filename, extension):
    assert document_extension(filename) == extension


@pytest.mark.parametrize("filename", ["spec.pdf", "spec", "", ".md", "a.md.exe"])
def test_other_file_names_are_refused(filename):
    with pytest.raises(DocumentError, match="Only .txt and .md"):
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
