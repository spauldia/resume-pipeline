"""Describes what changed between two versions of the resume."""

from pydantic import BaseModel

from resume_pipeline.models import Resume


class ResumeChanges(BaseModel):
    """Lines added to and removed from the resume."""

    added: list[str]
    removed: list[str]


def resume_lines(resume: Resume) -> list[str]:
    """Return every line of the resume as plain text, in page order."""
    lines = [f"Summary: {resume.summary}"]
    lines += [f"{group.label}: {group.items}" for group in resume.skills]
    for job in resume.jobs:
        lines.append(" | ".join(part for part in (job.company, job.description, job.dates) if part))
        for role in job.roles:
            lines.append(" | ".join(part for part in (role.title, role.team, role.dates) if part))
            lines += [f"- {highlight}" for highlight in role.highlights]
    lines += [f"{degree.degree} | {degree.school} | {degree.year}" for degree in resume.education]
    return lines


def describe_changes(old: Resume | None, new: Resume) -> ResumeChanges:
    """Return the lines only in the new resume and the lines only in the old one."""
    new_lines = resume_lines(new)
    old_lines = resume_lines(old) if old else []
    return ResumeChanges(
        added=[line for line in new_lines if line not in old_lines],
        removed=[line for line in old_lines if line not in new_lines],
    )


def change_summary(changes: ResumeChanges) -> str:
    """Return a markdown summary of the changes."""
    sections = []
    for title, lines in (("Added", changes.added), ("Removed", changes.removed)):
        if lines:
            sections += [f"### {title}", *[f"- {line.removeprefix('- ')}" for line in lines], ""]
    return "\n".join(sections) or "No text changes. Only the PDF's formatting changed."
