"""Unit tests for PPSH 6-dimension similarity scoring and configuration."""

from __future__ import annotations

import json
import pytest

from ppsh.config import SimilarityWeights, create_config
from ppsh.similarity import (
    compare_aria,
    compare_attributes,
    compare_tag_name,
    compare_text_content,
    compare_visual_position,
    compute_similarity,
)
from ppsh.types import BoundingBox, CandidateElement, DOMContext, ElementSnapshot, ParentInfo


def _make_snapshot(
    *,
    tag_name: str = "button",
    text_content: str = "Sign in",
    attributes: dict[str, str] | None = None,
    dom_context: DOMContext | None = None,
    bounding_box: BoundingBox | None = None,
    aria_role: str | None = "button",
    aria_label: str | None = "Sign in",
) -> ElementSnapshot:
    attrs = attributes if attributes is not None else {"id": "login-btn", "class": "btn primary"}
    ctx = dom_context or DOMContext(
        parent_chain=[ParentInfo(tag_name="form", id="login-form", classes=["auth"])],
        child_index=2,
        sibling_count=3,
    )
    box = bounding_box or BoundingBox(x=100, y=200, width=120, height=40, viewport_width=1280, viewport_height=720)
    return ElementSnapshot(
        snapshot_key="tests/login.py::test_login::#login-btn",
        test_file="tests/login.py",
        test_name="test_login",
        original_selector="#login-btn",
        tag_name=tag_name,
        text_content=text_content,
        attributes=json.dumps(attrs),
        dom_context=json.dumps(ctx.to_dict()),
        bounding_box=json.dumps(box.to_dict()) if box else None,
        aria_role=aria_role,
        aria_label=aria_label,
        captured_at="2026-12-30T10:00:00Z",
        resolved_selector="#login-btn",
    )


def test_identical_snapshot_and_candidate_scores_high() -> None:
    snap = _make_snapshot()
    cand = CandidateElement(
        selector="#login-btn",
        tag_name="button",
        text_content="Sign in",
        attributes={"id": "login-btn", "class": "btn primary"},
        dom_context=DOMContext(
            parent_chain=[ParentInfo(tag_name="form", id="login-form", classes=["auth"])],
            child_index=2,
            sibling_count=3,
        ),
        bounding_box=BoundingBox(x=100, y=200, width=120, height=40, viewport_width=1280, viewport_height=720),
        aria_role="button",
        aria_label="Sign in",
    )
    score, breakdown = compute_similarity(snap, cand)
    assert score >= 0.95
    for val in (
        breakdown.text_content,
        breakdown.tag_name,
        breakdown.attributes,
        breakdown.structure,
        breakdown.visual_position,
        breakdown.aria_role,
        breakdown.weighted,
    ):
        assert 0.0 <= val <= 1.0


def test_both_empty_text_is_neutral_not_perfect() -> None:
    assert compare_text_content("", "") == 0.5
    assert compare_text_content("   ", "") == 0.5
    assert compare_text_content("Sign in", "") == 0.0
    assert compare_text_content("Sign in", "Sign in") == 1.0


def test_hash_css_classes_are_ignored() -> None:
    score = compare_attributes(
        {"class": "css-abc123 sc-998877 btn primary"},
        {"class": "emotion-xyz999 btn primary"},
    )
    assert score == 1.0


def test_semantic_tag_group_match() -> None:
    assert compare_tag_name("button", "button") == 1.0
    assert compare_tag_name("button", "a") == 0.6
    assert compare_tag_name("button", "table") == 0.0


def test_visual_position_proximity_and_missing_box() -> None:
    base = BoundingBox(x=100, y=200, width=120, height=40, viewport_width=1280, viewport_height=720)
    near = BoundingBox(x=105, y=205, width=120, height=40, viewport_width=1280, viewport_height=720)
    far = BoundingBox(x=900, y=600, width=20, height=10, viewport_width=1280, viewport_height=720)
    assert compare_visual_position(base, near) > 0.9
    assert compare_visual_position(base, far) < 0.2
    assert compare_visual_position(None, near) == 0.5
    assert compare_visual_position(base, None) == 0.5


def test_aria_comparison() -> None:
    assert compare_aria("button", "Submit", "button", "Submit") == 1.0
    assert compare_aria("button", "Submit", "link", "Cancel") < 0.2
    assert compare_aria(None, None, None, None) == 0.5


def test_weighted_percentage_math_exact() -> None:
    snap = _make_snapshot(
        text_content="Submit",
        attributes={"id": "old"},
        aria_role="button",
        aria_label="Submit",
    )
    cand = CandidateElement(
        selector="#new",
        tag_name="a",
        text_content="Submit",
        attributes={"id": "new"},
        dom_context=DOMContext(
            parent_chain=[ParentInfo(tag_name="form", id="login-form", classes=["auth"])],
            child_index=2,
            sibling_count=3,
        ),
        bounding_box=BoundingBox(x=100, y=200, width=120, height=40, viewport_width=1280, viewport_height=720),
        aria_role="button",
        aria_label="Submit",
    )
    weights = SimilarityWeights(
        text_content=0.50,
        tag_name=0.50,
        attributes=0.0,
        structure=0.0,
        visual_position=0.0,
        aria_role=0.0,
    )
    score, breakdown = compute_similarity(snap, cand, weights)
    # text=1.0 (50%) + tag=0.6 (50%) -> exact 0.8
    assert breakdown.text_content == 1.0
    assert breakdown.tag_name == 0.6
    assert score == pytest.approx(0.8, abs=1e-3)


def test_create_config_snake_and_camel_case_and_validation() -> None:
    c1 = create_config({"max_unreviewed_heals": 2, "confidence_threshold": 0.8})
    assert c1.max_unreviewed_heals == 2
    assert c1.confidence_threshold == 0.8

    c2 = create_config({"maxUnreviewedHeals": 0, "approvedHealsPath": ".healing-data/custom.json"})
    assert c2.max_unreviewed_heals == 0
    assert c2.approved_heals_path == ".healing-data/custom.json"

    with pytest.raises(ValueError):
        create_config({"max_unreviewed_heals": -1})
    with pytest.raises(ValueError):
        create_config({"unknownOption": True})
