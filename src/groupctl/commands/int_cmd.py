"""Implementation of 'groupctl int' and integration recording."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from groupctl.config import (
    GroupctlError,
    get_current_person_id,
    load_group_config,
)
from groupctl.event_model import (
    create_event_dict,
    find_change_published_event,
    save_event,
)
from groupctl.git_ops import (
    fetch_all,
    get_conflicted_files,
    get_current_branch,
    get_current_commit,
    get_diff,
    has_conflicts,
    run_git,
)


def setup_int_parser(subparsers: argparse._SubParsersAction) -> None:
    # 1. groupctl int <change_id>
    int_parser = subparsers.add_parser("int", help="Integrate a published change into current branch")
    int_parser.add_argument("change_id", help="The change_id to integrate (e.g. C-17)")
    int_parser.add_argument("--diff-only", action="store_true", help="Only show the diff without attempting merge")
    int_parser.add_argument("--no-fetch", action="store_true", help="Skip remote fetch")
    int_parser.set_defaults(func=handle_int)

    # 2. groupctl int-record
    rec_parser = subparsers.add_parser("int-record", help="Record and publish an integration_result event")
    rec_parser.add_argument("--change-id", required=True, help="Integrated change ID")
    rec_parser.add_argument("--target-branch", help="Target branch name (defaults to current branch)")
    rec_parser.add_argument("--result", choices=["success", "failed", "needs_human"], default="success", help="Integration outcome")
    rec_parser.add_argument("--conflict", action="append", default=[], dest="conflicts", help="Conflicted file path")
    rec_parser.add_argument("--conflict-resolution", default="", help="Summary of how conflict was resolved")
    rec_parser.add_argument("--build", default="pass", choices=["pass", "fail", "not_applicable"], help="Build validation outcome")
    rec_parser.add_argument("--tests", default="pass", choices=["pass", "fail", "not_applicable"], help="Test validation outcome")
    rec_parser.add_argument("--semantic-review", default="pass", choices=["pass", "fail", "needs_review"], help="Semantic review outcome")
    rec_parser.add_argument("--summary", required=True, help="Summary of integration")
    rec_parser.add_argument("--no-push", action="store_true", help="Do not push event to remote")
    rec_parser.add_argument("--json", action="store_true", dest="as_json", help="Output event as JSON")
    rec_parser.set_defaults(func=handle_int_record)

    # 3. groupctl blocker
    blk_parser = subparsers.add_parser("blocker", help="Publish a blocker event when stuck")
    blk_parser.add_argument("--summary", required=True, help="Summary of the blocker")
    blk_parser.add_argument("--blocking-change-id", help="Associated change ID if any")
    blk_parser.add_argument("--requested-action", required=True, help="Action requested from humans")
    blk_parser.add_argument("--no-push", action="store_true", help="Do not push event to remote")
    blk_parser.set_defaults(func=handle_blocker)


def handle_int(args: argparse.Namespace) -> int:
    config = load_group_config()
    person_id = get_current_person_id(config) or "UNKNOWN"

    if not args.no_fetch:
        try:
            fetch_all(cwd=config.root_dir)
        except Exception:
            pass

    # 1. Locate change_published event
    change_event = find_change_published_event(config.events_dir, args.change_id)
    if not change_event:
        raise GroupctlError(f"No published change found with change_id '{args.change_id}' in {config.events_dir}")

    target_branch = get_current_branch(cwd=config.root_dir) or "HEAD"
    source_branch = change_event.get("branch")
    source_commit = change_event.get("commit")
    source_summary = change_event.get("summary")
    interfaces = change_event.get("interface_changes", [])

    print("=" * 60)
    print(f" INTEGRATION WORKFLOW: {args.change_id}")
    print("=" * 60)
    print(f" Source:    {source_branch} (@ {source_commit}) by {change_event.get('person_id')}")
    print(f" Target:    {target_branch}")
    print(f" Summary:   {source_summary}")
    if interfaces:
        print(f" Interfaces changed:")
        for iface in interfaces:
            print(f"   ! {iface}")

    # Inspect diff
    diff_text = get_diff(from_ref=target_branch, to_ref=source_commit, cwd=config.root_dir)
    print("-" * 60)
    print(f" [GIT DIFF STAT / PREVIEW]")
    stat_proc = run_git(["diff", "--stat", target_branch, source_commit], cwd=config.root_dir, check=False)
    if stat_proc.returncode == 0:
        print(stat_proc.stdout)
    else:
        print(f" (Unable to calculate direct diff between {target_branch} and {source_commit})")

    if args.diff_only:
        print("Diff-only mode requested. Integration stopped before merge.")
        return 0

    print("-" * 60)
    print(f" Attempting Git merge of commit {source_commit} into {target_branch}...")

    # Clear untracked event files that exist in source_commit to prevent git merge collision
    tree_proc = run_git(["ls-tree", "-r", "--name-only", source_commit, ".group/events"], cwd=config.root_dir, check=False)
    if tree_proc.returncode == 0:
        for fpath in tree_proc.stdout.splitlines():
            fp = config.root_dir / fpath.strip()
            if fp.exists():
                st_proc = run_git(["status", "--porcelain", fpath.strip()], cwd=config.root_dir, check=False)
                if st_proc.stdout.strip().startswith("??"):
                    fp.unlink()

    # Execute git merge
    merge_proc = run_git(
        ["merge", "--no-ff", source_commit, "-m", f"Merge change {args.change_id}: {source_summary}"],
        cwd=config.root_dir,
        check=False,
    )

    if merge_proc.returncode == 0:
        merge_commit = get_current_commit(cwd=config.root_dir, short=True)
        print(f"\n [LEVEL 1 GIT MERGE]: SUCCESS (Merge commit: {merge_commit})")
        print(" Next Steps:")
        print("   1. [Level 2 Mechanical]: Run project build and automated tests.")
        print("   2. [Level 3 Semantic]: AI Agent must verify semantic compatibility (check if assumptions broke).")
        print(f"   3. Record integration outcome with:\n      groupctl int-record --change-id {args.change_id} --summary 'Integrated successfully'")
        return 0
    else:
        # Conflicts occurred or merge failed
        if merge_proc.stdout.strip():
            print(f"Merge output:\n{merge_proc.stdout.strip()}")
        if merge_proc.stderr.strip():
            print(f"Merge error:\n{merge_proc.stderr.strip()}")
        conflicts = get_conflicted_files(cwd=config.root_dir)
        print(f"\n [LEVEL 1 GIT MERGE]: CONFLICT DETECTED!")
        print(f" Conflicted files ({len(conflicts)}):")
        for cf in conflicts:
            print(f"   * {cf}")
        print("\n [CRITICAL AGENT INSTRUCTIONS]:")
        print("   1. Inspect the conflict markers (<<<<<<< / ======= / >>>>>>>).")
        print("   2. Reason about BOTH sides' intent.")
        print("   3. Resolve the conflict deliberately and safely.")
        print("   4. If you cannot safely resolve it, run:")
        print(f"      groupctl blocker --summary 'Cannot safely resolve conflict in {', '.join(conflicts)}' --blocking-change-id {args.change_id} --requested-action 'Human review needed'")
        print("   5. After resolving and testing, commit the resolution and run:")
        print(f"      groupctl int-record --change-id {args.change_id} --conflict {' --conflict '.join(conflicts)} --conflict-resolution '<explanation>' --summary 'Resolved conflict and integrated'")
        return 1


def handle_int_record(args: argparse.Namespace) -> int:
    config = load_group_config()
    person_id = get_current_person_id(config) or "UNKNOWN"
    target_branch = args.target_branch or get_current_branch(cwd=config.root_dir) or "HEAD"

    merge_commit = None
    try:
        merge_commit = get_current_commit(cwd=config.root_dir, short=True)
    except Exception:
        pass

    event = create_event_dict(
        event_type="integration_result",
        group_id=config.group_id,
        person_id=person_id,
        change_id=args.change_id,
        target_branch=target_branch,
        result=args.result,
        merge_commit=merge_commit,
        conflicts=args.conflicts,
        conflict_resolution_summary=args.conflict_resolution if args.conflicts else None,
        verification={
            "build": args.build,
            "tests": args.tests,
            "semantic_review": args.semantic_review,
        },
        summary=args.summary,
    )

    event_path = save_event(event, config.events_dir)
    print(f"Created integration event: {event['event_id']} in {event_path.name}")

    # Commit event
    rel_path = f".group/events/{event_path.name}"
    run_git(["add", rel_path], cwd=config.root_dir)
    run_git(["commit", "-m", f"chore(group): record integration of {args.change_id} ({args.result})"], cwd=config.root_dir)

    if not args.no_push:
        remotes = run_git(["remote"], cwd=config.root_dir, check=False).stdout.strip().splitlines()
        if remotes:
            try:
                run_git(["push", "origin", target_branch], cwd=config.root_dir, check=False)
            except Exception:
                pass

    if args.as_json:
        print(json.dumps(event, indent=2, ensure_ascii=False))
        return 0

    print("Recorded and published integration_result event successfully.")
    return 0


def handle_blocker(args: argparse.Namespace) -> int:
    config = load_group_config()
    person_id = get_current_person_id(config) or "UNKNOWN"

    event = create_event_dict(
        event_type="blocker",
        group_id=config.group_id,
        person_id=person_id,
        summary=args.summary,
        blocking_change_id=args.blocking_change_id,
        requested_action=args.requested_action,
    )

    event_path = save_event(event, config.events_dir)
    print(f"Created blocker event: {event['event_id']}")

    rel_path = f".group/events/{event_path.name}"
    run_git(["add", rel_path], cwd=config.root_dir)
    run_git(["commit", "-m", f"alert(group): blocker reported by {person_id}: {args.summary}"], cwd=config.root_dir)

    if not args.no_push:
        curr_b = get_current_branch(cwd=config.root_dir)
        if curr_b:
            run_git(["push", "origin", curr_b], cwd=config.root_dir, check=False)

    print(f"Published blocker: '{args.summary}'. Group members will be alerted during next SYNC/STATUS.")
    return 0
