"""Collaboration event models and persistence according to 03_event_format_contract.md."""

from __future__ import annotations

import datetime
import json
import secrets
from pathlib import Path
from typing import Any, Dict, List, Optional

PROTOCOL_VERSION = "0.1"

VALID_EVENT_TYPES = {
    "change_published",
    "finding",
    "question",
    "answer",
    "review",
    "test_result",
    "integration_result",
    "blocker",
    "final_candidate",
    "final_result",
}

VALID_REVIEW_VERDICTS = {
    "accept",
    "accept_with_changes",
    "reject",
    "needs_more_evidence",
}

VALID_TEST_AUTOMATED_RESULTS = {
    "pass",
    "fail",
    "partial",
    "not_available",
}

VALID_INTEGRATION_RESULTS = {
    "success",
    "failed",
    "needs_human",
}

VALID_FINAL_STATUS = {
    "completed",
    "completed_with_known_limitations",
}


class EventValidationError(Exception):
    """Raised when an event does not conform to the specification."""
    pass


def current_utc_iso() -> str:
    """Return current UTC timestamp formatted as ISO 8601 YYYY-MM-DDTHH:MM:SSZ."""
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def generate_event_id(person_id: str) -> str:
    """
    Generate event ID following: E-<UTC timestamp>-<person_id>-<short unique suffix>
    Example: E-20261016T021530Z-P17-a91f
    """
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    suffix = secrets.token_hex(2)  # 4 hex characters
    return f"E-{ts}-{person_id}-{suffix}"


def create_event_dict(
    event_type: str,
    group_id: str,
    person_id: str,
    related_events: Optional[List[str]] = None,
    **payload: Any,
) -> Dict[str, Any]:
    """Create a fully populated event dictionary."""
    if event_type not in VALID_EVENT_TYPES:
        raise EventValidationError(f"Invalid event_type '{event_type}'. Must be one of {sorted(VALID_EVENT_TYPES)}")

    event_id = generate_event_id(person_id)
    created_at = current_utc_iso()

    event: Dict[str, Any] = {
        "protocol_version": PROTOCOL_VERSION,
        "event_id": event_id,
        "event_type": event_type,
        "group_id": group_id,
        "person_id": person_id,
        "created_at": created_at,
        "related_events": related_events or [],
    }
    event.update(payload)
    validate_event(event)
    return event


def validate_event(data: Dict[str, Any]) -> None:
    """Validate that the event matches the required specification fields."""
    required_common = [
        "protocol_version",
        "event_id",
        "event_type",
        "group_id",
        "person_id",
        "created_at",
        "related_events",
    ]
    for field in required_common:
        if field not in data:
            raise EventValidationError(f"Missing required common field: '{field}'")

    if not isinstance(data["related_events"], list):
        raise EventValidationError("'related_events' must be a list")

    etype = data["event_type"]
    if etype not in VALID_EVENT_TYPES:
        raise EventValidationError(f"Unknown event_type '{etype}'")

    if etype == "change_published":
        for req in ["change_id", "branch", "commit", "summary", "files_changed", "interface_changes", "tests_run", "known_issues", "proposed_for_integration"]:
            if req not in data:
                raise EventValidationError(f"Missing required field '{req}' for change_published")
    elif etype == "review":
        for req in ["change_id", "verdict", "summary", "issues", "tests_run"]:
            if req not in data:
                raise EventValidationError(f"Missing required field '{req}' for review")
        if data["verdict"] not in VALID_REVIEW_VERDICTS:
            raise EventValidationError(f"Invalid review verdict '{data['verdict']}'. Allowed: {VALID_REVIEW_VERDICTS}")
    elif etype == "test_result":
        for req in ["scope", "commit", "commands", "automated_result", "passed", "failed", "skipped", "human_checks_required", "summary"]:
            if req not in data:
                raise EventValidationError(f"Missing required field '{req}' for test_result")
        if data["automated_result"] not in VALID_TEST_AUTOMATED_RESULTS:
            raise EventValidationError(f"Invalid test automated_result '{data['automated_result']}'. Allowed: {VALID_TEST_AUTOMATED_RESULTS}")
    elif etype == "integration_result":
        for req in ["change_id", "target_branch", "result", "conflicts", "conflict_resolution_summary", "verification", "summary"]:
            if req not in data:
                raise EventValidationError(f"Missing required field '{req}' for integration_result")
        if data["result"] not in VALID_INTEGRATION_RESULTS:
            raise EventValidationError(f"Invalid integration result '{data['result']}'. Allowed: {VALID_INTEGRATION_RESULTS}")
    elif etype == "blocker":
        for req in ["summary", "requested_action"]:
            if req not in data:
                raise EventValidationError(f"Missing required field '{req}' for blocker")
    elif etype == "finding":
        for req in ["summary", "evidence"]:
            if req not in data:
                raise EventValidationError(f"Missing required field '{req}' for finding")
    elif etype == "question":
        for req in ["question_id", "text", "blocking"]:
            if req not in data:
                raise EventValidationError(f"Missing required field '{req}' for question")
    elif etype == "answer":
        for req in ["question_id", "text"]:
            if req not in data:
                raise EventValidationError(f"Missing required field '{req}' for answer")
    elif etype == "final_candidate":
        for req in ["canonical_commit", "candidate_report_path", "tests_considered", "known_issues"]:
            if req not in data:
                raise EventValidationError(f"Missing required field '{req}' for final_candidate")
    elif etype == "final_result":
        for req in ["canonical_commit", "final_report_path", "test_evidence", "known_limitations", "initiated_by"]:
            if req not in data:
                raise EventValidationError(f"Missing required field '{req}' for final_result")


