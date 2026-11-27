import io
import zipfile
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


@pytest.fixture
def sample_docx() -> bytes:
    """A made-up resume saved by Word in the real resume's layout."""
    return (FIXTURES / "sample.docx").read_bytes()


@pytest.fixture
def sample_pdf() -> bytes:
    """The sample resume exported to PDF by Word."""
    return (FIXTURES / "sample.pdf").read_bytes()


def paragraph(text: str, bullet: bool = False) -> str:
    """Return a Word paragraph; a tab character becomes a Word tab."""
    numbering = '<w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr></w:pPr>' if bullet else ""
    runs = "<w:r><w:tab/></w:r>".join(f'<w:r><w:t xml:space="preserve">{part}</w:t></w:r>' for part in text.split("\t"))
    return f"<w:p>{numbering}{runs}</w:p>"


def build_docx(paragraphs: list[str]) -> bytes:
    """Return a minimal Word file holding the given paragraphs."""
    document = f'<w:document xmlns:w="{W_NS}"><w:body>{"".join(paragraphs)}</w:body></w:document>'
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", document)
    return buffer.getvalue()


@pytest.fixture
def small_resume_paragraphs() -> list[str]:
    return [
        paragraph("PROFESSIONAL SUMMARY"),
        paragraph("Backend engineer."),
        paragraph("CORE TECHNICAL SKILLS"),
        paragraph("Languages: Python, SQL"),
        paragraph("PROFESSIONAL EXPERIENCE"),
        paragraph("Example Co  |  Ordering platform\tApr 2025 – Present"),
        paragraph("Software Engineer II  |  Platform\tJun 2026 – Present"),
        paragraph("Built the ingestion platform.", bullet=True),
        paragraph("Analyst\tApr 2025 – Jun 2026"),
        paragraph("EDUCATION"),
        paragraph("BS, Software Engineering  |  WGU\t2026"),
    ]
