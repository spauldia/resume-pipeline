"""Publishing to the website: the resume page's JSON and the PDF go to the site repo's main branch."""

from resume_pipeline.clients.github_client import GitHubClient, blob_sha
from resume_pipeline.constants import SITE_BRANCH, SITE_JSON_PATH, SITE_PDF_PATH
from resume_pipeline.models import PublishResult, PublishStatus, Resume
from resume_pipeline.services.change_service import describe_changes
from resume_pipeline.services.pdf_service import check_pdf
from resume_pipeline.services.resume_parser import parse_resume

COMMIT_MESSAGE = "update resume"


def resume_json(resume: Resume) -> str:
    """Return the JSON file the site reads."""
    return resume.model_dump_json(indent=2) + "\n"


class SitePublishOrchestrator:
    """Checks the resume and commits it to the website when it changed."""

    def __init__(self, github: GitHubClient) -> None:
        self._github = github

    def run(self, docx: bytes, pdf: bytes) -> PublishResult:
        """Publish the resume page's text and the PDF.

        Raises:
            ResumeFormatError: the Word file's layout does not match the template.
            PdfCheckError: the PDF is longer than one page or missing resume text.
        """
        resume = parse_resume(docx)
        check_pdf(pdf, resume)
        new_json = resume_json(resume)

        current_json = self._github.get_text(SITE_JSON_PATH, SITE_BRANCH)
        pdf_unchanged = self._github.get_blob_sha(SITE_PDF_PATH, SITE_BRANCH) == blob_sha(pdf)
        if current_json == new_json and pdf_unchanged:
            return PublishResult(status=PublishStatus.UNCHANGED)

        current = Resume.model_validate_json(current_json) if current_json else None
        changes = describe_changes(current, resume)
        commit = self._github.commit_files(
            SITE_BRANCH, {SITE_PDF_PATH: pdf, SITE_JSON_PATH: new_json.encode()}, COMMIT_MESSAGE
        )
        return PublishResult(
            status=PublishStatus.PUBLISHED, commit_sha=commit, added=changes.added, removed=changes.removed
        )
