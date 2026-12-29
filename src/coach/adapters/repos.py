"""Copies a repository into the materials folder so an interview cannot change the original."""

import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from coach.domain.errors import ValidationError

CLONE_TIMEOUT_SECONDS = 180
HISTORY_DEPTH = 50

_UNSAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


class GitRepoLibrary:
    """Keeps one fresh copy of each repository under a fixed folder."""

    def __init__(self, repos_dir: Path) -> None:
        """Set the folder that holds the copies."""
        self._repos_dir = repos_dir

    def fetch(self, source: str) -> Path:
        """Copy the latest commit of an https link or local repository; return its folder."""
        url, name = _resolve_source(source.strip())
        target = self._repos_dir / name
        try:
            self._repos_dir.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix=".copy-", dir=self._repos_dir) as staging:
                copy = Path(staging) / "repo"
                _clone(url, copy)
                if target.exists():
                    shutil.rmtree(target)
                copy.rename(target)
        except OSError as exc:
            raise ValidationError("repo", f"could not be copied: {exc}") from exc
        return target


def _resolve_source(source: str) -> tuple[str, str]:
    if source.startswith("https://"):
        parts = urlsplit(source)
        path = [part for part in parts.path.removesuffix(".git").split("/") if part]
        if not parts.hostname or len(path) < 2:  # noqa: PLR2004 - owner and repository
            raise ValidationError(
                "repo", "must link to a repository, like https://github.com/owner/name"
            )
        owner, repo = path[0], path[1].removesuffix(".git")
        return f"https://{parts.netloc}/{owner}/{repo}", _safe_name(f"{owner}-{repo}")

    folder = Path(source).expanduser()
    if not source or not folder.is_absolute() or not folder.is_dir():
        raise ValidationError("repo", "must be an https link or the full path of a folder")
    if not (folder / ".git").exists():
        raise ValidationError("repo", "is not a Git repository; run git init and commit first")
    folder = folder.resolve()
    return folder.as_uri(), _safe_name(folder.name)


def _safe_name(name: str) -> str:
    return _UNSAFE_NAME.sub("-", name).strip(".-") or "repo"


def _clone(url: str, copy: Path) -> None:
    command = ["git", "clone", "--quiet", "--single-branch", f"--depth={HISTORY_DEPTH}"]
    try:
        subprocess.run(  # noqa: S603 - no shell; the URL is validated and follows "--"
            [*command, "--", url, str(copy)],
            check=True,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=CLONE_TIMEOUT_SECONDS,
            stdin=subprocess.DEVNULL,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1"},
        )
    except subprocess.TimeoutExpired as exc:
        raise ValidationError("repo", "took too long to copy") from exc
    except subprocess.CalledProcessError as exc:
        reason = exc.stderr.strip().splitlines()
        raise ValidationError(
            "repo", f"could not be copied: {reason[-1] if reason else 'git failed'}"
        ) from exc
