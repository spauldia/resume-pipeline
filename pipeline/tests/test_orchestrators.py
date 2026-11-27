import shutil
import subprocess
from pathlib import Path

import pytest

from resume_pipeline.clients.git_client import GitClient
from resume_pipeline.clients.github_client import blob_sha
from resume_pipeline.constants import SITE_JSON_PATH, SITE_PDF_PATH, SOURCE_DOCX_NAME, SOURCE_PDF_NAME
from resume_pipeline.models import PublishStatus
from resume_pipeline.orchestrators.local_publish_orchestrator import LocalPublishOrchestrator
from resume_pipeline.orchestrators.site_publish_orchestrator import SitePublishOrchestrator, resume_json
from resume_pipeline.services.pdf_service import PdfCheckError
from resume_pipeline.services.resume_parser import parse_resume
from tests.conftest import FIXTURES
from tests.test_clients import make_clone
from tests.test_services import blank_pdf


class FakeGitHub:
    def __init__(self, json_text: str | None = None, pdf: bytes | None = None) -> None:
        self.files: dict[str, bytes] = {}
        if json_text is not None:
            self.files[SITE_JSON_PATH] = json_text.encode()
        if pdf is not None:
            self.files[SITE_PDF_PATH] = pdf
        self.commits: list[dict[str, bytes]] = []

    def get_text(self, path: str, branch: str) -> str | None:
        return self.files[path].decode() if path in self.files else None

    def get_blob_sha(self, path: str, branch: str) -> str | None:
        return blob_sha(self.files[path]) if path in self.files else None

    def commit_files(self, branch: str, files: dict[str, bytes], message: str) -> str:
        self.commits.append(files)
        self.files.update(files)
        return "commit-1"


def test_site_unchanged_when_text_and_pdf_match(sample_docx, sample_pdf):
    github = FakeGitHub(resume_json(parse_resume(sample_docx)), sample_pdf)

    result = SitePublishOrchestrator(github).run(sample_docx, sample_pdf)

    assert result.status == PublishStatus.UNCHANGED
    assert github.commits == []


def test_site_gets_new_text_and_pdf(sample_docx, sample_pdf):
    old = parse_resume(sample_docx)
    old.jobs[0].roles[0].highlights[0] = "An older bullet."
    github = FakeGitHub(resume_json(old), b"%PDF-old")

    result = SitePublishOrchestrator(github).run(sample_docx, sample_pdf)

    assert result.status == PublishStatus.PUBLISHED
    assert result.removed == ["- An older bullet."]
    assert result.added == ["- Sample result 1: shipped a change that cut processing time by 3%."]
    assert github.commits[0][SITE_PDF_PATH] == sample_pdf
    assert github.commits[0][SITE_JSON_PATH].decode() == resume_json(parse_resume(sample_docx))


def test_site_rejects_a_two_page_pdf(sample_docx):
    github = FakeGitHub()

    with pytest.raises(PdfCheckError):
        SitePublishOrchestrator(github).run(sample_docx, blank_pdf(2))

    assert github.commits == []


def copy_sample_pdf(docx: Path, pdf: Path) -> None:
    """Stand-in for Word: the sample's PDF was exported by Word from the sample Word file."""
    shutil.copyfile(FIXTURES / "sample.pdf", pdf)


def test_local_publish_pushes_both_files_once(tmp_path: Path):
    clone = make_clone(tmp_path)
    exports: list[Path] = []

    def export(docx: Path, pdf: Path) -> None:
        exports.append(docx)
        copy_sample_pdf(docx, pdf)

    orchestrator = LocalPublishOrchestrator(GitClient(clone), export, clone)

    first = orchestrator.run(FIXTURES / "sample.docx")
    second = orchestrator.run(FIXTURES / "sample.docx")

    assert (first, second) == (PublishStatus.PUBLISHED, PublishStatus.UNCHANGED)
    assert len(exports) == 1
    files = subprocess.run(
        ["git", "-C", str(tmp_path / "remote.git"), "ls-tree", "--name-only", "main"], capture_output=True, text=True
    ).stdout.split()
    assert {SOURCE_DOCX_NAME, SOURCE_PDF_NAME} <= set(files)


def test_local_publish_stops_before_pushing_a_bad_pdf(tmp_path: Path):
    clone = make_clone(tmp_path)

    def two_pages(docx: Path, pdf: Path) -> None:
        pdf.write_bytes(blank_pdf(2))

    with pytest.raises(PdfCheckError):
        LocalPublishOrchestrator(GitClient(clone), two_pages, clone).run(FIXTURES / "sample.docx")

    assert not (clone / SOURCE_PDF_NAME).exists()
