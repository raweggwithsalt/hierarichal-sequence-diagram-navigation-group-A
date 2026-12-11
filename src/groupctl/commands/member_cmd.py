"""Member management and configuration commands for groupctl."""

from __future__ import annotations

import argparse
import datetime
import json
from pathlib import Path

from groupctl.config import (
    PROTOCOL_VERSION,
    get_current_person_id,
    load_group_config,
    set_local_person_id,
)


def setup_member_parser(subparsers: argparse._SubParsersAction) -> None:
    # member subcommand
    member_parser = subparsers.add_parser("member", help="Manage group members")
    member_subs = member_parser.add_subparsers(dest="member_subcommand", required=True)

    # member add
    add_parser = member_subs.add_parser("add", help="Add a member to .group/members/")
    add_parser.add_argument("person_id", help="Member person_id (e.g., P17)")
    add_parser.add_argument("--name", required=True, help="Display name for the member")
    add_parser.set_defaults(func=handle_member_add)

    # member list
    list_parser = member_subs.add_parser("list", help="List registered group members")
    list_parser.set_defaults(func=handle_member_list)

    # config subcommand
    config_parser = subparsers.add_parser("config", help="View or set local configuration")
    config_subs = config_parser.add_subparsers(dest="config_subcommand", required=True)

    set_p = config_subs.add_parser("set-person", help="Set default person_id for this clone")
    set_p.add_argument("person_id", help="Person ID (e.g., P17)")
    set_p.set_defaults(func=handle_config_set_person)

    get_c = config_subs.add_parser("get", help="Get current local configuration")
    get_c.set_defaults(func=handle_config_get)


def handle_member_add(args: argparse.Namespace) -> int:
    config = load_group_config()
    member_file = config.members_dir / f"{args.person_id}.json"

    now_iso = datetime.datetime.now(datetime.timezone.utc).astimezone().isoformat()
    data = {
        "protocol_version": PROTOCOL_VERSION,
        "person_id": args.person_id,
        "display_name": args.name,
        "joined_at": now_iso,
    }

    config.members_dir.mkdir(parents=True, exist_ok=True)
    with open(member_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    print(f"Added member {args.person_id} ({args.name}) to {member_file}")
    return 0


def handle_member_list(args: argparse.Namespace) -> int:
    config = load_group_config()
    if not config.members_dir.exists():
        print("No members found.")
        return 0

    files = sorted(config.members_dir.glob("*.json"))
    if not files:
        print("No members found.")
        return 0

    print(f"{'PERSON ID':<12} {'DISPLAY NAME':<20} {'JOINED AT'}")
    print("-" * 50)
    for p in files:
        try:
            with open(p, "r", encoding="utf-8") as f:
                d = json.load(f)
                pid = d.get("person_id", p.stem)
                name = d.get("display_name", "N/A")
                joined = d.get("joined_at", "N/A")
                print(f"{pid:<12} {name:<20} {joined}")
        except Exception:
            continue
    return 0


def handle_config_set_person(args: argparse.Namespace) -> int:
    config = load_group_config()
    set_local_person_id(config, args.person_id)
    print(f"Set local person_id to '{args.person_id}' in {config.local_dir / 'config.json'}")
    return 0


def handle_config_get(args: argparse.Namespace) -> int:
    config = load_group_config()
    curr_person = get_current_person_id(config)
    print(f"Group ID:         {config.group_id}")
    print(f"Canonical branch: {config.canonical_branch}")
    print(f"Assignment file:  {config.assignment_file}")
    print(f"Current Person:   {curr_person or '(not configured)'}")
    return 0
