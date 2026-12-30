"""Unit tests for approved-heals.json, strict CI review, patch suggestions, and ppsh-approve CLI."""

from __future__ import annotations

import json
from pathlib import Path

from ppsh.approved_heals import (
    approve_heals_from_report,
    evaluate_strict_review,
    read_approved_heals,
)
from ppsh.cli import main as cli_main
from ppsh.patch_suggestions import build_suggested_patch, healed_selector_to_expression


def _sample_event() -> dict:
    return {
        "testFile": "tests/e2e/test_login.py",
        "testName": "test_login_heals_broken_button",
        "originalSelector": "#old-submit",
        "healedSelector": "#new-submit",
        "healed": True,
        "confidence": 0.91,
        "needsReview": False,
        "explanation": "Auto-healed",
        "timestamp": "2026-12-30T10:00:00Z",
    }


def test_missing_approved_heals_returns_empty_without_error(tmp_path: Path) -> None:
    entries, err = read_approved_heals(tmp_path / "missing.json")
    assert entries == []
    assert err is None


def test_malformed_approved_heals_fails_strict_review(tmp_path: Path) -> None:
    bad = tmp_path / "approved-heals.json"
    bad.write_text("{not valid json", encoding="utf-8")
    res = evaluate_strict_review([_sample_event()], max_unreviewed_heals=5, approved_heals_path=str(bad))
    assert res.exceeded is True
    assert res.file_error is not None


def test_strict_review_and_approve_flow(tmp_path: Path) -> None:
    report_path = tmp_path / "healing-report.json"
    approved_path = tmp_path / "approved-heals.json"
    report_path.write_text(json.dumps({"events": [_sample_event()]}), encoding="utf-8")

    # Initially unreviewed -> exceeds max_unreviewed_heals=0
    before = evaluate_strict_review([_sample_event()], max_unreviewed_heals=0, approved_heals_path=str(approved_path))
    assert before.exceeded is True
    assert before.count == 1

    # Dry run does not write file
    dry = approve_heals_from_report(report_path, approved_path, dry_run=True)
    assert len(dry.added) == 1
    assert not approved_path.exists()

    # Real approve writes file and makes strict review pass with max=0
    real = approve_heals_from_report(report_path, approved_path, dry_run=False)
    assert len(real.added) == 1
    assert approved_path.exists()

    after = evaluate_strict_review([_sample_event()], max_unreviewed_heals=0, approved_heals_path=str(approved_path))
    assert after.exceeded is False
    assert after.count == 0


def test_cli_approve_and_list(tmp_path: Path) -> None:
    report_path = tmp_path / "healing-report.json"
    approved_path = tmp_path / "approved-heals.json"
    report_path.write_text(json.dumps({"events": [_sample_event()]}), encoding="utf-8")

    assert cli_main(["--report", str(report_path), "--approved", str(approved_path)]) == 0
    assert approved_path.exists()
    assert cli_main(["--list", "--approved", str(approved_path)]) == 0
    assert cli_main(["--report", str(tmp_path / "nope.json"), "--approved", str(approved_path)]) == 1


def test_patch_suggestion_finds_page_object_locator(tmp_path: Path) -> None:
    po = tmp_path / "pages" / "login_page.py"
    po.parent.mkdir(parents=True)
    po.write_text(
        "class LoginPage:\n    def submit_button(self):\n        return self.healable_page.locator('#old-submit')\n",
        encoding="utf-8",
    )
    patch = build_suggested_patch("#old-submit", "#new-submit", tmp_path)
    assert patch.located is True
    assert patch.file == "pages/login_page.py"
    assert patch.line == 3
    assert "#new-submit" in patch.diff
    assert healed_selector_to_expression('role=button[name="Sign in"i]') == "self.healable_page.get_by_role('button', name='Sign in')"
