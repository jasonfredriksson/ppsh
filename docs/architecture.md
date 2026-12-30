# PPSH Architecture

PPSH mirrors the architecture of [PSH (`playwright-self-healing`)](https://github.com/jasonfredriksson/playwright-self-healing):

1. **Baseline Capture**: Whenever a locator succeeds, `dom_scripts.CAPTURE_ELEMENT_JS` records its tag, text, redacted attributes, DOM parent/sibling context, document-relative bounding box, and ARIA metadata into `SnapshotStore` (SQLite by default, JSON fallback).
2. **Candidate Discovery**: When a locator fails after `probe_timeout` (+ `heal_grace_timeout`), `dom_scripts.SCAN_CANDIDATES_JS` scans visible elements matching semantic tag groups (`tag_groups.py`).
3. **Deterministic 6-Dimension Scoring**: `similarity.py` scores every candidate locally in Python across text content (30%), attributes (25%), DOM structure (15%), tag name (10%), visual position (10%), and ARIA role/label (10%).
4. **Confidence Tiers & Safety Guards**:
   - `score >= confidence_threshold` (0.75): auto-heal.
   - `review_floor_threshold <= score < confidence_threshold` (0.50–0.75): heal and flag for review (or fail immediately if `fail_on_review=True`).
   - `score < review_floor_threshold` or top-2 ambiguity within `min_ambiguity_margin` (0.05): reject and fail normally.
   - Assertions on raw `self.page` and selectors matching `no_heal_patterns` are **never** healed.
