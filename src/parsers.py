"""Document parsers and text cleaning utilities for PDF, DOCX, and TXT files."""

from pathlib import Path
import re
import docx
from pypdf import PdfReader


def clean_text(text: str) -> str:
    """Clean and normalize extracted document text.

    - Normalizes carriage returns (\\r\\n -> \\n)
    - Collapses 3+ consecutive newlines to 2
    - Strips trailing whitespace per line
    - Collapses multi-space and tab runs into single spaces
    - Preserves structural punctuation, section headers, and bullets
    """
    if not text:
        return ""

    # Normalize line endings
    cleaned = text.replace("\r\n", "\n").replace("\r", "\n")

    # Clean lines while preserving bullet points and headers
    cleaned_lines = []
    for line in cleaned.split("\n"):
        # Collapse multiple horizontal spaces and tabs into a single space
        line = re.sub(r"[ \t]+", " ", line)
        cleaned_lines.append(line.rstrip())

    cleaned = "\n".join(cleaned_lines)

    # Collapse 3 or more consecutive newlines down to 2
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)

    return cleaned.strip()


def extract_text(path: Path | str) -> str:
    """Extract raw text from a document file (.pdf, .docx, .txt).

    Args:
        path: Path to the target document.

    Returns:
        Cleaned extracted text string.

    Raises:
        ValueError: If the file extension is unsupported or no extractable text is found.
        FileNotFoundError: If the target file does not exist.
    """
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    suffix = file_path.suffix.lower()

    if suffix == ".pdf":
        raw_text = _extract_from_pdf(file_path)
    elif suffix == ".docx":
        raw_text = _extract_from_docx(file_path)
    elif suffix == ".txt":
        raw_text = _extract_from_txt(file_path)
    else:
        raise ValueError(f"Unsupported file format '{suffix}'. Supported formats: .pdf, .docx, .txt")

    cleaned = clean_text(raw_text)
    if not cleaned or cleaned.isspace():
        raise ValueError("No extractable text found")

    return cleaned


def _extract_from_pdf(file_path: Path) -> str:
    """Extract text from PDF pages using pypdf."""
    try:
        reader = PdfReader(str(file_path))
        extracted_pages = []
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                extracted_pages.append(page_text)
        return "\n\n".join(extracted_pages)
    except Exception as e:
        raise ValueError(f"Failed to read PDF file {file_path.name}: {e}") from e


def _extract_from_docx(file_path: Path) -> str:
    """Extract text from DOCX paragraphs and tables using python-docx."""
    try:
        doc = docx.Document(str(file_path))
        content_blocks = []

        # Extract paragraphs
        for para in doc.paragraphs:
            if para.text and para.text.strip():
                content_blocks.append(para.text.strip())

        # Extract table cells
        for table in doc.tables:
            for row in table.rows:
                row_cells = [cell.text.strip() for cell in row.cells if cell.text and cell.text.strip()]
                if row_cells:
                    content_blocks.append(" | ".join(row_cells))

        return "\n".join(content_blocks)
    except Exception as e:
        raise ValueError(f"Failed to read DOCX file {file_path.name}: {e}") from e


def _extract_from_txt(file_path: Path) -> str:
    """Extract text from TXT file with UTF-8 and fallback encoding."""
    try:
        return file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return file_path.read_text(encoding="latin-1", errors="replace")
    except Exception as e:
        raise ValueError(f"Failed to read TXT file {file_path.name}: {e}") from e
