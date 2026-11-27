"""Checks that the PDF matches the Word file."""

import io

from pypdf import PdfReader

from resume_pipeline.constants import MAX_PDF_PAGES
from resume_pipeline.models import Resume


class PdfCheckError(ValueError):
    """The PDF is too long or does not contain the resume's text."""


def flatten(text: str) -> str:
    """Collapse runs of whitespace into single spaces."""
    return " ".join(text.split())


def pdf_text(pdf: bytes) -> str:
    """Return the PDF's text with whitespace collapsed."""
    return flatten(" ".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages))


def page_count(pdf: bytes) -> int:
    return len(PdfReader(io.BytesIO(pdf)).pages)


def checked_lines(resume: Resume) -> list[str]:
    """Return the resume lines that must appear in the PDF."""
    lines = [resume.summary]
    lines += [group.items for group in resume.skills]
    for job in resume.jobs:
        lines.append(job.company)
        for role in job.roles:
            lines += [role.title, *role.highlights]
    lines += [degree.degree for degree in resume.education]
    return lines


def check_pdf(pdf: bytes, resume: Resume) -> None:
    """Make sure the PDF is one page and holds every line of the resume.

    Raises:
        PdfCheckError: the PDF is too long or is missing resume text.
    """
    problems = []
    pages = page_count(pdf)
    if pages > MAX_PDF_PAGES:
        problems.append(f"The PDF has {pages} pages; it must have {MAX_PDF_PAGES}.")
    text = pdf_text(pdf)
    problems += [f"Not in the PDF: {line}" for line in checked_lines(resume) if flatten(line) not in text]
    if problems:
        raise PdfCheckError("\n".join(problems))
