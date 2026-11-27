import base64
import json
import subprocess
from pathlib import Path

import httpx
import pytest

from resume_pipeline.clients.git_client import GitClient, GitError
from resume_pipeline.clients.github_client import CommitAuthor, GitHubClient, blob_sha

AUTHOR = CommitAuthor(name="Sample Author", email="sample@example.com")
REPO_URL = "https://api.github.com/repos/owner/site"


class Recorder:
    """Answers requests from a route table and records what was sent."""

    def __init__(self, routes: dict[tuple[str, str], httpx.Response]) -> None:
        self.routes = routes
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.routes.get((request.method, str(request.url.copy_with(query=None))), httpx.Response(404))

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self))

    def body(self, method: str, url_end: str) -> list[dict]:
        return [
            json.loads(request.content)
            for request in self.requests
            if request.method == method and str(request.url).endswith(url_end)
        ]


def test_blob_sha_matches_git(tmp_path: Path):
    file = tmp_path / "a.txt"
    file.write_bytes(b"hello\n")

    expected = subprocess.run(["git", "hash-object", str(file)], capture_output=True, text=True).stdout.strip()

    assert blob_sha(b"hello\n") == expected


def test_missing_files_return_none():
    github = GitHubClient(Recorder({}).client(), "t", "owner/site", AUTHOR)

    assert github.get_text("src/data/resume.json", "main") is None
    assert github.get_blob_sha("public/resume.pdf", "main") is None


def test_reads_text_and_blob_sha():
    url = f"{REPO_URL}/contents/src/data/resume.json"
    recorder = Recorder({("GET", url): httpx.Response(200, text='{"summary": "x"}')})
    github = GitHubClient(recorder.client(), "t", "owner/site", AUTHOR)

    assert github.get_text("src/data/resume.json", "main") == '{"summary": "x"}'
    assert recorder.requests[0].headers["Accept"] == "application/vnd.github.raw+json"
    assert recorder.requests[0].url.params["ref"] == "main"


def test_commit_files_adds_one_commit_to_the_branch():
    recorder = Recorder(
        {
            ("GET", f"{REPO_URL}/git/ref/heads/main"): httpx.Response(200, json={"object": {"sha": "head"}}),
            ("GET", f"{REPO_URL}/git/commits/head"): httpx.Response(200, json={"tree": {"sha": "tree-0"}}),
            ("POST", f"{REPO_URL}/git/blobs"): httpx.Response(201, json={"sha": "blob"}),
            ("POST", f"{REPO_URL}/git/trees"): httpx.Response(201, json={"sha": "tree-1"}),
            ("POST", f"{REPO_URL}/git/commits"): httpx.Response(201, json={"sha": "commit-1"}),
            ("PATCH", f"{REPO_URL}/git/refs/heads/main"): httpx.Response(200, json={}),
        }
    )
    github = GitHubClient(recorder.client(), "t", "owner/site", AUTHOR)

    sha = github.commit_files("main", {"a.pdf": b"%PDF", "b.json": b"{}"}, "update resume")

    assert sha == "commit-1"
    assert [base64.b64decode(blob["content"]) for blob in recorder.body("POST", "/git/blobs")] == [b"%PDF", b"{}"]
    tree = recorder.body("POST", "/git/trees")[0]
    assert tree["base_tree"] == "tree-0"
    assert [entry["path"] for entry in tree["tree"]] == ["a.pdf", "b.json"]
    commit = recorder.body("POST", "/git/commits")[0]
    assert commit["parents"] == ["head"]
    assert commit["author"] == AUTHOR.model_dump()
    assert recorder.body("PATCH", "/git/refs/heads/main") == [{"sha": "commit-1", "force": False}]


def test_github_errors_raise():
    recorder = Recorder({("GET", f"{REPO_URL}/git/ref/heads/main"): httpx.Response(401, json={})})
    github = GitHubClient(recorder.client(), "t", "owner/site", AUTHOR)

    with pytest.raises(httpx.HTTPStatusError):
        github.commit_files("main", {"a.pdf": b"%PDF"}, "update resume")


def make_clone(tmp_path: Path) -> Path:
    """Return a clone of a new bare repository, with one commit pushed."""
    remote = tmp_path / "remote.git"
    clone = tmp_path / "clone"
    subprocess.run(["git", "init", "--bare", "-b", "main", str(remote)], check=True, capture_output=True)
    subprocess.run(["git", "clone", str(remote), str(clone)], check=True, capture_output=True)
    for key, value in (("user.name", "Sample Author"), ("user.email", "sample@example.com")):
        subprocess.run(["git", "-C", str(clone), "config", key, value], check=True)
    (clone / "README.md").write_text("resume\n")
    subprocess.run(["git", "-C", str(clone), "add", "README.md"], check=True)
    subprocess.run(["git", "-C", str(clone), "commit", "-m", "start"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(clone), "push", "-u", "origin", "main"], check=True, capture_output=True)
    return clone


def test_git_client_commits_and_pushes(tmp_path: Path):
    clone = make_clone(tmp_path)
    git = GitClient(clone)
    (clone / "resume.pdf").write_bytes(b"%PDF")

    assert git.has_changes("resume.pdf")
    git.commit_and_push("update resume", "resume.pdf")

    assert not git.has_changes("resume.pdf")
    remote = str(tmp_path / "remote.git")
    log = subprocess.run(["git", "-C", remote, "log", "--oneline"], capture_output=True, text=True)
    assert "update resume" in log.stdout


def test_git_errors_raise(tmp_path: Path):
    with pytest.raises(GitError, match="git pull failed"):
        GitClient(tmp_path).pull()
