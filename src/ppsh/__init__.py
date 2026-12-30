"""PPSH (pytest-playwright-self-healing) — Self-healing locator framework for Python Playwright.

Runs on any laptop: no GPU, model, or subscription needed.
Heal locators, never assertions.
"""

from ppsh.approved_heals import (
    DEFAULT_APPROVED_HEALS_PATH,
    DEFAULT_REPORT_PATH,
    ApprovedHeal,
    ApproveFromReportResult,
    StrictReviewResult,
    approve_heals_from_report,
    evaluate_strict_review,
    find_unreviewed_heals,
    heal_approval_key,
    is_heal_approved,
    read_approved_heals,
    write_approved_heals,
)
from ppsh.config import DEFAULT_CONFIG, HealingConfig, SimilarityWeights, create_config, define_healing_config
from ppsh.healable_page import (
    AsyncBasePage,
    AsyncHealableLocator,
    AsyncHealablePage,
    BasePage,
    HealableLocator,
    HealablePage,
    ReviewRequiredError,
)
from ppsh.healing_engine import AsyncHealingEngine, SyncHealingEngine
from ppsh.no_heal import selector_matches_any_no_heal_pattern, selector_matches_no_heal_pattern
from ppsh.patch_suggestions import build_suggested_patch, find_locator_declaration, healed_selector_to_expression
from ppsh.redact import redact_attributes, redact_text
from ppsh.reporter import SelfHealingReporter
from ppsh.selector_utils import (
    build_label_selector,
    build_placeholder_selector,
    build_role_selector,
    build_text_selector,
    escape_css,
)
from ppsh.similarity import compute_parsed_similarity, compute_similarity, parse_snapshot
from ppsh.snapshot_store import SnapshotStore
from ppsh.tag_groups import compare_tag_names, similar_tags_for
from ppsh.types import (
    BoundingBox,
    CandidateElement,
    DOMContext,
    ElementSnapshot,
    HealingEvent,
    HealingResult,
    ParentInfo,
    ParsedSnapshot,
    ScoreBreakdown,
    SiblingInfo,
    SuggestedPatch,
)

__version__ = "1.0.0"

__all__ = [
    "__version__",
    "DEFAULT_APPROVED_HEALS_PATH",
    "DEFAULT_CONFIG",
    "DEFAULT_REPORT_PATH",
    "ApprovedHeal",
    "ApproveFromReportResult",
    "AsyncBasePage",
    "AsyncHealableLocator",
    "AsyncHealablePage",
    "AsyncHealingEngine",
    "BasePage",
    "BoundingBox",
    "CandidateElement",
    "DOMContext",
    "ElementSnapshot",
    "HealableLocator",
    "HealablePage",
    "HealingConfig",
    "HealingEvent",
    "HealingResult",
    "ParentInfo",
    "ParsedSnapshot",
    "ReviewRequiredError",
    "ScoreBreakdown",
    "SelfHealingReporter",
    "SiblingInfo",
    "SimilarityWeights",
    "SnapshotStore",
    "StrictReviewResult",
    "SuggestedPatch",
    "SyncHealingEngine",
    "approve_heals_from_report",
    "build_label_selector",
    "build_placeholder_selector",
    "build_role_selector",
    "build_suggested_patch",
    "build_text_selector",
    "compare_tag_names",
    "compute_parsed_similarity",
    "compute_similarity",
    "create_config",
    "define_healing_config",
    "escape_css",
    "evaluate_strict_review",
    "find_locator_declaration",
    "find_unreviewed_heals",
    "heal_approval_key",
    "healed_selector_to_expression",
    "is_heal_approved",
    "parse_snapshot",
    "read_approved_heals",
    "redact_attributes",
    "redact_text",
    "selector_matches_any_no_heal_pattern",
    "selector_matches_no_heal_pattern",
    "similar_tags_for",
    "write_approved_heals",
]
