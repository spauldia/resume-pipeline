"""Publishing from your computer: Word exports the PDF, and both files go to the private resume repo."""

import shutil
import tempfile
from collections.abc import Callable
from pathlib import Path

from resume_pipeline.clients.git_client import GitClient
from resume_pipeline.constants import SOURCE_DOCX_NAME, SOURCE_PDF_NAME
from resume_pipeline.models import PublishStatus
from resume_pipeline.services.pdf_service import check_pdf
from resume_pipeline.services.resume_parser import parse_resume

COMMIT_MESSAGE = "update resume"

Exporter = Callable[[Path, Path], None]


class LocalPublishOrchestrator:
    """Exports, checks and pushes the resume from a computer with Word."""

    def __init__(self, git: GitClient, export_pdf: Exporter, repo: Path) -> None:
        self._git = git
        self._export_pdf = export_pdf
        self._repo = repo

    def run(self, docx: Path) -> PublishStatus:
        """Push the Word file and its PDF when they differ from the repo's copies.

        Raises:
            ResumeFormatError: the Word file's layout does not match the template.
            PdfCheckError: the PDF is longer than one page or missing resume text.
            WordExportError: Word could not export the PDF.
            GitError: pulling, committing or pushing failed.
        """
        docx_bytes = docx.read_bytes()
        resume = parse_resume(docx_bytes)
        self._git.pull()
        if self._already_published(docx_bytes):
            return PublishStatus.UNCHANGED
        with tempfile.TemporaryDirectory() as folder:
            pdf = Path(folder) / SOURCE_PDF_NAME
            self._export_pdf(docx, pdf)
            check_pdf(pdf.read_bytes(), resume)
            shutil.copyfile(pdf, self._repo / SOURCE_PDF_NAME)
        (self._repo / SOURCE_DOCX_NAME).write_bytes(docx_bytes)
        if not self._git.has_changes(SOURCE_DOCX_NAME, SOURCE_PDF_NAME):
            return PublishStatus.UNCHANGED
        self._git.commit_and_push(COMMIT_MESSAGE, SOURCE_DOCX_NAME, SOURCE_PDF_NAME)
        return PublishStatus.PUBLISHED

    def _already_published(self, docx_bytes: bytes) -> bool:
        """Return whether the repo already holds this Word file and a PDF of it."""
        repo_docx = self._repo / SOURCE_DOCX_NAME
        return repo_docx.exists() and repo_docx.read_bytes() == docx_bytes and (self._repo / SOURCE_PDF_NAME).exists()
