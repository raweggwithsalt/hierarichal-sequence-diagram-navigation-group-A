"""Main CLI entry point for groupctl."""

from __future__ import annotations

import argparse
import sys

from groupctl.commands.final_cmd import setup_final_parser
from groupctl.commands.init_repo import setup_init_parser
from groupctl.commands.int_cmd import setup_int_parser
from groupctl.commands.member_cmd import setup_member_parser
from groupctl.commands.pub_cmd import setup_pub_parser
from groupctl.commands.rev_cmd import setup_rev_parser
from groupctl.commands.status_cmd import setup_status_parser
from groupctl.commands.sync_cmd import setup_sync_parser
from groupctl.commands.test_cmd import setup_test_parser
from groupctl.config import GroupctlError


def create_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="groupctl",
        description="Collaboration layer tool for human + AI programming groups (Specification v0.1)",
    )
    subparsers = parser.add_subparsers(dest="subcommand", required=True)

    setup_init_parser(subparsers)
    setup_member_parser(subparsers)
    setup_status_parser(subparsers)
    setup_sync_parser(subparsers)
    setup_pub_parser(subparsers)
    setup_int_parser(subparsers)
    setup_rev_parser(subparsers)
    setup_test_parser(subparsers)
    setup_final_parser(subparsers)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = create_parser()
    args = parser.parse_args(argv)

    if hasattr(args, "func"):
        try:
            return args.func(args)
        except GroupctlError as e:
            print(f"groupctl error: {e}", file=sys.stderr)
            return 1
        except Exception as e:
            print(f"unexpected error: {e}", file=sys.stderr)
            return 2

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
