"""Approved heals management and strict CI review (maxUnreviewedHeals)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_APPROVED_HEALS_PATH = ".healing-data/approved-heals.json"
DEFAULT_REPORT_PATH = ".healing-data/reports/healing-report.json"


@dataclass
class ApprovedHeal:
    test_file: str
    test_name: str
    original_selector: str
    healed_selector: str
    approved_at: str | None = None


@dataclass
class ApproveFromReportResult:
    report_heals: int
    added: list[ApprovedHeal]
    total: int


@dataclass
class StrictReviewResult:
    enabled: bool
    max_unreviewed_heals: int
    approved_heals_path: str
    unreviewed: list[dict[str, Any]]
    count: int
    exceeded: bool
    file_error: str | None = None
    message: str = ""


def _normalize_test_file(test_file: str) -> str:
    text = str(test_file or "").replace("\\", "/")
    if text.startswith("./"):
        text = text[2:]
    return text


def heal_approval_key(
    test_file: str,
    test_name: str,
    original_selector: str,
    healed_selector: str | None,
) -> str:
    return json.dumps([_normalize_test_file(test_file), test_name, original_selector, healed_selector])


def _is_applied_heal(event: dict[str, Any]) -> bool:
    return event.get("healed") is True and isinstance(event.get("healedSelector"), str) and len(event["healedSelector"]) > 0


def read_approved_heals(file_path: str | Path) -> tuple[list[ApprovedHeal], str | None]:
    path = Path(file_path)
    if not path.exists():
        return [], None
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        return [], f"Could not read {file_path}: {exc}"

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return [], f"{file_path} is not valid JSON."

    if isinstance(parsed, list):
        items = parsed
    elif isinstance(parsed, dict) and isinstance(parsed.get("approved"), list):
        items = parsed["approved"]
    else:
        return [], f'{file_path} must be {{ "version": 1, "approved": [...] }} or an array of approved heals.'

    entries: list[ApprovedHeal] = []
    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            return [], f"{file_path}: approved[{idx}] must be an object."
        test_name = item.get("testName")
        orig = item.get("originalSelector")
        healed = item.get("healedSelector")
        if not (isinstance(test_name, str) and isinstance(orig, str) and isinstance(healed, str)):
            return [], f"{file_path}: approved[{idx}] must have string testName, originalSelector and healedSelector."
        test_file = item.get("testFile") if isinstance(item.get("testFile"), str) else ""
        approved_at = item.get("approvedAt") if isinstance(item.get("approvedAt"), str) else None
        entries.append(
            ApprovedHeal(
                test_file=_normalize_test_file(test_file),
                test_name=test_name,
                original_selector=orig,
                healed_selector=healed,
                approved_at=approved_at,
            )
        )
    return entries, None


def write_approved_heals(file_path: str | Path, entries: list[ApprovedHeal]) -> None:
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": 1,
        "approved": [
            {
                "testFile": _normalize_test_file(e.test_file),
                "testName": e.test_name,
                "originalSelector": e.original_selector,
                "healedSelector": e.healed_selector,
                **({"approvedAt": e.approved_at} if e.approved_at else {}),
            }
            for e in entries
        ],
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def is_heal_approved(event_dict: dict[str, Any], entries: list[ApprovedHeal]) -> bool:
    if not _is_applied_heal(event_dict):
        return False
    key = heal_approval_key(
        str(event_dict.get("testFile", "")),
        str(event_dict.get("testName", "")),
        str(event_dict.get("originalSelector", "")),
        event_dict.get("healedSelector"),
    )
    return any(
        heal_approval_key(e.test_file, e.test_name, e.original_selector, e.healed_selector) == key
        for e in entries
    )


def find_unreviewed_heals(events: list[dict[str, Any]], entries: list[ApprovedHeal]) -> list[dict[str, Any]]:
    return [ev for ev in events if _is_applied_heal(ev) and not is_heal_approved(ev, entries)]


def approve_heals_from_report(
    report_path: str | Path = DEFAULT_REPORT_PATH,
    approved_path: str | Path = DEFAULT_APPROVED_HEALS_PATH,
    dry_run: bool = False,
) -> ApproveFromReportResult:
    rpath = Path(report_path)
    if not rpath.exists():
        raise FileNotFoundError(f"Report file not found: {report_path}")
    report = json.loads(rpath.read_text(encoding="utf-8-sig"))
    events = report.get("events", []) if isinstance(report, dict) else []
    applied = [ev for ev in events if isinstance(ev, dict) and _is_applied_heal(ev)]

    existing, err = read_approved_heals(approved_path)
    if err:
        raise ValueError(err)

    existing_keys = {
        heal_approval_key(e.test_file, e.test_name, e.original_selector, e.healed_selector) for e in existing
    }
    now = datetime.now(timezone.utc).isoformat()
    added: list[ApprovedHeal] = []
    for ev in applied:
        key = heal_approval_key(
            str(ev.get("testFile", "")),
            str(ev.get("testName", "")),
            str(ev.get("originalSelector", "")),
            ev.get("healedSelector"),
        )
        if key not in existing_keys:
            existing_keys.add(key)
            entry = ApprovedHeal(
                test_file=_normalize_test_file(str(ev.get("testFile", ""))),
                test_name=str(ev.get("testName", "")),
                original_selector=str(ev.get("originalSelector", "")),
                healed_selector=str(ev.get("healedSelector", "")),
                approved_at=now,
            )
            added.append(entry)
            existing.append(entry)

    if not dry_run and added:
        write_approved_heals(approved_path, existing)

    return ApproveFromReportResult(report_heals=len(applied), added=added, total=len(existing))


def evaluate_strict_review(
    events: list[dict[str, Any]],
    *,
    max_unreviewed_heals: int,
    approved_heals_path: str = DEFAULT_APPROVED_HEALS_PATH,
    cwd: str | None = None,
    report_path: str | None = None,
) -> StrictReviewResult:
    base = Path(cwd) if cwd else Path.cwd()
    ap = Path(approved_heals_path)
    resolved = ap if ap.is_absolute() else (base / ap)
    entries, err = read_approved_heals(resolved)
    unreviewed = find_unreviewed_heals(events, entries)
    count = len(unreviewed)
    report_hint = report_path or DEFAULT_REPORT_PATH.replace(".json", ".html")

    if err:
        exceeded = True
        message = (
            f"[PPSH strict review] Cannot check unreviewed heals: {err} "
            'Fix the file or delete it, then run "ppsh-approve" to rebuild it from the last report.'
        )
    else:
        exceeded = count > max_unreviewed_heals
        plural = "" if count == 1 else "s"
        header = (
            f"[PPSH strict review] {count} unreviewed heal{plural} exceed(s) maxUnreviewedHeals={max_unreviewed_heals}."
            if exceeded
            else f"[PPSH strict review] {count} unreviewed heal{plural} (maxUnreviewedHeals={max_unreviewed_heals})."
        )
        lines = [header, f"  Approved heals file: {approved_heals_path}"]
        if exceeded:
            lines.append("  Unreviewed heals:")
            for h in unreviewed:
                lines.append(
                    f"    - {_normalize_test_file(str(h.get('testFile', '')))} > {h.get('testName', '')}: "
                    f'"{h.get("originalSelector", "")}" -> "{h.get("healedSelector", "")}"'
                )
            lines.append(
                f"  Review the suggested page-object patches in {report_hint}, update the page objects, "
                'and approve accepted heals with "ppsh-approve".'
            )
        message = "\n".join(lines)

    return StrictReviewResult(
        enabled=True,
        max_unreviewed_heals=max_unreviewed_heals,
        approved_heals_path=approved_heals_path,
        unreviewed=unreviewed,
        count=count,
        exceeded=exceeded,
        file_error=err,
        message=message,
    )
