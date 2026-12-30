"""CLI for approving PPSH heals into approved-heals.json (ppsh-approve)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ppsh.approved_heals import (
    DEFAULT_APPROVED_HEALS_PATH,
    DEFAULT_REPORT_PATH,
    ApprovedHeal,
    approve_heals_from_report,
    read_approved_heals,
)


def _describe(entry: ApprovedHeal) -> str:
    return f'  - {entry.test_file} > {entry.test_name}: "{entry.original_selector}" -> "{entry.healed_selector}"'


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="ppsh-approve",
        description="Approve heals from a PPSH healing report for strict CI review (maxUnreviewedHeals).",
    )
    parser.add_argument(
        "--report",
        default=DEFAULT_REPORT_PATH,
        help=f"Path to healing-report.json (default: {DEFAULT_REPORT_PATH})",
    )
    parser.add_argument(
        "--approved",
        default=DEFAULT_APPROVED_HEALS_PATH,
        help=f"Path to approved-heals.json (default: {DEFAULT_APPROVED_HEALS_PATH})",
    )
    parser.add_argument("--list", action="store_true", help="List currently approved heals and exit.")
    parser.add_argument("--dry-run", action="store_true", help="Show heals that would be approved without writing.")
    args = parser.parse_args(argv)

    approved_path = Path(args.approved)
    if args.list:
        entries, err = read_approved_heals(approved_path)
        if err:
            print(err, file=sys.stderr)
            return 1
        print(f"Approved heals file: {approved_path}")
        print(f"{len(entries)} approved heal(s)")
        for entry in entries:
            print(_describe(entry))
        return 0

    report_path = Path(args.report)
    try:
        res = approve_heals_from_report(report_path=report_path, approved_path=approved_path, dry_run=args.dry_run)
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1

    print(f"Report: {report_path}")
    print(f"Approved heals file: {approved_path}")
    print(f"Applied heals in report: {res.report_heals}")
    if not res.added:
        print("No new heals to approve.")
    else:
        verb = "Would approve" if args.dry_run else "Approved"
        print(f"{verb} {len(res.added)} heal(s):")
        for entry in res.added:
            print(_describe(entry))
    suffix = " (dry run, nothing written)" if args.dry_run else ""
    print(f"Total approved: {res.total}{suffix}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
