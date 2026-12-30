"""Configuration for PPSH (pytest-playwright-self-healing)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

StorageBackend = Literal["auto", "sqlite", "json"]

_CAMEL_TO_SNAKE: dict[str, str] = {
    "confidenceThreshold": "confidence_threshold",
    "maxHealsPerTest": "max_heals_per_test",
    "maxHealsPerRun": "max_heals_per_run",
    "dbPath": "db_path",
    "domContextDepth": "dom_context_depth",
    "similarityWeights": "similarity_weights",
    "reviewFloorThreshold": "review_floor_threshold",
    "noHealPatterns": "no_heal_patterns",
    "probeTimeout": "probe_timeout",
    "healGraceTimeout": "heal_grace_timeout",
    "failOnReview": "fail_on_review",
    "fastHeal": "fast_heal",
    "healAbsenceQueries": "heal_absence_queries",
    "minAmbiguityMargin": "min_ambiguity_margin",
    "maxCandidates": "max_candidates",
    "redactSensitiveData": "redact_sensitive_data",
    "healingLogLimit": "healing_log_limit",
    "maxUnreviewedHeals": "max_unreviewed_heals",
    "approvedHealsPath": "approved_heals_path",
    "reportDir": "report_dir",
}

_WEIGHT_CAMEL_TO_SNAKE: dict[str, str] = {
    "textContent": "text_content",
    "tagName": "tag_name",
    "visualPosition": "visual_position",
    "ariaRole": "aria_role",
}


@dataclass
class SimilarityWeights:
    """Weights for the 6 similarity scoring dimensions (normalized internally)."""

    text_content: float = 0.30
    tag_name: float = 0.10
    attributes: float = 0.25
    structure: float = 0.15
    visual_position: float = 0.10
    aria_role: float = 0.10

    @classmethod
    def from_mapping(cls, raw: dict[str, Any] | SimilarityWeights | None) -> SimilarityWeights:
        if isinstance(raw, SimilarityWeights):
            return cls(
                text_content=raw.text_content,
                tag_name=raw.tag_name,
                attributes=raw.attributes,
                structure=raw.structure,
                visual_position=raw.visual_position,
                aria_role=raw.aria_role,
            )
        base = cls()
        if not raw:
            return base
        normalized = {_WEIGHT_CAMEL_TO_SNAKE.get(k, k): float(v) for k, v in raw.items()}
        return cls(
            text_content=normalized.get("text_content", base.text_content),
            tag_name=normalized.get("tag_name", base.tag_name),
            attributes=normalized.get("attributes", base.attributes),
            structure=normalized.get("structure", base.structure),
            visual_position=normalized.get("visual_position", base.visual_position),
            aria_role=normalized.get("aria_role", base.aria_role),
        )


@dataclass
class HealingConfig:
    """Runtime configuration for PPSH self-healing."""

    confidence_threshold: float = 0.75
    max_heals_per_test: int = 3
    max_heals_per_run: int = 15
    enabled: bool = True
    db_path: str = ".healing-data/snapshots.db"
    report_dir: str = ".healing-data/reports"
    verbose: bool = False
    dom_context_depth: int = 3
    similarity_weights: SimilarityWeights = field(default_factory=SimilarityWeights)
    review_floor_threshold: float = 0.50
    no_heal_patterns: list[str] = field(
        default_factory=lambda: ["assert", "expect", "verify", "check", "validate"]
    )
    timeout: int = 30000
    probe_timeout: int = 1000
    heal_grace_timeout: int = 2000
    fail_on_review: bool = False
    fast_heal: bool = False
    heal_absence_queries: bool = False
    min_ambiguity_margin: float = 0.05
    max_candidates: int = 200
    storage: StorageBackend = "auto"
    redact_sensitive_data: bool = True
    healing_log_limit: int = 5000
    max_unreviewed_heals: int | None = None
    approved_heals_path: str = ".healing-data/approved-heals.json"


DEFAULT_CONFIG = HealingConfig()


def create_config(overrides: dict[str, Any] | HealingConfig | None = None, **kwargs: Any) -> HealingConfig:
    """Merge partial overrides (snake_case or camelCase) with DEFAULT_CONFIG."""
    merged: dict[str, Any] = {}
    if isinstance(overrides, HealingConfig):
        return overrides
    if overrides:
        for k, v in overrides.items():
            merged[_CAMEL_TO_SNAKE.get(k, k)] = v
    for k, v in kwargs.items():
        merged[_CAMEL_TO_SNAKE.get(k, k)] = v

    weights = SimilarityWeights.from_mapping(merged.pop("similarity_weights", None))
    valid_fields = set(HealingConfig.__dataclass_fields__.keys())
    unknown = set(merged.keys()) - valid_fields
    if unknown:
        raise ValueError(f"[ppsh] Unknown configuration option(s): {', '.join(sorted(unknown))}")

    cfg = HealingConfig(similarity_weights=weights, **merged)

    if cfg.max_unreviewed_heals is not None:
        if isinstance(cfg.max_unreviewed_heals, bool) or not isinstance(cfg.max_unreviewed_heals, int) or cfg.max_unreviewed_heals < 0:
            raise ValueError(
                f"[ppsh] max_unreviewed_heals must be a non-negative integer, received {cfg.max_unreviewed_heals!r}."
            )
    if not isinstance(cfg.approved_heals_path, str) or not cfg.approved_heals_path.strip():
        raise ValueError("[ppsh] approved_heals_path must be a non-empty string.")
    if cfg.storage not in ("auto", "sqlite", "json"):
        raise ValueError(f"[ppsh] storage must be 'auto', 'sqlite', or 'json', received {cfg.storage!r}.")

    return cfg


def define_healing_config(**kwargs: Any) -> dict[str, Any]:
    """Helper returning a validated dictionary of healing config overrides."""
    create_config(kwargs)
    return dict(kwargs)
