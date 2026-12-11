"""Implementation of 'groupctl test'."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path
from typing import List

from groupctl.config import (
    GroupctlError,
    get_current_person_id,
    load_group_config,
)
from groupctl.event_model import create_event_dict, save_event
from groupctl.git_ops import get_current_branch, get_current_commit, run_git


def setup_test_parser(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("test", help="Run tests and publish test_result event")
    parser.add_argument("scope", nargs="?", default="current_branch", help="Scope of test (e.g., current_branch, main, C-17)")
    parser.add_argument("--cmd", default="uv run pytest", help="Command to run tests (default: 'uv run pytest')")
    parser.add_argument("--human-check", action="append", default=[], dest="human_checks", help="Concrete procedure for human visual/interaction check")
    parser.add_argument("--no-record", action="store_true", help="Run tests without recording an event")
    parser.add_argument("--no-push", action="store_true", help="Do not push event to remote")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Output result as JSON")
    parser.set_defaults(func=handle_test)


def handle_test(args: argparse.Namespace) -> int:
    config = load_group_config()
    person_id = get_current_person_id(config) or "UNKNOWN"

    commit = "N/A"
    try:
        commit = get_current_commit(cwd=config.root_dir, short=True)
    except Exception:
        pass

    print("=" * 60)
    print(f" RUNNING AUTOMATED TESTS - Scope: {args.scope} (@ {commit})")
    print(f" Command: {args.cmd}")
    print("=" * 60)

    # Run the test command
    proc = subprocess.run(
        args.cmd,
        cwd=config.root_dir,
        shell=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    stdout = proc.stdout
    stderr = proc.stderr
    print(stdout)
    if stderr:
        print(stderr)

    # Parse test outcomes (e.g., pytest style)
    # example: "2 passed, 1 failed, 1 skipped in 0.12s"
    passed = 0
    failed = 0
    skipped = 0

    pass_match = re.search(r"(\d+)\s+passed", stdout)
    fail_match = re.search(r"(\d+)\s+failed", stdout)
    skip_match = re.search(r"(\d+)\s+skipped", stdout)

    if pass_match:
        passed = int(pass_match.group(1))
    if fail_match:
        failed = int(fail_match.group(1))
    if skip_match:
        skipped = int(skip_match.group(1))

    if proc.returncode == 0:
        automated_result = "pass"
        if passed == 0 and "no tests ran" in stdout:
            summary = "No tests found or test suite empty."
        else:
            summary = f"All {passed} automated tests passed."
    else:
        if passed > 0 and failed > 0:
            automated_result = "partial"
        else:
            automated_result = "fail"
        summary = f"Automated tests failed ({failed} failed, {passed} passed)."

    if args.no_record:
        return proc.returncode

    # Create test_result event
    event = create_event_dict(
        event_type="test_result",
        group_id=config.group_id,
        person_id=person_id,
        scope=args.scope,
        commit=commit,
        commands=[args.cmd],
        automated_result=automated_result,
        passed=passed,
        failed=failed,
        skipped=skipped,
        human_checks_required=args.human_checks,
        summary=summary,
    )

    event_path = save_event(event, config.events_dir)
    print("-" * 60)
    print(f"Published test_result event: {event['event_id']} in {event_path.name}")

    rel_path = f".group/events/{event_path.name}"
    run_git(["add", rel_path], cwd=config.root_dir)
    run_git(["commit", "-m", f"test(group): record test_result @ {commit} ({automated_result})"], cwd=config.root_dir)

    if not args.no_push:
        curr_b = get_current_branch(cwd=config.root_dir)
        if curr_b:
            run_git(["push", "origin", curr_b], cwd=config.root_dir, check=False)

    if args.as_json:
        print(json.dumps(event, indent=2, ensure_ascii=False))

    return proc.returncode
