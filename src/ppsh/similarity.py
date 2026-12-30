"""Six-dimension DOM similarity scoring engine matching PSH (playwright-self-healing)."""

from __future__ import annotations

import json
import math
import re
from typing import Any

from ppsh.config import SimilarityWeights
from ppsh.tag_groups import compare_tag_names
from ppsh.types import (
    BoundingBox,
    CandidateElement,
    DOMContext,
    ElementSnapshot,
    ParsedSnapshot,
    ScoreBreakdown,
    SiblingInfo,
)

DEFAULT_VIEWPORT_WIDTH = 1280.0
DEFAULT_VIEWPORT_HEIGHT = 720.0
HIGH_PRIORITY_KEYS = frozenset({"id", "data-testid", "data-test-id", "name", "type", "href", "src", "class"})
IGNORED_KEYS = frozenset({"style"})
_HASH_CLASS_RE = re.compile(r"^(?:css|sc|jsx|emotion)-[a-z0-9]+$|__[a-z0-9]{5,}$", re.IGNORECASE)
_WHITESPACE_RE = re.compile(r"\s+")


def _normalize(text: str | None) -> str:
    return _WHITESPACE_RE.sub(" ", (text or "").strip().lower())


def _round3(value: float) -> float:
    if not math.isfinite(value):
        return 0.0
    return round(value, 3)


def _safe_json_loads(raw: str | None, fallback: Any) -> Any:
    if not raw:
        return fallback
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return fallback


def levenshtein(a: str, b: str) -> int:
    """Compute Levenshtein edit distance between two strings."""
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(a) + 1))
    for i, cb in enumerate(b, start=1):
        curr = [i] + [0] * len(a)
        for j, ca in enumerate(a, start=1):
            cost = 0 if ca == cb else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev = curr
    return prev[-1]


def parse_snapshot(snapshot: ElementSnapshot) -> ParsedSnapshot:
    """Parse snapshot JSON fields once so scoring many candidates avoids reparsing."""
    attrs_raw = _safe_json_loads(snapshot.attributes, {})
    attributes = {str(k): str(v) for k, v in attrs_raw.items()} if isinstance(attrs_raw, dict) else {}
    dom_raw = _safe_json_loads(snapshot.dom_context, None)
    dom_context = DOMContext.from_dict(dom_raw)
    box_raw = _safe_json_loads(snapshot.bounding_box, None)
    bounding_box = BoundingBox.from_dict(box_raw)
    return ParsedSnapshot(
        snapshot=snapshot,
        attributes=attributes,
        dom_context=dom_context,
        bounding_box=bounding_box,
    )


def compute_similarity(
    snapshot: ElementSnapshot,
    candidate: CandidateElement,
    weights: SimilarityWeights | None = None,
) -> tuple[float, ScoreBreakdown]:
    """Compute 6-dimension similarity score and breakdown for a snapshot/candidate pair."""
    return compute_parsed_similarity(parse_snapshot(snapshot), candidate, weights or SimilarityWeights())


def compute_parsed_similarity(
    parsed: ParsedSnapshot,
    candidate: CandidateElement,
    weights: SimilarityWeights,
) -> tuple[float, ScoreBreakdown]:
    """Compute similarity using an already-parsed snapshot."""
    snap = parsed.snapshot
    text_score = compare_text_content(snap.text_content, candidate.text_content)
    tag_score = compare_tag_names(snap.tag_name, candidate.tag_name)
    attr_score = compare_attributes(parsed.attributes, candidate.attributes)
    struct_score = compare_structure(parsed.dom_context, candidate.dom_context)
    visual_score = compare_visual_position(parsed.bounding_box, candidate.bounding_box)
    aria_score = compare_aria(snap.aria_role, snap.aria_label, candidate.aria_role, candidate.aria_label)

    total_weight = (
        weights.text_content
        + weights.tag_name
        + weights.attributes
        + weights.structure
        + weights.visual_position
        + weights.aria_role
    )
    if total_weight > 0:
        weighted = (
            text_score * weights.text_content
            + tag_score * weights.tag_name
            + attr_score * weights.attributes
            + struct_score * weights.structure
            + visual_score * weights.visual_position
            + aria_score * weights.aria_role
        ) / total_weight
    else:
        weighted = 0.0

    score = _round3(weighted)
    breakdown = ScoreBreakdown(
        text_content=_round3(text_score),
        tag_name=_round3(tag_score),
        attributes=_round3(attr_score),
        structure=_round3(struct_score),
        visual_position=_round3(visual_score),
        aria_role=_round3(aria_score),
        weighted=score,
    )
    return score, breakdown


def compare_text_content(stored: str, candidate: str) -> float:
    """Compare visible text via normalized Levenshtein distance (both empty -> neutral 0.5)."""
    a = _normalize(stored)
    b = _normalize(candidate)
    if not a and not b:
        return 0.5
    if a == b:
        return 1.0
    if not a or not b:
        return 0.0
    max_len = max(len(a), len(b))
    return max(0.0, 1.0 - levenshtein(a, b) / max_len)


def compare_tag_name(stored: str, candidate: str) -> float:
    return compare_tag_names(stored, candidate)


