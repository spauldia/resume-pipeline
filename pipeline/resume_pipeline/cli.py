"""The resume-pipeline command."""

import argparse
import os
import sys
from pathlib import Path

import httpx

from resume_pipeline.clients.git_client import GitClient
from resume_pipeline.clients.github_client import CommitAuthor, GitHubClient
from resume_pipeline.clients.word_client import export_pdf
from resume_pipeline.constants import HTTP_TIMEOUT_SECONDS, SOURCE_DOCX_NAME, SOURCE_PDF_NAME
from resume_pipeline.models import PublishStatus
from resume_pipeline.orchestrators.local_publish_orchestrator import LocalPublishOrchestrator
from resume_pipeline.orchestrators.site_publish_orchestrator import SitePublishOrchestrator
from resume_pipeline.services.change_service import ResumeChanges, change_summary
from resume_pipeline.services.resume_parser import parse_resume

DEFAULT_SOURCE_REPO = Path.home() / "personal" / "resume"
DEFAULT_SITE_REPO = "spauldia/adammichaelspaulding.com"
AUTHOR = CommitAuthor(name="Adam Spaulding", email="104309279+spauldia@users.noreply.github.com")


def parse(args: argparse.Namespace) -> None:
    """Print the JSON the website would get from a Word file."""
    print(parse_resume(args.docx.read_bytes()).model_dump_json(indent=2))


def publish(args: argparse.Namespace) -> None:
    """Export the PDF with Word, check it, and push both files to the private resume repo."""
    status = LocalPublishOrchestrator(GitClient(args.repo), export_pdf, args.repo).run(args.docx)
    if status == PublishStatus.UNCHANGED:
        print("Nothing changed since the last publish.")
    else:
        print("Pushed. GitHub Actions is updating the website now.")


def publish_site(args: argparse.Namespace) -> None:
    """Check the resume and commit the page text and PDF to the website repo."""
    token = os.environ.get("SITE_TOKEN")
    if not token:
        sys.exit("SITE_TOKEN is not set.")
    with httpx.Client(timeout=HTTP_TIMEOUT_SECONDS) as http:
        github = GitHubClient(http, token, args.site_repo, AUTHOR)
        result = SitePublishOrchestrator(github).run(args.docx.read_bytes(), args.pdf.read_bytes())
    if result.status == PublishStatus.UNCHANGED:
        summary = "The website already has this version of the resume."
    else:
        changes = change_summary(ResumeChanges(added=result.added, removed=result.removed))
        summary = f"Published to the website in commit {result.commit_sha}.\n\n{changes}"
    print(summary)
    if step_summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(step_summary, "a", encoding="utf-8") as file:
            file.write(summary + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(prog="resume-pipeline")
    commands = parser.add_subparsers(dest="command", required=True)

    parse_command = commands.add_parser("parse", help="print the JSON the website would get from a Word file")
    parse_command.add_argument("docx", type=Path)
    parse_command.set_defaults(handler=parse)

    publish_command = commands.add_parser("publish", help="export the PDF with Word and push both files")
    publish_command.add_argument("docx", type=Path)
    publish_command.add_argument("--repo", type=Path, default=DEFAULT_SOURCE_REPO, help="clone of the resume repo")
    publish_command.set_defaults(handler=publish)

    site_command = commands.add_parser("publish-site", help="check the files and update the website (CI)")
    site_command.add_argument("--docx", type=Path, default=Path(SOURCE_DOCX_NAME))
    site_command.add_argument("--pdf", type=Path, default=Path(SOURCE_PDF_NAME))
    site_command.add_argument("--site-repo", default=DEFAULT_SITE_REPO)
    site_command.set_defaults(handler=publish_site)

    args = parser.parse_args()
    args.handler(args)


if __name__ == "__main__":
    main()
