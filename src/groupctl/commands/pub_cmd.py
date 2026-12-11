"""Implementation of 'groupctl pub'."""

from __future__ import annotations

import argparse
import json
import secrets
from pathlib import Path
from typing import List, Optional

from groupctl.config import (
    GroupctlError,
    get_current_person_id,
    load_group_config,
)
from groupctl.event_model import create_event_dict, save_event
from groupctl.git_ops import (
    get_current_branch,
    get_current_commit,
    get_diff,
    get_uncommitted_changes,
    git_add_commit_push,
    run_git,
)


def setup_pub_parser(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("pub", help="Publish a local completed contribution")
    parser.add_argument("--summary", required=True, help="Summary description of the contribution")
    parser.add_argument("--change-id", help="Explicit change ID (e.g. C-17). Defaults to auto-generated.")
    parser.add_argument("--files", nargs="*", help="Files to commit (defaults to all modified/uncommitted)")
    parser.add_argument("--interface-change", action="append", default=[], dest="interface_changes", help="Document an interface or assumption change")
    parser.add_argument("--test-run", action="append", default=[], dest="tests_run", help="Document a test command that was executed")
    parser.add_argument("--known-issue", action="append", default=[], dest="known_issues", help="Document a known issue or limitation")
    parser.add_argument("--not-for-integration", action="store_true", help="Mark change as NOT proposed for integration yet")
    parser.add_argument("--skip-git-commit", action="store_true", help="Do not create a code commit; use current HEAD")
    parser.add_argument("--no-push", action="store_true", help="Do not push branch/events to remote")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Output event details as JSON")
    parser.set_defaults(func=handle_pub)


def handle_pub(args: argparse.Namespace) -> int:
    config = load_group_config()
    person_id = get_current_person_id(config)
    if not person_id:
        raise GroupctlError("person_id is not set. Run 'groupctl config set-person <id>' or set GROUPCTL_PERSON_ID.")

    curr_branch = get_current_branch(cwd=config.root_dir)
    if not curr_branch:
        raise GroupctlError("Cannot publish from detached HEAD. Please checkout a personal work branch.")

    # Check branch naming convention according to 02_repository_contract.md
    expected_prefix = f"people/{person_id}/"
    if not curr_branch.startswith("people/"):
        print(f"Warning: Current branch '{curr_branch}' does not follow 'people/<person_id>/<topic>' convention.")

    # 1. Determine files changed & commit
    uncommitted = get_uncommitted_changes(cwd=config.root_dir)

    if not args.skip_git_commit:
        files_to_commit = args.files or uncommitted
        if not files_to_commit and not uncommitted:
            # Maybe work was already committed manually
            pass
        else:
            # Stage and commit code
            if files_to_commit:
                run_git(["add", *files_to_commit], cwd=config.root_dir)
                run_git(["commit", "-m", f"feat({person_id}): {args.summary}"], cwd=config.root_dir)

    curr_commit = get_current_commit(cwd=config.root_dir, short=True)

    # Inspect files changed in this commit
    try:
        proc = run_git(["diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD"], cwd=config.root_dir)
        files_changed = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    except Exception:
        files_changed = []

    # 2. Push branch if remote configured and not disabled
    if not args.no_push:
        remotes = run_git(["remote"], cwd=config.root_dir, check=False).stdout.strip().splitlines()
        if remotes:
            try:
                run_git(["push", "-u", "origin", curr_branch], cwd=config.root_dir, check=False)
            except Exception as e:
                print(f"Notice: git push branch returned: {e}")

    # 3. Generate change_id
    change_id = args.change_id or f"C-{person_id}-{secrets.token_hex(2)}"

    # 4. Create change_published event
    event = create_event_dict(
        event_type="change_published",
        group_id=config.group_id,
        person_id=person_id,
        related_events=[],
        change_id=change_id,
        branch=curr_branch,
        commit=curr_commit,
        summary=args.summary,
        files_changed=files_changed,
        interface_changes=args.interface_changes,
        tests_run=args.tests_run,
        known_issues=args.known_issues,
        proposed_for_integration=not args.not_for_integration,
    )

    event_path = save_event(event, config.events_dir)
    print(f"Created event: {event['event_id']} in {event_path.name}")

    # 5. Commit and push event file
    event_rel = f".group/events/{event_path.name}"
    run_git(["add", event_rel], cwd=config.root_dir)
    run_git(["commit", "-m", f"chore(group): publish change {change_id} by {person_id}"], cwd=config.root_dir)

    if not args.no_push:
        remotes = run_git(["remote"], cwd=config.root_dir, check=False).stdout.strip().splitlines()
        if remotes:
            try:
                run_git(["push", "origin", curr_branch], cwd=config.root_dir, check=False)
            except Exception:
                pass

    if args.as_json:
        print(json.dumps(event, indent=2, ensure_ascii=False))
        return 0

    print("=" * 60)
    print(f" CHANGE PUBLISHED SUCCESSFULLY: {change_id}")
    print("=" * 60)
    print(f" Person:      {person_id}")
    print(f" Branch:      {curr_branch}")
    print(f" Commit:      {curr_commit}")
    print(f" Summary:     {args.summary}")
    print(f" Files:       {', '.join(files_changed) or '(none)'}")
    if args.interface_changes:
        print(f" Interfaces:  {', '.join(args.interface_changes)}")
    if args.tests_run:
        print(f" Tests Run:   {', '.join(args.tests_run)}")
    print(f" Propose Int: {not args.not_for_integration}")
    print("=" * 60)
    return 0
