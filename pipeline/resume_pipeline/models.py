"""Typed models for the resume and the pipeline's results."""

from enum import StrEnum

from pydantic import BaseModel, Field


class SkillGroup(BaseModel):
    """One labeled line of the skills section."""

    label: str = Field(min_length=1)
    items: str = Field(min_length=1)


class Role(BaseModel):
    """One job title held at a company."""

    title: str = Field(min_length=1)
    team: str | None = None
    dates: str = Field(min_length=1)
    highlights: list[str] = Field(default_factory=list)


class Job(BaseModel):
    """One company and the roles held there."""

    company: str = Field(min_length=1)
    description: str = ""
    dates: str = Field(min_length=1)
    roles: list[Role] = Field(min_length=1)


class Degree(BaseModel):
    """One line of the education section."""

    degree: str = Field(min_length=1)
    school: str = Field(min_length=1)
    year: str = Field(min_length=1)


class Resume(BaseModel):
    """The resume content the website shows."""

    summary: str = Field(min_length=1)
    skills: list[SkillGroup] = Field(min_length=1)
    jobs: list[Job] = Field(min_length=1)
    education: list[Degree] = Field(min_length=1)


class PublishStatus(StrEnum):
    """What one publish did to the website."""

    UNCHANGED = "unchanged"
    PUBLISHED = "published"


class PublishResult(BaseModel):
    """The outcome of publishing the resume to the website."""

    status: PublishStatus
    commit_sha: str | None = None
    added: list[str] = Field(default_factory=list)
    removed: list[str] = Field(default_factory=list)
