"""Reads the resume's Word file into a Resume model."""

import io
import zipfile
from dataclasses import dataclass
from xml.etree import ElementTree

from pydantic import ValidationError

from resume_pipeline.constants import (
    EDUCATION_HEADING,
    EXPERIENCE_HEADING,
    SECTION_HEADINGS,
    SKILLS_HEADING,
    SUMMARY_HEADING,
)
from resume_pipeline.models import Degree, Job, Resume, Role, SkillGroup

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
DOCUMENT_XML = "word/document.xml"


class ResumeFormatError(ValueError):
    """The Word file does not have the layout the parser expects."""


@dataclass(frozen=True)
class Line:
    """One paragraph of the document body."""

    text: str
    is_bullet: bool

    @property
    def has_tab(self) -> bool:
        return "\t" in self.text

    def split_tab(self) -> tuple[str, str]:
        left, _, right = self.text.rpartition("\t")
        return clean(left), clean(right)


def clean(text: str) -> str:
    """Collapse runs of whitespace into single spaces."""
    return " ".join(text.split())


def split_pipe(text: str) -> tuple[str, str]:
    """Split "left | right" into its two cleaned parts."""
    left, _, right = text.partition("|")
    return clean(left), clean(right)


def paragraph_text(paragraph: ElementTree.Element) -> str:
    """Return the text of a paragraph's own runs, with tabs kept."""
    parts: list[str] = []
    for child in paragraph:
        runs = [child] if child.tag == W + "r" else child.findall(W + "r") if child.tag == W + "hyperlink" else []
        for run in runs:
            for item in run:
                if item.tag == W + "t":
                    parts.append(item.text or "")
                elif item.tag == W + "tab":
                    parts.append("\t")
    return "".join(parts)


def read_lines(docx: bytes) -> list[Line]:
    """Return the body's top-level paragraphs, skipping tables and empty lines."""
    try:
        with zipfile.ZipFile(io.BytesIO(docx)) as archive:
            root = ElementTree.fromstring(archive.read(DOCUMENT_XML))
    except (zipfile.BadZipFile, KeyError) as error:
        raise ResumeFormatError("The file is not a Word document") from error
    body = root.find(W + "body")
    if body is None:
        raise ResumeFormatError("The Word document has no body")
    lines = []
    for paragraph in body.findall(W + "p"):
        text = paragraph_text(paragraph)
        if text.strip():
            lines.append(Line(text=text, is_bullet=paragraph.find(f"{W}pPr/{W}numPr") is not None))
    return lines


def split_sections(lines: list[Line]) -> dict[str, list[Line]]:
    """Group lines under the section heading above them."""
    sections: dict[str, list[Line]] = {}
    current: str | None = None
    for line in lines:
        heading = clean(line.text)
        if heading in SECTION_HEADINGS:
            current = heading
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
    missing = [heading for heading in SECTION_HEADINGS if not sections.get(heading)]
    if missing:
        raise ResumeFormatError(f"Missing or empty sections: {', '.join(missing)}")
    return sections


def parse_skills(lines: list[Line]) -> list[SkillGroup]:
    groups = []
    for line in lines:
        label, colon, items = clean(line.text).partition(":")
        if not colon:
            raise ResumeFormatError(f"Skills line has no label: {clean(line.text)}")
        groups.append(SkillGroup(label=clean(label), items=clean(items)))
    return groups


def parse_experience(lines: list[Line]) -> list[Job]:
    """Read company lines, role lines and bullets.

    A dated line followed by another dated line is a company; any other dated line is a role.
    """
    for line in lines:
        if not line.is_bullet and not line.has_tab:
            raise ResumeFormatError(f"Experience line has no dates: {clean(line.text)}")
    jobs: list[Job] = []
    for index, line in enumerate(lines):
        if line.is_bullet:
            if not jobs or not jobs[-1].roles:
                raise ResumeFormatError(f"Bullet has no role above it: {clean(line.text)}")
            jobs[-1].roles[-1].highlights.append(clean(line.text))
            continue
        left, dates = line.split_tab()
        name, detail = split_pipe(left)
        next_line = lines[index + 1] if index + 1 < len(lines) else None
        if next_line is not None and not next_line.is_bullet and next_line.has_tab:
            jobs.append(Job.model_construct(company=name, description=detail, dates=dates, roles=[]))
        elif not jobs:
            raise ResumeFormatError(f"Role has no company above it: {name}")
        else:
            jobs[-1].roles.append(Role(title=name, team=detail or None, dates=dates))
    return [Job.model_validate(job.model_dump()) for job in jobs]


def parse_education(lines: list[Line]) -> list[Degree]:
    degrees = []
    for line in lines:
        if not line.has_tab:
            raise ResumeFormatError(f"Education line has no year: {clean(line.text)}")
        left, year = line.split_tab()
        degree, school = split_pipe(left)
        degrees.append(Degree(degree=degree, school=school, year=year))
    return degrees


def parse_resume(docx: bytes) -> Resume:
    """Return the resume content of a Word file.

    Raises:
        ResumeFormatError: the file's layout does not match the resume template.
    """
    sections = split_sections(read_lines(docx))
    try:
        return Resume(
            summary=" ".join(clean(line.text) for line in sections[SUMMARY_HEADING]),
            skills=parse_skills(sections[SKILLS_HEADING]),
            jobs=parse_experience(sections[EXPERIENCE_HEADING]),
            education=parse_education(sections[EDUCATION_HEADING]),
        )
    except ValidationError as error:
        raise ResumeFormatError(str(error)) from error
