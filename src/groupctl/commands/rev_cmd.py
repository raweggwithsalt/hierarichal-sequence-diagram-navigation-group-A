"""Implementation of 'groupctl rev' and review recording."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import List

from groupctl.config import (
    GroupctlError,
    get_current_person_id,
    load_group_config,
)
from groupctl.event_model import (
    VALID_REVIEW_VERDICTS,
    create_event_dict,
    find_change_published_event,
    save_event,
)
from groupctl.git_ops import get_current_branch, get_diff, run_git


def setup_rev_parser(subparsers: argparse._SubParsersAction) -> None:
    # 1. groupctl rev <change_id>
    rev_parser = subparsers.add_parser("rev", help="Inspect a published change for review")
    rev_parser.add_argument("change_id", help="The change_id to review (e.g. C-17)")
    rev_parser.set_defaults(func=handle_rev)

    # 2. groupctl rev-record
    rec_parser = subparsers.add_parser("rev-record", help="Publish a review event")
    rec_parser.add_argument("--change-id", required=True, help="Change ID being reviewed")
    rec_parser.add_argument("--verdict", required=True, choices=list(VALID_REVIEW_VERDICTS), help="Review verdict")
    rec_parser.add_argument("--summary", required=True, help="Overall review summary")
    rec_parser.add_argument("--issue", action="append", default=[], dest="issues", help="Issue or risk discovered")
    rec_parser.add_argument("--test-run", action="append", default=[], dest="tests_run", help="Test run during review")
    rec_parser.add_argument("--no-push", action="store_true", help="Do not push event to remote")
    rec_parser.add_argument("--json", action="store_true", dest="as_json", help="Output event as JSON")
    rec_parser.set_defaults(func=handle_rev_record)


def handle_rev(args: argparse.Namespace) -> int:
    config = load_group_config()
    change_event = find_change_published_event(config.events_dir, args.change_id)
    if not change_event:
        raise GroupctlError(f"Change '{args.change_id}' not found.")

    source_branch = change_event.get("branch")
    source_commit = change_event.get("commit")

    print("=" * 60)
    print(f" CODE REVIEW PREPARATION: {args.change_id}")
    print("=" * 60)
    print(f" Author:      {change_event.get('person_id')}")
    print(f" Branch:      {source_branch} @ {source_commit}")
    print(f" Summary:     {change_event.get('summary')}")
    print(f" Files:       {', '.join(change_event.get('files_changed', []))}")
    if change_event.get("interface_changes"):
        print(f" Interfaces:  {', '.join(change_event.get('interface_changes', []))}")
    if change_event.get("known_issues"):
        print(f" Known Issues: {', '.join(change_event.get('known_issues', []))}")
    if change_event.get("tests_run"):
        print(f" Tests Run:   {', '.join(change_event.get('tests_run', []))}")

    print("-" * 60)
    print(" [GIT DIFF STAT]")
    stat_proc = run_git(["show", "--stat", source_commit], cwd=config.root_dir, check=False)
    if stat_proc.returncode == 0:
        print(stat_proc.stdout)

    print(" To record review findings, run:")
    print(f"   groupctl rev-record --change-id {args.change_id} --verdict [accept|accept_with_changes|reject|needs_more_evidence] --summary '<verdict rationale>'")
    print("=" * 60)
    return 0


def handle_rev_record(args: argparse.Namespace) -> int:
    config = load_group_config()
    person_id = get_current_person_id(config) or "UNKNOWN"

    event = create_event_dict(
        event_type="review",
        group_id=config.group_id,
        person_id=person_id,
        change_id=args.change_id,
        verdict=args.verdict,
        summary=args.summary,
        issues=args.issues,
        tests_run=args.tests_run,
    )

    event_path = save_event(event, config.events_dir)
    print(f"Created review event: {event['event_id']}")

    rel_path = f".group/events/{event_path.name}"
    run_git(["add", rel_path], cwd=config.root_dir)
    run_git(["commit", "-m", f"chore(group): record review for {args.change_id} ({args.verdict})"], cwd=config.root_dir)

    if not args.no_push:
        curr_b = get_current_branch(cwd=config.root_dir)
        if curr_b:
            run_git(["push", "origin", curr_b], cwd=config.root_dir, check=False)

    if args.as_json:
        print(json.dumps(event, indent=2, ensure_ascii=False))
        return 0

    print(f"Published review for {args.change_id}: verdict={args.verdict}")
    return 0
