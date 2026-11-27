"""Thin wrapper around the git command line for one local repository."""

import subprocess
from pathlib import Path


class GitError(RuntimeError):
    """A git command failed."""


class GitClient:
    """Runs git commands in one local clone."""

    def __init__(self, repo: Path) -> None:
        self._repo = repo

    def pull(self) -> None:
        self._git("pull", "--ff-only")

    def has_changes(self, *paths: str) -> bool:
        return bool(self._git("status", "--porcelain", "--", *paths).strip())

    def commit_and_push(self, message: str, *paths: str) -> None:
        self._git("add", "--", *paths)
        self._git("commit", "--message", message, "--", *paths)
        self._git("push")

    def _git(self, *args: str) -> str:
        result = subprocess.run(["git", "-C", str(self._repo), *args], capture_output=True, text=True)
        if result.returncode != 0:
            raise GitError(f"git {args[0]} failed: {result.stderr.strip()}")
        return result.stdout
