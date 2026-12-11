"""Implementation of 'groupctl init'."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from groupctl.config import PROTOCOL_VERSION
from groupctl.git_ops import run_git


def setup_init_parser(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("init", help="Initialize a new group collaboration repository")
    parser.add_argument("--group-id", required=True, help="Unique identifier for the group (e.g., G-12)")
    parser.add_argument("--canonical-branch", default="main", help="Canonical branch name (default: main)")
    parser.add_argument("--assignment-file", default=".group/assignment/assignment.md", help="Path to assignment file")
    parser.add_argument("--repo-dir", default=".", help="Root directory for the repository")
    parser.set_defaults(func=handle_init)


def handle_init(args: argparse.Namespace) -> int:
    root = Path(args.repo_dir).resolve()
    group_dir = root / ".group"

    group_dir.mkdir(parents=True, exist_ok=True)
    (group_dir / "assignment").mkdir(parents=True, exist_ok=True)
    (group_dir / "members").mkdir(parents=True, exist_ok=True)
    (group_dir / "events").mkdir(parents=True, exist_ok=True)
    (group_dir / "final").mkdir(parents=True, exist_ok=True)
    (group_dir / "local").mkdir(parents=True, exist_ok=True)

    # 1. group.json
    group_json_path = group_dir / "group.json"
    group_config_data = {
        "protocol_version": PROTOCOL_VERSION,
        "group_id": args.group_id,
        "canonical_branch": args.canonical_branch,
        "assignment_file": args.assignment_file,
    }
    with open(group_json_path, "w", encoding="utf-8") as f:
        json.dump(group_config_data, f, indent=2, ensure_ascii=False)

    # 2. assignment.md
    assignment_path = root / args.assignment_file
    if not assignment_path.exists():
        assignment_path.parent.mkdir(parents=True, exist_ok=True)
        with open(assignment_path, "w", encoding="utf-8") as f:
            f.write(
                f"# Assignment: Group {args.group_id}\n\n"
                "## Objectives\n"
                "- Cooperate effectively across human + AI pairs.\n"
                "- Produce one canonical group result.\n"
            )

    # 3. .group/local/.gitkeep
    gitkeep = group_dir / "local" / ".gitkeep"
    if not gitkeep.exists():
        gitkeep.touch()

    # 4. Check or initialize git if needed
    git_dir = root / ".git"
    if not git_dir.exists():
        try:
            run_git(["init", "-b", args.canonical_branch], cwd=root)
            print(f"Initialized empty Git repository in {root} on branch '{args.canonical_branch}'.")
        except Exception:
            try:
                run_git(["init"], cwd=root)
                run_git(["checkout", "-b", args.canonical_branch], cwd=root)
            except Exception as e:
                print(f"Warning: git init failed ({e}). Please ensure git is initialized.")

    # 5. Add .group/local to .gitignore if not present
    gitignore_path = root / ".gitignore"
    local_ignore = ".group/local/*\n!.group/local/.gitkeep\n"
    if gitignore_path.exists():
        content = gitignore_path.read_text(encoding="utf-8")
        if ".group/local" not in content:
            with open(gitignore_path, "a", encoding="utf-8") as f:
                f.write("\n# groupctl local cache\n" + local_ignore)
    else:
        with open(gitignore_path, "w", encoding="utf-8") as f:
            f.write("# groupctl local cache\n" + local_ignore)

    print(f"Successfully initialized group repository layout for {args.group_id} at {root}")
    print(f"Canonical branch set to '{args.canonical_branch}'.")
    return 0
