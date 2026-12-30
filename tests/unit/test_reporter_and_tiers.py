"""Unit tests for SelfHealingReporter (JSON + HTML) and confidence-tier / ambiguity decisions."""

from __future__ import annotations

import json
from pathlib import Path

from ppsh.config import create_config
from ppsh.healing_engine import _BaseHealingEngine
from ppsh.reporter import SelfHealingReporter
from ppsh.snapshot_store import SnapshotStore
from ppsh.types import ElementSnapshot, HealingEvent, ScoreBreakdown


def test_reporter_writes_json_and_html_with_strict_review(tmp_path: Path) -> None:
    reporter = SelfHealingReporter(
        output_dir=tmp_path / "reports",
        source_root=tmp_path,
        max_unreviewed_heals=0,
        approved_heals_path=str(tmp_path / "approved-heals.json"),
    )
    reporter.record_test("tests/e2e/test_login.py::test_login")
    reporter.add_event(
        HealingEvent(
            test_file="tests/e2e/test_login.py",
            test_name="test_login",
            original_selector="#old-login-btn",
            healed_selector="#sign-in-btn",
            healed=True,
            confidence=0.92,
            needs_review=False,
            explanation="Auto-healed #old-login-btn -> #sign-in-btn (92.0%).",
            timestamp="2026-12-30T10:15:00Z",
            score_breakdown=ScoreBreakdown(
                text_content=1.0,
                tag_name=1.0,
                attributes=0.75,
                structure=0.95,
                visual_position=0.98,
                aria_role=1.0,
                weighted=0.92,
            ),
            action="click",
        )
    )

    json_path, html_path, report, strict = reporter.write_reports()
    assert json_path.exists()
    assert html_path.exists()
    assert report["summary"]["totalTests"] == 1
    assert report["summary"]["successfulHeals"] == 1
    assert report["summary"]["averageConfidence"] == 0.92
    assert strict is not None and strict.exceeded is True

    html_content = html_path.read_text(encoding="utf-8")
    assert "PPSH Self-Healing Report" in html_content
    assert "#old-login-btn" in html_content
    assert "#sign-in-btn" in html_content
    assert "92.0%" in html_content
    assert "Strict CI Failed" in html_content


def test_engine_rejects_ambiguous_candidates(tmp_path: Path) -> None:
    store = SnapshotStore(db_path=str(tmp_path / "snaps.db"))
    cfg = create_config({"min_ambiguity_margin": 0.10, "confidence_threshold": 0.70})
    engine = _BaseHealingEngine(store=store, config=cfg, test_file="tests/t.py", test_name="test_ambig")

    snap = ElementSnapshot(
        snapshot_key=SnapshotStore.make_key("tests/t.py", "test_ambig", "#btn"),
        test_file="tests/t.py",
        test_name="test_ambig",
        original_selector="#btn",
        tag_name="button",
        text_content="Save",
        attributes=json.dumps({"class": "btn"}),
        dom_context=json.dumps({}),
        bounding_box=None,
        aria_role="button",
        aria_label=None,
        captured_at="2026-12-30T10:00:00Z",
        resolved_selector="#btn",
    )
    cand_a = {
        "selector": "#save-a",
        "tagName": "button",
        "textContent": "Save",
        "attributes": {"class": "btn"},
        "domContext": {},
        "boundingBox": None,
        "ariaRole": "button",
        "ariaLabel": None,
    }
    cand_b = {
        "selector": "#save-b",
        "tagName": "button",
        "textContent": "Save",
        "attributes": {"class": "btn"},
        "domContext": {},
        "boundingBox": None,
        "ariaRole": "button",
        "ariaLabel": None,
    }
    res = engine._select_best_candidate(snap, [cand_a, cand_b], "#btn", action="click")
    assert res.healed is False
    assert "Ambiguous" in res.explanation
    store.close()