def save_event(event_data: Dict[str, Any], events_dir: Path) -> Path:
    """Save an event as an immutable JSON file in events_dir."""
    validate_event(event_data)
    events_dir.mkdir(parents=True, exist_ok=True)
    file_path = events_dir / f"{event_data['event_id']}.json"
    if file_path.exists():
        raise EventValidationError(f"Event file {file_path} already exists. Events are immutable!")
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(event_data, f, indent=2, ensure_ascii=False)
    return file_path


def load_event(file_path: Path) -> Dict[str, Any]:
    """Load and validate an event from file."""
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    validate_event(data)
    return data


def sync_events_from_branches(repo_root: Path) -> List[Path]:
    """
    Discover and extract immutable event JSON files from all local and remote branches.
    This enables full group awareness without merging unintegrated code.
    """
    import subprocess
    events_dir = repo_root / ".group" / "events"
    events_dir.mkdir(parents=True, exist_ok=True)

    # 1. Get all refs (heads and remotes)
    ref_proc = subprocess.run(
        ["git", "for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if ref_proc.returncode != 0:
        return []

    refs = [r.strip() for r in ref_proc.stdout.splitlines() if r.strip()]
    discovered: List[Path] = []

    for ref in refs:
        ls_proc = subprocess.run(
            ["git", "ls-tree", "-r", "--name-only", ref, ".group/events"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if ls_proc.returncode != 0:
            continue

        file_paths = [p.strip() for p in ls_proc.stdout.splitlines() if p.strip().endswith(".json")]
        for rel_path in file_paths:
            fname = Path(rel_path).name
            target_path = events_dir / fname
            if not target_path.exists():
                show_proc = subprocess.run(
                    ["git", "show", f"{ref}:{rel_path}"],
                    cwd=repo_root,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
                if show_proc.returncode == 0 and show_proc.stdout.strip():
                    try:
                        data = json.loads(show_proc.stdout)
                        if "event_id" in data and "event_type" in data:
                            with open(target_path, "w", encoding="utf-8") as f:
                                json.dump(data, f, indent=2, ensure_ascii=False)
                            discovered.append(target_path)
                    except Exception:
                        pass

    return discovered


def list_events(
    events_dir: Path,
    event_type: Optional[str] = None,
    person_id: Optional[str] = None,
    since_timestamp: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """List all events in events_dir sorted by created_at."""
    if not events_dir.exists():
        return []

    events = []
    for p in events_dir.glob("*.json"):
        try:
            ev = load_event(p)
            if event_type and ev.get("event_type") != event_type:
                continue
            if person_id and ev.get("person_id") != person_id:
                continue
            if since_timestamp and ev.get("created_at", "") <= since_timestamp:
                continue
            events.append(ev)
        except Exception:
            continue

    events.sort(key=lambda x: (x.get("created_at", ""), x.get("event_id", "")))
    return events


def find_change_published_event(events_dir: Path, change_id: str) -> Optional[Dict[str, Any]]:
    """Find the change_published event with the given change_id."""
    for ev in list_events(events_dir, event_type="change_published"):
        if ev.get("change_id") == change_id:
            return ev

    # Fallback: scan all branches in case events are on another unmerged branch
    try:
        repo_root = events_dir.parent.parent
        sync_events_from_branches(repo_root)
        for ev in list_events(events_dir, event_type="change_published"):
            if ev.get("change_id") == change_id:
                return ev
    except Exception:
        pass
    return None
