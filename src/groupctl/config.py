"""Configuration and repository discovery for groupctl."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

PROTOCOL_VERSION = "0.1"


class GroupctlError(Exception):
    """Base exception for groupctl errors."""
    pass


class RepositoryNotFoundError(GroupctlError):
    """Raised when not inside a group collaboration repository."""
    pass


@dataclass
class GroupConfig:
    protocol_version: str
    group_id: str
    canonical_branch: str
    assignment_file: str
    root_dir: Path

    @property
    def group_dir(self) -> Path:
        return self.root_dir / ".group"

    @property
    def members_dir(self) -> Path:
        return self.group_dir / "members"

    @property
    def events_dir(self) -> Path:
        return self.group_dir / "events"

    @property
    def final_dir(self) -> Path:
        return self.group_dir / "final"

    @property
    def local_dir(self) -> Path:
        return self.group_dir / "local"


def find_repo_root(start_path: Optional[Path] = None) -> Path:
    """Find the root of the repository by looking for .group/group.json or .git."""
    override = os.environ.get("GROUPCTL_DIR")
    if override:
        path = Path(override).resolve()
        if (path / ".group" / "group.json").exists():
            return path
        return path

    curr = (start_path or Path.cwd()).resolve()
    for parent in [curr, *curr.parents]:
        if (parent / ".group" / "group.json").exists():
            return parent
        if (parent / ".git").exists():
            return parent

    # Fallback to current directory if nothing found
    return curr


def load_group_config(repo_root: Optional[Path] = None) -> GroupConfig:
    """Load .group/group.json from repository root."""
    root = repo_root or find_repo_root()
    group_json_path = root / ".group" / "group.json"

    if not group_json_path.exists():
        raise RepositoryNotFoundError(
            f"Repository group configuration not found at {group_json_path}. "
            f"Run 'groupctl init' first."
        )

    with open(group_json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    return GroupConfig(
        protocol_version=data.get("protocol_version", PROTOCOL_VERSION),
        group_id=data["group_id"],
        canonical_branch=data.get("canonical_branch", "main"),
        assignment_file=data.get("assignment_file", ".group/assignment/assignment.md"),
        root_dir=root,
    )


def get_current_person_id(config: GroupConfig) -> Optional[str]:
    """Determine the current person_id from environment, local config, or git config."""
    # 1. Environment variable
    env_id = os.environ.get("GROUPCTL_PERSON_ID")
    if env_id:
        return env_id.strip()

    # 2. .group/local/config.json
    local_cfg = config.local_dir / "config.json"
    if local_cfg.exists():
        try:
            with open(local_cfg, "r", encoding="utf-8") as f:
                data = json.load(f)
                val = data.get("person_id")
                if val:
                    return str(val).strip()
        except Exception:
            pass

    return None


def set_local_person_id(config: GroupConfig, person_id: str) -> None:
    """Save the local person_id to .group/local/config.json."""
    config.local_dir.mkdir(parents=True, exist_ok=True)
    local_cfg = config.local_dir / "config.json"
    data: dict[str, Any] = {}
    if local_cfg.exists():
        try:
            with open(local_cfg, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = {}
    data["person_id"] = person_id
    with open(local_cfg, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
