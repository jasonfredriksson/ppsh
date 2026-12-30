"""Shared type definitions for PPSH (pytest-playwright-self-healing)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class BoundingBox:
    """Bounding box of an element in document coordinates."""

    x: float
    y: float
    width: float
    height: float
    viewport_width: float | None = None
    viewport_height: float | None = None

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height,
        }
        if self.viewport_width is not None:
            data["viewportWidth"] = self.viewport_width
        if self.viewport_height is not None:
            data["viewportHeight"] = self.viewport_height
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> BoundingBox | None:
        if not data or not isinstance(data, dict):
            return None
        return cls(
            x=float(data.get("x", 0.0)),
            y=float(data.get("y", 0.0)),
            width=float(data.get("width", 0.0)),
            height=float(data.get("height", 0.0)),
            viewport_width=(
                float(data["viewportWidth"])
                if data.get("viewportWidth") is not None
                else (float(data["viewport_width"]) if data.get("viewport_width") is not None else None)
            ),
            viewport_height=(
                float(data["viewportHeight"])
                if data.get("viewportHeight") is not None
                else (float(data["viewport_height"]) if data.get("viewport_height") is not None else None)
            ),
        )


@dataclass
class ParentInfo:
    tag_name: str
    id: str | None = None
    classes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"tagName": self.tag_name, "id": self.id, "classes": list(self.classes)}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ParentInfo:
        return cls(
            tag_name=str(data.get("tagName", data.get("tag_name", ""))),
            id=data.get("id"),
            classes=list(data.get("classes", [])),
        )


@dataclass
class SiblingInfo:
    tag_name: str
    text_content: str = ""
    id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"tagName": self.tag_name, "textContent": self.text_content, "id": self.id}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SiblingInfo:
        return cls(
            tag_name=str(data.get("tagName", data.get("tag_name", ""))),
            text_content=str(data.get("textContent", data.get("text_content", ""))),
            id=data.get("id"),
        )


@dataclass
class DOMContext:
    parent_chain: list[ParentInfo] = field(default_factory=list)
    previous_siblings: list[SiblingInfo] = field(default_factory=list)
    next_siblings: list[SiblingInfo] = field(default_factory=list)
    child_index: int = 0
    sibling_count: int = 1

    def to_dict(self) -> dict[str, Any]:
        return {
            "parentChain": [p.to_dict() for p in self.parent_chain],
            "previousSiblings": [s.to_dict() for s in self.previous_siblings],
            "nextSiblings": [s.to_dict() for s in self.next_siblings],
            "childIndex": self.child_index,
            "siblingCount": self.sibling_count,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> DOMContext:
        if not data or not isinstance(data, dict):
            return cls()
        return cls(
            parent_chain=[ParentInfo.from_dict(p) for p in data.get("parentChain", data.get("parent_chain", []))],
            previous_siblings=[
                SiblingInfo.from_dict(s) for s in data.get("previousSiblings", data.get("previous_siblings", []))
            ],
            next_siblings=[
                SiblingInfo.from_dict(s) for s in data.get("nextSiblings", data.get("next_siblings", []))
            ],
            child_index=int(data.get("childIndex", data.get("child_index", 0))),
            sibling_count=int(data.get("siblingCount", data.get("sibling_count", 1))),
        )


@dataclass
class ElementSnapshot:
    snapshot_key: str
    test_file: str
    test_name: str
    original_selector: str
    tag_name: str
    text_content: str
    attributes: str
    dom_context: str
    bounding_box: str | None
    aria_role: str | None
    aria_label: str | None
    captured_at: str
    resolved_selector: str
    id: int | None = None


@dataclass
class ParsedSnapshot:
    snapshot: ElementSnapshot
    attributes: dict[str, str]
    dom_context: DOMContext
    bounding_box: BoundingBox | None


@dataclass
class CandidateElement:
    selector: str
    tag_name: str
    text_content: str
    attributes: dict[str, str]
    dom_context: DOMContext
    bounding_box: BoundingBox | None = None
    aria_role: str | None = None
    aria_label: str | None = None


@dataclass
class ScoreBreakdown:
    text_content: float
    tag_name: float
    attributes: float
    structure: float
    visual_position: float
    aria_role: float
    weighted: float

    def to_dict(self) -> dict[str, float]:
        return {
            "textContent": self.text_content,
            "tagName": self.tag_name,
            "attributes": self.attributes,
            "structure": self.structure,
            "visualPosition": self.visual_position,
            "ariaRole": self.aria_role,
            "weighted": self.weighted,
        }


@dataclass
class HealingResult:
    healed: bool
    new_selector: str | None
    confidence: float
    needs_review: bool
    explanation: str
    original_selector: str
    candidate: CandidateElement | None = None
    score_breakdown: ScoreBreakdown | None = None


@dataclass
class SuggestedPatch:
    old_locator: str
    new_locator: str | None
    file: str | None
    line: int | None
    located: bool
    diff: str
    suggestion: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "oldLocator": self.old_locator,
            "newLocator": self.new_locator,
            "file": self.file,
            "line": self.line,
            "located": self.located,
            "diff": self.diff,
            "suggestion": self.suggestion,
        }


@dataclass
class HealingEvent:
    test_file: str
    test_name: str
    original_selector: str
    healed_selector: str | None
    healed: bool
    confidence: float
    needs_review: bool
    explanation: str
    timestamp: str
    score_breakdown: ScoreBreakdown | None = None
    action: str = ""
    suggested_patch: SuggestedPatch | None = None

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "testFile": self.test_file,
            "testName": self.test_name,
            "originalSelector": self.original_selector,
            "healedSelector": self.healed_selector,
            "healed": self.healed,
            "confidence": self.confidence,
            "needsReview": self.needs_review,
            "explanation": self.explanation,
            "timestamp": self.timestamp,
            "scoreBreakdown": self.score_breakdown.to_dict() if self.score_breakdown else None,
            "action": self.action,
        }
        if self.suggested_patch is not None:
            data["suggestedPatch"] = self.suggested_patch.to_dict()
        return data
