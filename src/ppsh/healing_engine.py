"""Sync and Async self-healing engines matching PSH scoring, confidence tiers, and budgets."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from ppsh.config import HealingConfig
from ppsh.dom_scripts import CAPTURE_ELEMENT_JS, SCAN_CANDIDATES_JS
from ppsh.no_heal import selector_matches_any_no_heal_pattern
from ppsh.redact import redact_attributes, redact_text
from ppsh.similarity import compute_parsed_similarity, parse_snapshot
from ppsh.snapshot_store import SnapshotStore, normalize_test_file
from ppsh.tag_groups import similar_tags_for
from ppsh.types import (
    BoundingBox,
    CandidateElement,
    DOMContext,
    ElementSnapshot,
    HealingEvent,
    HealingResult,
    ScoreBreakdown,
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _candidate_from_raw(raw: dict[str, Any]) -> CandidateElement:
    return CandidateElement(
        selector=str(raw["selector"]),
        tag_name=str(raw["tagName"]),
        text_content=str(raw.get("textContent", "")),
        attributes={str(k): str(v) for k, v in (raw.get("attributes") or {}).items()},
        dom_context=DOMContext.from_dict(raw.get("domContext")),
        bounding_box=BoundingBox.from_dict(raw.get("boundingBox")),
        aria_role=raw.get("ariaRole"),
        aria_label=raw.get("ariaLabel"),
    )


class _BaseHealingEngine:
    """Shared deterministic decision logic for both sync and async engines."""

    def __init__(
        self,
        store: SnapshotStore,
        config: HealingConfig,
        test_file: str = "",
        test_name: str = "",
        event_sink: list[HealingEvent] | None = None,
    ) -> None:
        self.store = store
        self.config = config
        self.test_file = normalize_test_file(test_file)
        self.test_name = test_name
        self.event_sink = event_sink if event_sink is not None else []
        self._heals_this_test = 0
        self._heals_this_run = 0
        self._captured_this_test: set[str] = set()

    def _build_snapshot(
        self,
        element_data: dict[str, Any],
        original_selector: str,
        resolved_selector: str,
    ) -> ElementSnapshot:
        tag_name = str(element_data["tagName"])
        raw_attrs = {str(k): str(v) for k, v in (element_data.get("attributes") or {}).items()}
        raw_text = str(element_data.get("textContent", ""))
        attrs = redact_attributes(raw_attrs, tag_name) if self.config.redact_sensitive_data else raw_attrs
        text_content = redact_text(raw_text) if self.config.redact_sensitive_data else raw_text
        key = SnapshotStore.make_key(self.test_file, self.test_name, original_selector)
        return ElementSnapshot(
            snapshot_key=key,
            test_file=self.test_file,
            test_name=self.test_name,
            original_selector=original_selector,
            tag_name=tag_name,
            text_content=text_content,
            attributes=json.dumps(attrs),
            dom_context=json.dumps(element_data.get("domContext", {})),
            bounding_box=json.dumps(element_data.get("boundingBox")) if element_data.get("boundingBox") else None,
            aria_role=element_data.get("ariaRole"),
            aria_label=element_data.get("ariaLabel"),
            captured_at=_now_iso(),
            resolved_selector=resolved_selector,
        )

    def _check_preconditions(self, original_selector: str) -> tuple[ElementSnapshot | None, HealingResult | None]:
        if not self.config.enabled:
            return None, HealingResult(
                healed=False,
                new_selector=None,
                confidence=0.0,
                needs_review=False,
                explanation="Healing is disabled in config.",
                original_selector=original_selector,
            )
        if selector_matches_any_no_heal_pattern(original_selector, self.config.no_heal_patterns):
            return None, HealingResult(
                healed=False,
                new_selector=None,
                confidence=0.0,
                needs_review=False,
                explanation=f'Selector "{original_selector}" matches a no-heal pattern and will not be healed.',
                original_selector=original_selector,
            )
        if self._heals_this_test >= self.config.max_heals_per_test:
            return None, HealingResult(
                healed=False,
                new_selector=None,
                confidence=0.0,
                needs_review=False,
                explanation=f"Exceeded max_heals_per_test ({self.config.max_heals_per_test}).",
                original_selector=original_selector,
            )
        if self._heals_this_run >= self.config.max_heals_per_run:
            return None, HealingResult(
                healed=False,
                new_selector=None,
                confidence=0.0,
                needs_review=False,
                explanation=f"Exceeded max_heals_per_run ({self.config.max_heals_per_run}).",
                original_selector=original_selector,
            )
        snapshot = self.store.get_snapshot(self.test_file, self.test_name, original_selector)
        if snapshot is None:
            return None, HealingResult(
                healed=False,
                new_selector=None,
                confidence=0.0,
                needs_review=False,
                explanation="No prior snapshot stored for this locator yet. Run once on a passing page to capture a baseline.",
                original_selector=original_selector,
            )
        return snapshot, None

    def _select_best_candidate(
        self,
        snapshot: ElementSnapshot,
        raw_candidates: list[dict[str, Any]],
        original_selector: str,
        action: str = "",
    ) -> HealingResult:
        if not raw_candidates:
            result = HealingResult(
                healed=False,
                new_selector=None,
                confidence=0.0,
                needs_review=False,
                explanation="No candidate elements found on the page.",
                original_selector=original_selector,
            )
            self._record_event(result, action)
            return result

        parsed = parse_snapshot(snapshot)
        scored: list[tuple[float, ScoreBreakdown, CandidateElement]] = []
        for raw in raw_candidates:
            cand = _candidate_from_raw(raw)
            score, breakdown = compute_parsed_similarity(parsed, cand, self.config.similarity_weights)
            scored.append((score, breakdown, cand))
        scored.sort(key=lambda item: item[0], reverse=True)

        best_score, best_breakdown, best_cand = scored[0]

        # Ambiguity margin check
        if len(scored) > 1 and (best_score - scored[1][0]) < self.config.min_ambiguity_margin:
            result = HealingResult(
                healed=False,
                new_selector=None,
                confidence=best_score,
                needs_review=False,
                explanation=(
                    f"Ambiguous candidates: top score {best_score:.3f} ({best_cand.selector}) "
                    f"within margin {self.config.min_ambiguity_margin:.3f} of second candidate "
                    f"{scored[1][0]:.3f} ({scored[1][2].selector})."
                ),
                original_selector=original_selector,
                candidate=best_cand,
                score_breakdown=best_breakdown,
            )
            self._record_event(result, action)
            return result

        if best_score >= self.config.confidence_threshold:
            self._heals_this_test += 1
            self._heals_this_run += 1
            result = HealingResult(
                healed=True,
                new_selector=best_cand.selector,
                confidence=best_score,
                needs_review=False,
                explanation=(
                    f'Auto-healed "{original_selector}" -> "{best_cand.selector}" '
                    f"(confidence {best_score * 100:.1f}% >= {self.config.confidence_threshold * 100:.0f}%)."
                ),
                original_selector=original_selector,
                candidate=best_cand,
                score_breakdown=best_breakdown,
            )
        elif best_score >= self.config.review_floor_threshold:
            self._heals_this_test += 1
            self._heals_this_run += 1
            result = HealingResult(
                healed=True,
                new_selector=best_cand.selector,
                confidence=best_score,
                needs_review=True,
                explanation=(
                    f'Healed with review flag: "{original_selector}" -> "{best_cand.selector}" '
                    f"(confidence {best_score * 100:.1f}% between {self.config.review_floor_threshold * 100:.0f}% "
                    f"and {self.config.confidence_threshold * 100:.0f}%)."
                ),
                original_selector=original_selector,
                candidate=best_cand,
                score_breakdown=best_breakdown,
            )
        else:
            result = HealingResult(
                healed=False,
                new_selector=None,
                confidence=best_score,
                needs_review=False,
                explanation=(
                    f'Rejected heal for "{original_selector}": best candidate "{best_cand.selector}" '
                    f"scored {best_score * 100:.1f}% < review floor {self.config.review_floor_threshold * 100:.0f}%."
                ),
                original_selector=original_selector,
                candidate=best_cand,
                score_breakdown=best_breakdown,
            )

        self._record_event(result, action)
        return result

    def _record_event(self, result: HealingResult, action: str) -> None:
        event = HealingEvent(
            test_file=self.test_file,
            test_name=self.test_name,
            original_selector=result.original_selector,
            healed_selector=result.new_selector,
            healed=result.healed,
            confidence=result.confidence,
            needs_review=result.needs_review,
            explanation=result.explanation,
            timestamp=_now_iso(),
            score_breakdown=result.score_breakdown,
            action=action,
        )
        self.event_sink.append(event)
        self.store.log_healing_event(event)
        if self.config.verbose:
            tag = "HEALED" if (result.healed and not result.needs_review) else ("REVIEW" if result.needs_review else "FAILED")
            print(f"[PPSH {tag}] {self.test_name}: {result.explanation}")


class SyncHealingEngine(_BaseHealingEngine):
    """Synchronous healing engine for playwright.sync_api."""

    def capture_from_locator(self, locator: Any, original_selector: str, resolved_selector: str | None = None) -> None:
        resolved = resolved_selector or original_selector
        key = SnapshotStore.make_key(self.test_file, self.test_name, original_selector)
        if key in self._captured_this_test and resolved == original_selector:
            return
        try:
            data = locator.first.evaluate(CAPTURE_ELEMENT_JS, {"depth": self.config.dom_context_depth})
            if data:
                snap = self._build_snapshot(data, original_selector, resolved)
                self.store.upsert_snapshot(snap)
                self._captured_this_test.add(key)
        except Exception:
            pass

    def heal(self, scope: Any, original_selector: str, action: str = "") -> HealingResult:
        snapshot, early = self._check_preconditions(original_selector)
        if early is not None or snapshot is None:
            if early is not None:
                self._record_event(early, action)
            return early  # type: ignore[return-value]

        tags = similar_tags_for(snapshot.tag_name)
        stored_box = json.loads(snapshot.bounding_box) if snapshot.bounding_box else None
        allow_empty = bool(stored_box and stored_box.get("width") == 0 and stored_box.get("height") == 0)
        raw_candidates = scope.evaluate(
            SCAN_CANDIDATES_JS,
            {
                "tags": tags,
                "depth": self.config.dom_context_depth,
                "maxCandidates": self.config.max_candidates,
                "allowEmptyBoxes": allow_empty,
            },
        )
        return self._select_best_candidate(snapshot, raw_candidates or [], original_selector, action)


class AsyncHealingEngine(_BaseHealingEngine):
    """Asynchronous healing engine for playwright.async_api."""

    async def capture_from_locator(
        self, locator: Any, original_selector: str, resolved_selector: str | None = None
    ) -> None:
        resolved = resolved_selector or original_selector
        key = SnapshotStore.make_key(self.test_file, self.test_name, original_selector)
        if key in self._captured_this_test and resolved == original_selector:
            return
        try:
            data = await locator.first.evaluate(CAPTURE_ELEMENT_JS, {"depth": self.config.dom_context_depth})
            if data:
                snap = self._build_snapshot(data, original_selector, resolved)
                self.store.upsert_snapshot(snap)
                self._captured_this_test.add(key)
        except Exception:
            pass

    async def heal(self, scope: Any, original_selector: str, action: str = "") -> HealingResult:
        snapshot, early = self._check_preconditions(original_selector)
        if early is not None or snapshot is None:
            if early is not None:
                self._record_event(early, action)
            return early  # type: ignore[return-value]

        tags = similar_tags_for(snapshot.tag_name)
        stored_box = json.loads(snapshot.bounding_box) if snapshot.bounding_box else None
        allow_empty = bool(stored_box and stored_box.get("width") == 0 and stored_box.get("height") == 0)
        raw_candidates = await scope.evaluate(
            SCAN_CANDIDATES_JS,
            {
                "tags": tags,
                "depth": self.config.dom_context_depth,
                "maxCandidates": self.config.max_candidates,
                "allowEmptyBoxes": allow_empty,
            },
        )
        return self._select_best_candidate(snapshot, raw_candidates or [], original_selector, action)
