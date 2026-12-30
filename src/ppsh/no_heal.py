"""No-heal pattern matching on word/token and camelCase boundaries."""

from __future__ import annotations

import re

_SPLIT_CAMEL = re.compile(r"([a-z0-9])([A-Z])")
_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize_selector(selector: str) -> set[str]:
    spaced = _SPLIT_CAMEL.sub(r"\1 \2", selector)
    return set(_TOKEN_RE.findall(spaced.lower()))


def selector_matches_no_heal_pattern(selector: str, pattern: str) -> bool:
    """Return True when selector contains pattern as a whole token (case-insensitive).

    Splits camelCase and non-alphanumeric boundaries so 'check' matches
    '#check-box', 'data-testid=check_ok', and 'checkStatus', but does NOT match
    '#checkout-btn' or '#paycheck'.
    """
    cleaned = (pattern or "").strip().lower()
    if not cleaned:
        return False
    tokens = _tokenize_selector(selector or "")
    pattern_tokens = _TOKEN_RE.findall(_SPLIT_CAMEL.sub(r"\1 \2", cleaned).lower())
    if not pattern_tokens:
        return False
    return all(tok in tokens for tok in pattern_tokens)


def selector_matches_any_no_heal_pattern(selector: str, patterns: list[str]) -> bool:
    """Return True if selector matches any pattern in patterns."""
    return any(selector_matches_no_heal_pattern(selector, p) for p in patterns)
