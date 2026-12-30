"""Semantic HTML tag groups matching PSH (playwright-self-healing)."""

from __future__ import annotations

SEMANTIC_GROUPS: dict[str, list[str]] = {
    "clickable": ["button", "a", "summary"],
    "input": ["input", "textarea", "select"],
    "heading": ["h1", "h2", "h3", "h4", "h5", "h6"],
    "container": ["div", "section", "article", "main", "aside", "header", "footer", "nav"],
    "text": ["p", "span", "label", "strong", "em", "small"],
    "list_item": ["li", "dt", "dd", "tr"],
}


def compare_tag_names(stored: str, candidate: str) -> float:
    """Return 1.0 for identical tags, 0.6 for same semantic group, else 0.0."""
    stored_lower = (stored or "").lower()
    candidate_lower = (candidate or "").lower()
    if stored_lower == candidate_lower:
        return 1.0
    for group in SEMANTIC_GROUPS.values():
        if stored_lower in group and candidate_lower in group:
            return 0.6
    return 0.0


def similar_tags_for(tag: str) -> list[str]:
    """Return all tags in the same semantic group(s), always including tag itself."""
    tag_lower = (tag or "").lower()
    similar: set[str] = {tag_lower}
    for group in SEMANTIC_GROUPS.values():
        if tag_lower in group:
            similar.update(group)
    return sorted(similar)
