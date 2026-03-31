from __future__ import annotations

import argparse
from collections.abc import Sequence
import json
import sys

from .auditor import AuditError, audit_path, render_human_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="skill-discovery-compatibility-auditor",
        description="Audit repo-scoped skill, command, and AGENTS discovery compatibility.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    audit = subparsers.add_parser(
        "audit",
        help="scan one target directory and report supported discovery-family compatibility",
    )
    _ = audit.add_argument("target", help="path to the repository or directory to audit")
    _ = audit.add_argument("--json", action="store_true", help="print machine-readable JSON output")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command != "audit":
        parser.error(f"unsupported command: {args.command}")

    try:
        report = audit_path(args.target)
    except AuditError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report.to_dict(), indent=2, sort_keys=True))
    else:
        print(render_human_report(report))

    return 0 if report.ok else 1
