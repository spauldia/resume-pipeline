"""Thin wrapper around the GitHub REST API for one repository."""

import base64
import hashlib

import httpx
from pydantic import BaseModel

from resume_pipeline.constants import GITHUB_API_URL, GITHUB_API_VERSION


class CommitAuthor(BaseModel):
    """Name and email recorded on commits."""

    name: str
    email: str


def blob_sha(content: bytes) -> str:
    """Return the SHA git gives a file with this content."""
    return hashlib.sha1(b"blob %d\0" % len(content) + content).hexdigest()


class GitHubClient:
    """Reads files from and commits files to one branch of a repository."""

    def __init__(self, http: httpx.Client, token: str, repo: str, author: CommitAuthor) -> None:
        self._http = http
        self._repo_url = f"{GITHUB_API_URL}/repos/{repo}"
        self._author = author
        self._headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": GITHUB_API_VERSION,
        }

    def get_text(self, path: str, branch: str) -> str | None:
        """Return a file's text, or None when it does not exist."""
        response = self._http.get(
            f"{self._repo_url}/contents/{path}",
            params={"ref": branch},
            headers={**self._headers, "Accept": "application/vnd.github.raw+json"},
        )
        if response.status_code == httpx.codes.NOT_FOUND:
            return None
        response.raise_for_status()
        return response.text

    def get_blob_sha(self, path: str, branch: str) -> str | None:
        """Return a file's git blob SHA, or None when it does not exist."""
        response = self._http.get(f"{self._repo_url}/contents/{path}", params={"ref": branch}, headers=self._headers)
        if response.status_code == httpx.codes.NOT_FOUND:
            return None
        response.raise_for_status()
        return response.json()["sha"]

    def commit_files(self, branch: str, files: dict[str, bytes], message: str) -> str:
        """Add one commit to the branch that writes the files, and return its SHA."""
        head = self._request("GET", f"/git/ref/heads/{branch}")["object"]["sha"]
        base_tree = self._request("GET", f"/git/commits/{head}")["tree"]["sha"]
        entries = [
            {"path": path, "mode": "100644", "type": "blob", "sha": self._create_blob(content)}
            for path, content in files.items()
        ]
        tree = self._request("POST", "/git/trees", {"base_tree": base_tree, "tree": entries})["sha"]
        author = self._author.model_dump()
        commit = self._request(
            "POST",
            "/git/commits",
            {"message": message, "tree": tree, "parents": [head], "author": author, "committer": author},
        )["sha"]
        self._request("PATCH", f"/git/refs/heads/{branch}", {"sha": commit, "force": False})
        return commit

    def _create_blob(self, content: bytes) -> str:
        payload = {"content": base64.b64encode(content).decode(), "encoding": "base64"}
        return self._request("POST", "/git/blobs", payload)["sha"]

    def _request(self, method: str, path: str, payload: dict | None = None) -> dict:
        response = self._http.request(method, f"{self._repo_url}{path}", json=payload, headers=self._headers)
        response.raise_for_status()
        return response.json()
