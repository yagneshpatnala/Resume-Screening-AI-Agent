"""Unit tests for document parsers and text cleaning."""

from pathlib import Path
import pytest
from src.parsers import clean_text, extract_text

FIXTURES_DIR = Path("tests/fixtures")


def test_clean_text_line_endings_and_newlines():
    """Verify clean_text normalizes CRLF and collapses 3+ newlines."""
    raw = "Line 1\r\n\r\n\r\n\r\nLine 2\r\n   Line 3   \r\n"
    cleaned = clean_text(raw)
    assert cleaned == "Line 1\n\nLine 2\n Line 3"


def test_clean_text_spaces_and_tabs():
    """Verify multi-space and tab runs are collapsed."""
    raw = "Section:   Skills\t\t\tand Experience"
    cleaned = clean_text(raw)
    assert cleaned == "Section: Skills and Experience"


def test_clean_text_empty():
    """Verify clean_text handles empty string gracefully."""
    assert clean_text("") == ""
    assert clean_text("   \n\n  \t ") == ""


def test_extract_text_txt():
    """Verify plain text file extraction."""
    txt_path = FIXTURES_DIR / "sample.txt"
    text = extract_text(txt_path)
    assert "Jane Doe" in text
    assert "Python" in text


def test_extract_text_pdf():
    """Verify PDF file extraction."""
    pdf_path = FIXTURES_DIR / "sample.pdf"
    text = extract_text(pdf_path)
    assert "Jane Doe" in text
    assert "PyTorch" in text


def test_extract_text_docx():
    """Verify DOCX file extraction."""
    docx_path = FIXTURES_DIR / "sample.docx"
    text = extract_text(docx_path)
    assert "Jane Doe" in text
    assert "Python" in text


def test_extract_text_empty_file():
    """Verify empty file raises ValueError."""
    empty_path = FIXTURES_DIR / "empty.txt"
    with pytest.raises(ValueError, match="No extractable text found"):
        extract_text(empty_path)


def test_extract_text_whitespace_file():
    """Verify whitespace-only file raises ValueError."""
    ws_path = FIXTURES_DIR / "whitespace.txt"
    with pytest.raises(ValueError, match="No extractable text found"):
        extract_text(ws_path)


def test_extract_text_unsupported_extension():
    """Verify unsupported file extension raises ValueError."""
    unsupported_path = FIXTURES_DIR / "unsupported.xyz"
    with pytest.raises(ValueError, match="Unsupported file format"):
        extract_text(unsupported_path)


def test_extract_text_nonexistent_file():
    """Verify nonexistent file raises FileNotFoundError."""
    nonexistent = FIXTURES_DIR / "nonexistent.pdf"
    with pytest.raises(FileNotFoundError):
        extract_text(nonexistent)


def test_extract_text_corrupted_pdf():
    """Verify corrupted PDF raises ValueError with appropriate message."""
    corrupt_path = FIXTURES_DIR / "corrupted.pdf"
    with pytest.raises(ValueError, match="Failed to read PDF file"):
        extract_text(corrupt_path)
