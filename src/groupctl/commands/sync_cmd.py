"""Implementation of 'groupctl sync'."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

from groupctl.config import get_current_person_id, load_group_config
from groupctl.event_model import current_utc_iso, list_events, sync_events_from_branches
from groupctl.git_ops import (
    fetch_all,
    get_ahead_behind,
    get_current_branch,
    get_current_commit,
    get_uncommitted_changes,
    is_clean,
    run_git,
)


def setup_sync_parser(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("sync", help="Synchronize context with group repository")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Output sync results as JSON")
    parser.add_argument("--merge-canonical", action="store_true", help="Merge accepted canonical branch into current work branch if clean")
    parser.add_argument("--no-fetch", action="store_true", help="Do not run git fetch")
    parser.set_defaults(func=handle_sync)


def handle_sync(args: argparse.Namespace) -> int:
    config = load_group_config()
    person_id = get_current_person_id(config) or "UNKNOWN"

    curr_branch = get_current_branch(cwd=config.root_dir) or "HEAD"
    try:
        curr_commit = get_current_commit(cwd=config.root_dir, short=True)
    except Exception:
        curr_commit = "N/A"

    uncommitted = get_uncommitted_changes(cwd=config.root_dir)

    # 1. Fetch remote branches
    if not args.no_fetch:
        try:
            fetch_all(cwd=config.root_dir)
        except Exception as e:
            print(f"Notice: git fetch encountered: {e}")

    # Discover and sync event files across all branches into local .group/events
    sync_events_from_branches(config.root_dir)

    # 2. Check canonical branch
    canonical_commit = "N/A"
    ahead, behind = 0, 0
    canonical_merged = False
    try:
        p = run_git(["rev-parse", "--short", config.canonical_branch], cwd=config.root_dir, check=False)
        if p.returncode == 0:
            canonical_commit = p.stdout.strip()
            if curr_branch != "HEAD" and curr_branch != config.canonical_branch:
                ahead, behind = get_ahead_behind(curr_branch, config.canonical_branch, cwd=config.root_dir)
                if args.merge_canonical and behind > 0:
                    if is_clean(cwd=config.root_dir):
                        try:
                            run_git(["merge", config.canonical_branch, "-m", f"Sync: merge {config.canonical_branch} into {curr_branch}"], cwd=config.root_dir)
                            canonical_merged = True
                            curr_commit = get_current_commit(cwd=config.root_dir, short=True)
                        except Exception as me:
                            print(f"Warning: merge canonical failed: {me}")
    except Exception:
        pass

    # 3. Read newly published events since last sync
    last_sync_file = config.local_dir / "last_sync.json"
    last_sync_time = None
    if last_sync_file.exists():
        try:
            with open(last_sync_file, "r", encoding="utf-8") as f:
                last_sync_time = json.load(f).get("timestamp")
        except Exception:
            pass

    all_events = list_events(config.events_dir)
    new_events = [
        ev for ev in all_events
        if not last_sync_time or ev.get("created_at", "") > last_sync_time
    ]

    # Categorize new events
    new_published_changes = [e for e in new_events if e.get("event_type") == "change_published"]
    new_reviews = [e for e in new_events if e.get("event_type") == "review"]
    new_test_results = [e for e in new_events if e.get("event_type") == "test_result"]
    new_blockers = [e for e in new_events if e.get("event_type") == "blocker"]
    new_integrations = [e for e in new_events if e.get("event_type") == "integration_result"]

    # 4. Update last_sync.json
    now_ts = current_utc_iso()
    config.local_dir.mkdir(parents=True, exist_ok=True)
    with open(last_sync_file, "w", encoding="utf-8") as f:
        json.dump({"timestamp": now_ts, "person_id": person_id}, f, indent=2)

    result_data: Dict[str, Any] = {
        "sync_timestamp": now_ts,
        "person_id": person_id,
        "branch": curr_branch,
        "current_commit": curr_commit,
        "canonical_branch": config.canonical_branch,
        "canonical_commit": canonical_commit,
        "behind_canonical": behind,
        "canonical_merged": canonical_merged,
        "uncommitted_files": uncommitted,
        "new_events_count": len(new_events),
        "new_published_changes": new_published_changes,
        "new_reviews": new_reviews,
        "new_test_results": new_test_results,
        "new_blockers": new_blockers,
        "new_integrations": new_integrations,
    }

    if args.as_json:
        print(json.dumps(result_data, indent=2, ensure_ascii=False))
        return 0

    print("=" * 60)
    print(f" GROUP SYNC REPORT ({now_ts})")
    print("=" * 60)
    print(f" Current Branch:    {curr_branch} (@ {curr_commit})")
    print(f" Canonical Branch:  {config.canonical_branch} (@ {canonical_commit})")
    print(f" Behind Canonical:  {behind} commit(s)")
    if canonical_merged:
        print(f" [INFO] Successfully merged canonical branch '{config.canonical_branch}' into {curr_branch}.")
    elif behind > 0 and not args.merge_canonical:
        print(f" [NOTE] Use '--merge-canonical' to safely incorporate updates from {config.canonical_branch}.")

    print("-" * 60)
    print(f" New Events Found:  {len(new_events)}")

    if new_published_changes:
        print("\n [NEW PUBLISHED CHANGES]")
        for ch in new_published_changes:
            print(f"   * Change ID: {ch.get('change_id')} (by {ch.get('person_id')})")
            print(f"     Branch:    {ch.get('branch')} @ {ch.get('commit')}")
            print(f"     Summary:   {ch.get('summary')}")
            if ch.get("interface_changes"):
                print(f"     Interfaces changed: {', '.join(ch.get('interface_changes', []))}")

    if new_blockers:
        print("\n [ACTIVE BLOCKERS]")
        for bl in new_blockers:
            print(f"   * Blocker from {bl.get('person_id')}: {bl.get('summary')}")
            print(f"     Action requested: {bl.get('requested_action')}")

    if new_test_results:
        print("\n [RECENT TEST RESULTS]")
        for tr in new_test_results:
            print(f"   * Tested @ {tr.get('commit')}: {tr.get('automated_result')} - {tr.get('summary')}")

    if new_reviews:
        print("\n [NEW REVIEWS]")
        for rv in new_reviews:
            print(f"   * Review for {rv.get('change_id')}: {rv.get('verdict')} - {rv.get('summary')}")

    print("=" * 60)
    return 0
