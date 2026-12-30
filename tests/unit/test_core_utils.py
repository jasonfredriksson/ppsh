"""Unit tests for no-heal guard, redaction, selector utils, and snapshot store."""

from __future__ import annotations

import json
from pathlib import Path

from ppsh.no_heal import selector_matches_any_no_heal_pattern, selector_matches_no_heal_pattern
from ppsh.redact import redact_attributes, redact_text
from ppsh.selector_utils import (
    build_label_selector,
    build_placeholder_selector,
    build_role_selector,
    build_text_selector,
)
from ppsh.snapshot_store import SnapshotStore
from ppsh.types import ElementSnapshot, HealingEvent


def test_no_heal_pattern_word_and_camel_boundaries() -> None:
    assert selector_matches_no_heal_pattern("#check-box", "check") is True
    assert selector_matches_no_heal_pattern("[data-testid='checkStatus']", "check") is True
    assert selector_matches_no_heal_pattern("#assert-banner", "assert") is True
    assert selector_matches_no_heal_pattern("#checkout-btn", "check") is False
    assert selector_matches_no_heal_pattern("#paycheck-amount", "check") is False
    assert selector_matches_any_no_heal_pattern("#verify-email", ["assert", "verify"]) is True


def test_redact_attributes_and_text() -> None:
    redacted = redact_attributes(
        {
            "type": "password",
            "value": "s3cr3t",
            "data-token": "tok_123",
            "data-secret": "xyz",
            "href": "https://example.com/cb?token=abc123&next=/home",
            "aria-label": "Card 4111-1111-1111-1111",
        },
        "input",
    )
    assert redacted["value"] == "[redacted]"
    assert redacted["data-token"] == "[redacted]"
    assert redacted["data-secret"] == "[redacted]"
    assert redacted["href"] == "https://example.com/cb?token=[redacted]&next=/home"
    assert redacted["aria-label"] == "Card [redacted]"
    assert redact_text("https://app.test/?access_token=mysecret") == "https://app.test/?access_token=[redacted]"


def test_selector_utils() -> None:
    assert build_role_selector("button", "Sign in") == 'role=button[name="Sign in"i]'
    assert build_role_selector("button", "Sign in", exact=True) == 'role=button[name="Sign in"]'
    assert build_role_selector("navigation") == "role=navigation"
    assert build_text_selector("Welcome") == "text=Welcome"
    assert build_text_selector("Welcome", exact=True) == 'text="Welcome"'
    assert build_label_selector("Email") == "label=Email"
    assert build_placeholder_selector("Search", exact=True) == 'placeholder="Search"'


def test_snapshot_store_sqlite_and_json_with_pruning(tmp_path: Path) -> None:
    for backend in ("sqlite", "json"):
        db_path = tmp_path / f"snaps_{backend}.db"
        store = SnapshotStore(db_path=str(db_path), storage=backend, healing_log_limit=3)  # type: ignore[arg-type]
        assert store.backend_name == backend

        snap = ElementSnapshot(
            snapshot_key=SnapshotStore.make_key("tests/login.py", "test_login", "#btn"),
            test_file="tests/login.py",
            test_name="test_login",
            original_selector="#btn",
            tag_name="button",
            text_content="Sign in",
            attributes=json.dumps({"id": "btn"}),
            dom_context=json.dumps({}),
            bounding_box=None,
            aria_role="button",
            aria_label=None,
            captured_at="2026-12-30T10:00:00Z",
            resolved_selector="#btn",
        )
        store.upsert_snapshot(snap)
        loaded = store.get_snapshot("tests/login.py", "test_login", "#btn")
        assert loaded is not None
        assert loaded.text_content == "Sign in"

        for i in range(5):
            store.log_healing_event(
                HealingEvent(
                    test_file="tests/login.py",
                    test_name=f"test_{i}",
                    original_selector="#old",
                    healed_selector="#new",
                    healed=True,
                    confidence=0.91,
                    needs_review=False,
                    explanation="healed",
                    timestamp="2026-12-30T10:00:00Z",
                )
            )
        log = store.get_healing_log(limit=10)
        assert len(log) == 3
        store.close()
