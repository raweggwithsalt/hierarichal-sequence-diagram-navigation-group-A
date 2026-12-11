"""Implementation of 'groupctl status'."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict

from groupctl.config import get_current_person_id, load_group_config
from groupctl.event_model import list_events
from groupctl.git_ops import (
    fetch_all,
    get_ahead_behind,
    get_current_branch,
    get_current_commit,
    get_uncommitted_changes,
    run_git,
)


def setup_status_parser(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("status", help="Show current collaboration status")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Output status as structured JSON")
    parser.add_argument("--no-fetch", action="store_true", help="Do not fetch remote changes")
    parser.set_defaults(func=handle_status)


def handle_status(args: argparse.Namespace) -> int:
    config = load_group_config()
    person_id = get_current_person_id(config) or "UNKNOWN"

    if not args.no_fetch:
        try:
            fetch_all(cwd=config.root_dir)
        except Exception:
            pass

    current_branch = get_current_branch(cwd=config.root_dir) or "(detached HEAD)"
    try:
        current_commit = get_current_commit(cwd=config.root_dir, short=True)
    except Exception:
        current_commit = "N/A"

    uncommitted = get_uncommitted_changes(cwd=config.root_dir)

    # Check canonical branch commit
    canonical_commit = "N/A"
    ahead, behind = 0, 0
    try:
        proc = run_git(["rev-parse", "--short", config.canonical_branch], cwd=config.root_dir, check=False)
        if proc.returncode == 0:
            canonical_commit = proc.stdout.strip()
            if current_branch != "(detached HEAD)":
                ahead, behind = get_ahead_behind(current_branch, config.canonical_branch, cwd=config.root_dir)
    except Exception:
        pass

    # Read events
    all_events = list_events(config.events_dir)

    # Read last sync time
    last_sync_file = config.local_dir / "last_sync.json"
    last_sync_time = None
    if last_sync_file.exists():
        try:
            with open(last_sync_file, "r", encoding="utf-8") as f:
                last_sync_time = json.load(f).get("timestamp")
        except Exception:
            pass

    new_events = [
        ev for ev in all_events
        if not last_sync_time or ev.get("created_at", "") > last_sync_time
    ]

    my_changes = [
        ev for ev in all_events
        if ev.get("event_type") == "change_published" and ev.get("person_id") == person_id
    ]

    blockers = [
        ev for ev in all_events
        if ev.get("event_type") == "blocker"
    ]

    test_results = [
        ev for ev in all_events
        if ev.get("event_type") == "test_result"
    ]
    latest_test = test_results[-1] if test_results else None

    # Recommend next action
    if blockers:
        recommendation = f"Resolve active blocker: {blockers[-1].get('summary')}"
    elif uncommitted:
        recommendation = f"You have {len(uncommitted)} uncommitted file(s). Review and run 'PUB' when ready."
    elif new_events:
        recommendation = f"There are {len(new_events)} new group event(s). Run 'SYNC' to inspect updates."
    elif behind > 0:
        recommendation = f"Your branch is {behind} commit(s) behind '{config.canonical_branch}'. Run 'SYNC' to bring up to date."
    else:
        recommendation = "Working branch is up to date with group state."

    status_data: Dict[str, Any] = {
        "person_id": person_id,
        "group_id": config.group_id,
        "branch": current_branch,
        "current_commit": current_commit,
        "canonical_branch": config.canonical_branch,
        "canonical_commit": canonical_commit,
        "ahead_canonical": ahead,
        "behind_canonical": behind,
        "uncommitted_files": uncommitted,
        "uncommitted_count": len(uncommitted),
        "total_events_count": len(all_events),
        "new_events_count": len(new_events),
        "my_published_changes_count": len(my_changes),
        "active_blockers_count": len(blockers),
        "latest_test_result": latest_test.get("automated_result") if latest_test else None,
        "recommended_next_action": recommendation,
    }

    if args.as_json:
        print(json.dumps(status_data, indent=2, ensure_ascii=False))
        return 0

    print("=" * 60)
    print(f" GROUP COLLABORATION STATUS - Group: {config.group_id}")
    print("=" * 60)
    print(f" Identity:           {person_id}")
    print(f" Current Branch:     {current_branch} (@ {current_commit})")
    print(f" Canonical Branch:   {config.canonical_branch} (@ {canonical_commit})")
    print(f" Branch vs Canonical: {ahead} commit(s) ahead, {behind} commit(s) behind")
    print(f" Uncommitted Files:  {len(uncommitted)}")
    if uncommitted:
        for u in uncommitted[:5]:
            print(f"   - {u}")
        if len(uncommitted) > 5:
            print(f"   ... and {len(uncommitted) - 5} more")

    print("-" * 60)
    print(f" Group Events:       {len(all_events)} total, {len(new_events)} new since last sync")
    print(f" My Changes:         {len(my_changes)} published")
    print(f" Active Blockers:    {len(blockers)}")
    if latest_test:
        print(f" Latest Test Run:    {latest_test.get('automated_result')} ({latest_test.get('summary', '')})")
    print("-" * 60)
    print(f" Recommended Action: {recommendation}")
    print("=" * 60)
    return 0
