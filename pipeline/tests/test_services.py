import io

import pytest
from pypdf import PdfWriter

from resume_pipeline.services.change_service import ResumeChanges, change_summary, describe_changes, resume_lines
from resume_pipeline.services.pdf_service import PdfCheckError, check_pdf, page_count
from resume_pipeline.services.resume_parser import parse_resume


def blank_pdf(pages: int) -> bytes:
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=612, height=792)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def test_matching_one_page_pdf_passes(sample_docx, sample_pdf):
    assert page_count(sample_pdf) == 1
    check_pdf(sample_pdf, parse_resume(sample_docx))


def test_pdf_missing_a_line_fails(sample_docx, sample_pdf):
    resume = parse_resume(sample_docx)
    resume.jobs[0].roles[0].highlights[0] = "A bullet added after the PDF was exported."

    with pytest.raises(PdfCheckError, match="Not in the PDF: A bullet added after"):
        check_pdf(sample_pdf, resume)


def test_two_page_pdf_fails(sample_docx):
    with pytest.raises(PdfCheckError, match="has 2 pages"):
        check_pdf(blank_pdf(2), parse_resume(sample_docx))


def test_first_version_is_all_added(sample_docx):
    resume = parse_resume(sample_docx)

    changes = describe_changes(None, resume)

    assert changes.added == resume_lines(resume)
    assert changes.removed == []


def test_changed_bullet_shows_as_removed_and_added(sample_docx):
    old = parse_resume(sample_docx)
    new = old.model_copy(deep=True)
    new.jobs[0].roles[0].highlights[3] = "Moved billing to a shared ledger."

    changes = describe_changes(old, new)

    assert changes.added == ["- Moved billing to a shared ledger."]
    assert changes.removed == ["- Sample result 4: shipped a change that cut processing time by 12%."]
    assert "### Added\n- Moved billing to a shared ledger." in change_summary(changes)


def test_summary_without_text_changes():
    assert change_summary(ResumeChanges(added=[], removed=[])) == "No text changes. Only the PDF's formatting changed."
