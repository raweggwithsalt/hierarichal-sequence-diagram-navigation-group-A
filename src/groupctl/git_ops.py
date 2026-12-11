"""Git operations wrapper for groupctl."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import List, Optional, Tuple


class GitError(Exception):
    """Raised when a Git command fails."""
    def __init__(self, message: str, returncode: int = 1, stdout: str = "", stderr: str = ""):
        super().__init__(message)
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def run_git(args: List[str], cwd: Optional[Path] = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    """Execute a git command and return the result."""
    proc = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and proc.returncode != 0:
        raise GitError(
            f"Git command failed: git {' '.join(args)}\nError: {proc.stderr.strip() or proc.stdout.strip()}",
            returncode=proc.returncode,
            stdout=proc.stdout,
            stderr=proc.stderr,
        )
    return proc


def get_current_branch(cwd: Optional[Path] = None) -> Optional[str]:
    """Return the name of the current branch, or None if in detached HEAD."""
    proc = run_git(["rev-parse", "--abbrev-ref", "HEAD"], cwd=cwd, check=False)
    if proc.returncode == 0:
        val = proc.stdout.strip()
        return None if val == "HEAD" else val
    return None


def get_current_commit(cwd: Optional[Path] = None, short: bool = False) -> str:
    """Return the current commit hash."""
    args = ["rev-parse", "--short", "HEAD"] if short else ["rev-parse", "HEAD"]
    proc = run_git(args, cwd=cwd)
    return proc.stdout.strip()


def get_uncommitted_changes(cwd: Optional[Path] = None) -> List[str]:
    """Return a list of changed/uncommitted file paths."""
    proc = run_git(["status", "--porcelain"], cwd=cwd)
    lines = proc.stdout.splitlines()
    files = []
    for line in lines:
        if len(line) > 3:
            files.append(line[3:].strip())
    return files


def is_clean(cwd: Optional[Path] = None) -> bool:
    """Check if the working tree is clean."""
    return len(get_uncommitted_changes(cwd=cwd)) == 0


def fetch_all(cwd: Optional[Path] = None) -> None:
    """Fetch all remote branches and tags."""
    # Check if a remote exists before fetching
    remotes = run_git(["remote"], cwd=cwd, check=False).stdout.strip().splitlines()
    if remotes:
        run_git(["fetch", "--all", "--prune"], cwd=cwd, check=False)


def get_diff(
    from_ref: Optional[str] = None,
    to_ref: Optional[str] = None,
    files: Optional[List[str]] = None,
    stat_only: bool = False,
    cwd: Optional[Path] = None,
) -> str:
    """Get git diff between commits or against working tree."""
    args = ["diff"]
    if stat_only:
        args.append("--stat")
    if from_ref and to_ref:
        args.append(f"{from_ref}..{to_ref}")
    elif from_ref:
        args.append(from_ref)
    if files:
        args.append("--")
        args.extend(files)
    proc = run_git(args, cwd=cwd)
    return proc.stdout


def get_conflicted_files(cwd: Optional[Path] = None) -> List[str]:
    """Return files currently with merge conflicts."""
    proc = run_git(["diff", "--name-only", "--diff-filter=U"], cwd=cwd, check=False)
    if proc.returncode == 0:
        return [f.strip() for f in proc.stdout.strip().splitlines() if f.strip()]
    return []


def has_conflicts(cwd: Optional[Path] = None) -> bool:
    """Return True if there are currently unmerged conflict files."""
    return len(get_conflicted_files(cwd=cwd)) > 0


def get_ahead_behind(branch: str, target: str, cwd: Optional[Path] = None) -> Tuple[int, int]:
    """Return (ahead_count, behind_count) of branch relative to target."""
    proc = run_git(["rev-list", "--left-right", "--count", f"{branch}...{target}"], cwd=cwd, check=False)
    if proc.returncode == 0:
        parts = proc.stdout.strip().split()
        if len(parts) == 2:
            return int(parts[0]), int(parts[1])
    return 0, 0


def is_commit_ancestor(ancestor_commit: str, target_commit: str, cwd: Optional[Path] = None) -> bool:
    """Check if ancestor_commit is reachable from target_commit."""
    proc = run_git(["merge-base", "--is-ancestor", ancestor_commit, target_commit], cwd=cwd, check=False)
    return proc.returncode == 0


def git_add_commit_push(
    files: List[str],
    message: str,
    branch: Optional[str] = None,
    remote: str = "origin",
    cwd: Optional[Path] = None,
) -> str:
    """Stage files, commit, and push if remote exists. Return commit hash."""
    run_git(["add", *files], cwd=cwd)
    run_git(["commit", "-m", message], cwd=cwd)
    commit_hash = get_current_commit(cwd=cwd)

    remotes = run_git(["remote"], cwd=cwd, check=False).stdout.strip().splitlines()
    if remotes:
        curr_b = branch or get_current_branch(cwd=cwd)
        if curr_b:
            run_git(["push", "-u", remote, curr_b], cwd=cwd, check=False)

    return commit_hash
