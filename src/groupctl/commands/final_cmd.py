"""Implementation of 'groupctl final'."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

from groupctl.config import (
    PROTOCOL_VERSION,
    GroupctlError,
    get_current_person_id,
    load_group_config,
)
from groupctl.event_model import (
    current_utc_iso,
    create_event_dict,
    list_events,
    save_event,
)
from groupctl.git_ops import (
    fetch_all,
    get_current_branch,
    get_current_commit,
    is_commit_ancestor,
    run_git,
)


def setup_final_parser(subparsers: argparse._SubParsersAction) -> None:
    final_parser = subparsers.add_parser("final", help="Group finalization commands")
    final_subs = final_parser.add_subparsers(dest="final_subcommand", required=True)

    # 1. groupctl final candidate
    cand_parser = final_subs.add_parser("candidate", help="Generate candidate final report (.group/final/candidate.md)")
    cand_parser.add_argument("--no-fetch", action="store_true", help="Do not fetch remote changes")
    cand_parser.add_argument("--limitation", action="append", default=[], dest="limitations", help="Record a known limitation")
    cand_parser.set_defaults(func=handle_final_candidate)

    # 2. groupctl final complete
    comp_parser = final_subs.add_parser("complete", help="Complete finalization and publish final records")
    comp_parser.add_argument("--limitation", action="append", default=[], dest="limitations", help="Record a known limitation")
    comp_parser.add_argument("--no-push", action="store_true", help="Do not push final commit to remote")
    comp_parser.set_defaults(func=handle_final_complete)


def handle_final_candidate(args: argparse.Namespace) -> int:
    config = load_group_config()
    person_id = get_current_person_id(config) or "UNKNOWN"

    if not args.no_fetch:
        try:
            fetch_all(cwd=config.root_dir)
        except Exception:
            pass

    # Ensure canonical branch exists and resolve commit
    try:
        proc = run_git(["rev-parse", config.canonical_branch], cwd=config.root_dir)
        canonical_commit = proc.stdout.strip()
    except Exception as e:
        raise GroupctlError(f"Could not resolve canonical branch '{config.canonical_branch}': {e}")

    # Inspect events
    all_events = list_events(config.events_dir)
    published_changes = [e for e in all_events if e.get("event_type") == "change_published"]
    reviews = [e for e in all_events if e.get("event_type") == "review"]
    test_results = [e for e in all_events if e.get("event_type") == "test_result"]
    blockers = [e for e in all_events if e.get("event_type") == "blocker"]

    # Check which published changes are incorporated in canonical_commit
    incorporated_changes = []
    unincorporated_changes = []

    for ch in published_changes:
        commit_hash = ch.get("commit")
        cid = ch.get("change_id")
        if commit_hash and is_commit_ancestor(commit_hash, canonical_commit, cwd=config.root_dir):
            incorporated_changes.append(ch)
        else:
            unincorporated_changes.append(ch)

    # Contributors list
    contributors = set()
    for ev in all_events:
        pid = ev.get("person_id")
        if pid:
            contributors.add(pid)

    # Build candidate.md
    config.final_dir.mkdir(parents=True, exist_ok=True)
    candidate_path = config.final_dir / "candidate.md"

    md_lines = [
        f"# Proposed Group Final Candidate: Group {config.group_id}",
        "",
        "## Assignment",
        f"Path: `{config.assignment_file}`",
        "",
        "## Canonical Accepted State",
        f"- **Canonical Branch:** `{config.canonical_branch}`",
        f"- **Canonical Commit:** `{canonical_commit}`",
        f"- **Candidate Prepared By:** `{person_id}`",
        f"- **Timestamp:** `{current_utc_iso()}`",
        "",
        "## Incorporated Changes",
    ]

    if incorporated_changes:
        for ch in incorporated_changes:
            md_lines.append(f"- **{ch.get('change_id')}** by {ch.get('person_id')}: {ch.get('summary')} (commit `{ch.get('commit')}`)")
    else:
        md_lines.append("- (No published changes currently incorporated into canonical commit)")

    if unincorporated_changes:
        md_lines.extend([
            "",
            "## Unincorporated / Separate Changes",
        ])
        for ch in unincorporated_changes:
            md_lines.append(f"- **{ch.get('change_id')}** by {ch.get('person_id')}: {ch.get('summary')} (branch `{ch.get('branch')}`)")

    md_lines.extend([
        "",
        "## Validation Evidence",
    ])
    if test_results:
        for tr in test_results[-5:]:
            md_lines.append(f"- Test run @ `{tr.get('commit')}`: **{tr.get('automated_result')}** ({tr.get('passed')} passed, {tr.get('failed')} failed) - {tr.get('summary')}")
    else:
        md_lines.append("- No test results recorded.")

    md_lines.extend([
        "",
        "## Known Limitations",
    ])
    if args.limitations:
        for lim in args.limitations:
            md_lines.append(f"- {lim}")
    else:
        md_lines.append("- None noted.")

    md_lines.extend([
        "",
        "## Active Blockers",
    ])
    if blockers:
        for bl in blockers:
            md_lines.append(f"- [!] {bl.get('summary')} (Action: {bl.get('requested_action')})")
    else:
        md_lines.append("- No active blockers.")

    md_lines.extend([
        "",
        "## Group Contributors",
        f"- {', '.join(sorted(contributors)) or person_id}",
        "",
    ])

    with open(candidate_path, "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines))

    # Publish final_candidate event
    event = create_event_dict(
        event_type="final_candidate",
        group_id=config.group_id,
        person_id=person_id,
        canonical_commit=canonical_commit,
        candidate_report_path=".group/final/candidate.md",
        tests_considered=[tr.get("summary", "") for tr in test_results[-3:]],
        known_issues=args.limitations,
    )
    event_path = save_event(event, config.events_dir)

    # Commit event and candidate.md
    run_git(["add", ".group/final/candidate.md", f".group/events/{event_path.name}"], cwd=config.root_dir)
    run_git(["commit", "-m", f"chore(group): propose final candidate for group {config.group_id}"], cwd=config.root_dir)

    print("=" * 60)
    print(f" FINAL CANDIDATE REPORT GENERATED")
    print("=" * 60)
    print(f" Report: {candidate_path}")
    print(f" Canonical Commit: {canonical_commit}")
    print(f" Incorporated Changes: {len(incorporated_changes)}")
    print(f" Unincorporated Changes: {len(unincorporated_changes)}")
    print("-" * 60)
    print(" Review the report in .group/final/candidate.md.")
    print(" Once verified with the group, run:")
    print("   groupctl final complete")
    print("=" * 60)
    return 0


def handle_final_complete(args: argparse.Namespace) -> int:
    config = load_group_config()
    person_id = get_current_person_id(config) or "UNKNOWN"

    # Must be on canonical branch or specify canonical commit
    proc = run_git(["rev-parse", config.canonical_branch], cwd=config.root_dir)
    canonical_commit = proc.stdout.strip()

    candidate_path = config.final_dir / "candidate.md"
    report_path = config.final_dir / "final_report.md"
    json_path = config.final_dir / "final.json"

    # Generate final_report.md from candidate or construct clean report
    if candidate_path.exists():
        content = candidate_path.read_text(encoding="utf-8")
        content = content.replace("# Proposed Group Final Candidate:", "# Group Final Report:")
    else:
        content = (
            f"# Group Final Report: Group {config.group_id}\n\n"
            f"## Assignment\nPath: `{config.assignment_file}`\n\n"
            f"## Canonical Commit\n`{canonical_commit}`\n\n"
            f"## Finalized By\n`{person_id}`\n"
        )

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(content)

    status_val = "completed_with_known_limitations" if args.limitations else "completed"

    final_json_data = {
        "protocol_version": PROTOCOL_VERSION,
        "group_id": config.group_id,
        "canonical_branch": config.canonical_branch,
        "canonical_commit": canonical_commit,
        "report_file": ".group/final/final_report.md",
        "initiated_by": person_id,
        "created_at": current_utc_iso(),
        "status": status_val,
        "known_limitations": args.limitations,
    }

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(final_json_data, f, indent=2, ensure_ascii=False)

    # Emit final_result event
    event = create_event_dict(
        event_type="final_result",
        group_id=config.group_id,
        person_id=person_id,
        canonical_commit=canonical_commit,
        final_report_path=".group/final/final_report.md",
        test_evidence=["All tests recorded under .group/events/"],
        known_limitations=args.limitations,
        initiated_by=person_id,
    )
    event_path = save_event(event, config.events_dir)

    # Commit all finalization files
    files_to_add = [
        ".group/final/final_report.md",
        ".group/final/final.json",
        f".group/events/{event_path.name}",
    ]
    run_git(["add", *files_to_add], cwd=config.root_dir)
    run_git(["commit", "-m", f"chore(group): finalized group result for group {config.group_id}"], cwd=config.root_dir)

    if not args.no_push:
        remotes = run_git(["remote"], cwd=config.root_dir, check=False).stdout.strip().splitlines()
        if remotes:
            try:
                run_git(["push", "origin", config.canonical_branch], cwd=config.root_dir, check=False)
            except Exception:
                pass

    print("=" * 60)
    print(f" GROUP FINALIZATION COMPLETED!")
    print("=" * 60)
    print(f" Canonical Commit: {canonical_commit}")
    print(f" Final Report:     {report_path}")
    print(f" Final JSON:       {json_path}")
    print(f" Event:            {event['event_id']}")
    print(f" Status:           {status_val}")
    print("=" * 60)
    return 0