def _normalize_class_tokens(value: str) -> list[str]:
    return [tok for tok in value.split() if tok and not _HASH_CLASS_RE.search(tok)]


def _compare_class_lists(stored: str, candidate: str) -> float:
    a = _normalize_class_tokens(stored)
    b = _normalize_class_tokens(candidate)
    if not a and not b:
        return 0.5
    if not a or not b:
        return 0.0
    set_a = set(a)
    set_b = set(b)
    union = set_a | set_b
    return len(set_a & set_b) / len(union) if union else 0.5


def compare_attributes(stored: dict[str, str], candidate: dict[str, str]) -> float:
    """Weighted Jaccard/similarity comparison over element attributes (ignoring style and hash classes)."""
    stored_f = {k: v for k, v in (stored or {}).items() if k not in IGNORED_KEYS}
    cand_f = {k: v for k, v in (candidate or {}).items() if k not in IGNORED_KEYS}
    all_keys = set(stored_f.keys()) | set(cand_f.keys())
    if not all_keys:
        return 0.5

    match_score = 0.0
    total_weight = 0.0
    for key in all_keys:
        weight = 3.0 if key in HIGH_PRIORITY_KEYS else 1.0
        total_weight += weight
        s_val = stored_f.get(key)
        c_val = cand_f.get(key)
        if s_val is None or c_val is None:
            continue
        if key == "class":
            match_score += weight * _compare_class_lists(s_val, c_val)
        elif s_val == c_val:
            match_score += weight
        else:
            match_score += weight * compare_text_content(s_val, c_val)

    return match_score / total_weight if total_weight > 0 else 0.0


def _compare_sibling_list(stored: list[SiblingInfo], candidate: list[SiblingInfo]) -> float:
    if not stored and not candidate:
        return 1.0
    if not stored or not candidate:
        return 0.0
    min_len = min(len(stored), len(candidate))
    matches = 0.0
    for i in range(min_len):
        if stored[i].tag_name == candidate[i].tag_name:
            matches += 0.5
            if _normalize(stored[i].text_content) == _normalize(candidate[i].text_content):
                matches += 0.5
    return matches / max(len(stored), len(candidate))


def compare_structure(stored: DOMContext | None, candidate: DOMContext | None) -> float:
    """Compare parent chain, sibling ratio, and previous/next sibling context."""
    if stored is None or candidate is None:
        return 0.0

    score = 0.0
    factors = 0

    min_len = min(len(stored.parent_chain), len(candidate.parent_chain))
    max_len = max(len(stored.parent_chain), len(candidate.parent_chain))
    parent_matches = 0.0
    for i in range(min_len):
        sp = stored.parent_chain[i]
        cp = candidate.parent_chain[i]
        if sp.tag_name == cp.tag_name:
            parent_matches += 0.5
            if sp.id and sp.id == cp.id:
                parent_matches += 0.5
            elif set(sp.classes) & set(cp.classes):
                parent_matches += 0.3
    score += (parent_matches / max_len) if max_len > 0 else 0.0
    factors += 1

    if stored.sibling_count > 0 and candidate.sibling_count > 0:
        s_pos = stored.child_index / stored.sibling_count
        c_pos = candidate.child_index / candidate.sibling_count
        score += 1.0 - abs(s_pos - c_pos)
        factors += 1

    prev_s = _compare_sibling_list(stored.previous_siblings, candidate.previous_siblings)
    next_s = _compare_sibling_list(stored.next_siblings, candidate.next_siblings)
    score += (prev_s + next_s) / 2.0
    factors += 1

    return score / factors if factors > 0 else 0.0


def compare_visual_position(stored: BoundingBox | None, candidate: BoundingBox | None) -> float:
    """Compare document-relative bounding box proximity and area ratio."""
    if stored is None or candidate is None:
        return 0.5

    scx = stored.x + stored.width / 2.0
    scy = stored.y + stored.height / 2.0
    ccx = candidate.x + candidate.width / 2.0
    ccy = candidate.y + candidate.height / 2.0
    distance = math.hypot(scx - ccx, scy - ccy)

    vw = stored.viewport_width or candidate.viewport_width or DEFAULT_VIEWPORT_WIDTH
    vh = stored.viewport_height or candidate.viewport_height or DEFAULT_VIEWPORT_HEIGHT
    diag = math.hypot(vw, vh)
    pos_score = max(0.0, 1.0 - distance / (diag * 0.3)) if diag > 0 else 0.5

    s_area = stored.width * stored.height
    c_area = candidate.width * candidate.height
    max_area = max(s_area, c_area)
    size_score = min(s_area, c_area) / max_area if max_area > 0 else 1.0

    return pos_score * 0.7 + size_score * 0.3


def compare_aria(
    stored_role: str | None,
    stored_label: str | None,
    candidate_role: str | None,
    candidate_label: str | None,
) -> float:
    """Compare ARIA role and aria-label (neutral 0.5 if neither specifies ARIA)."""
    score = 0.0
    factors = 0
    if stored_role or candidate_role:
        score += 1.0 if stored_role == candidate_role else 0.0
        factors += 1
    if stored_label or candidate_label:
        if stored_label and candidate_label:
            score += compare_text_content(stored_label, candidate_label)
        factors += 1
    return (score / factors) if factors > 0 else 0.5
