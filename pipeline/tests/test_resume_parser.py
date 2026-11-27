import pytest

from resume_pipeline.services.resume_parser import ResumeFormatError, parse_resume
from tests.conftest import build_docx, paragraph


def test_parses_a_resume_saved_by_word(sample_docx):
    resume = parse_resume(sample_docx)

    assert resume.summary.startswith("Backend engineer specializing in APIs and data pipelines")
    assert [group.label for group in resume.skills] == [
        "Languages",
        "Frameworks",
        "Backend and data",
        "Cloud",
        "AI engineering",
        "Agentic workflows",
        "Engineering",
    ]
    assert [job.company for job in resume.jobs] == ["Example Payments", "Lakeside Hotels"]
    first = resume.jobs[0]
    assert first.description == "Online payments for small businesses"
    assert first.dates == "Mar 2024 – Present"
    assert [(role.title, role.team) for role in first.roles] == [
        ("Senior Software Engineer", "Payments Platform"),
        ("Software Engineer", "Merchant Tools"),
        ("Support Engineer", None),
    ]
    assert [len(role.highlights) for role in first.roles] == [7, 5, 4]
    assert resume.jobs[1].roles[-1].title == "Front Office Manager"
    assert resume.jobs[1].roles[-1].highlights == []
    assert [degree.year for degree in resume.education] == ["2023", "2021", "2019"]


def test_ignores_text_boxes_and_header_table(sample_docx):
    resume = parse_resume(sample_docx)

    assert "JORDAN" not in resume.summary
    assert all("@" not in group.items for group in resume.skills)


def test_reads_a_minimal_resume(small_resume_paragraphs):
    resume = parse_resume(build_docx(small_resume_paragraphs))

    assert resume.summary == "Backend engineer."
    assert resume.jobs[0].company == "Example Co"
    assert resume.jobs[0].description == "Ordering platform"
    assert resume.jobs[0].roles[0].team == "Platform"
    assert resume.jobs[0].roles[0].highlights == ["Built the ingestion platform."]
    assert resume.jobs[0].roles[1].team is None
    assert resume.education[0].school == "WGU"


def test_missing_section_fails(small_resume_paragraphs):
    without_education = small_resume_paragraphs[:-2]

    with pytest.raises(ResumeFormatError, match="EDUCATION"):
        parse_resume(build_docx(without_education))


def test_bullet_without_role_fails(small_resume_paragraphs):
    paragraphs = small_resume_paragraphs.copy()
    paragraphs.insert(5, paragraph("Orphan bullet.", bullet=True))

    with pytest.raises(ResumeFormatError, match="no role above it"):
        parse_resume(build_docx(paragraphs))


def test_skill_without_label_fails(small_resume_paragraphs):
    paragraphs = small_resume_paragraphs.copy()
    paragraphs[3] = paragraph("Python and SQL")

    with pytest.raises(ResumeFormatError, match="no label"):
        parse_resume(build_docx(paragraphs))


def test_experience_line_without_dates_fails(small_resume_paragraphs):
    paragraphs = small_resume_paragraphs.copy()
    paragraphs[6] = paragraph("Software Engineer II")

    with pytest.raises(ResumeFormatError, match="no dates"):
        parse_resume(build_docx(paragraphs))


def test_not_a_word_file_fails():
    with pytest.raises(ResumeFormatError, match="not a Word document"):
        parse_resume(b"plain text")
