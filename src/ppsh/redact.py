"""Redact secrets and PII from snapshot attributes and text before persistence."""

from __future__ import annotations

import re

SENSITIVE_ATTR_NAMES: frozenset[str] = frozenset(
    {
        "value",
        "nonce",
        "data-token",
        "data-auth",
        "data-session",
        "data-password",
        "data-secret",
        "authorization",
    }
)

SENSITIVE_ATTR_PATTERN = re.compile(
    r"(token|secret|password|passwd|auth|session|csrf|api[-_]?key)",
    re.IGNORECASE,
)

SENSITIVE_QUERY_PATTERN = re.compile(
    r"([?&](?:token|access_token|auth|session|password|key|secret)=)[^&]*",
    re.IGNORECASE,
)

CREDIT_CARD_PATTERN = re.compile(r"\b(?:\d[ -]*?){13,19}\b")


def redact_text(value: str) -> str:
    """Redact sensitive query parameters and credit-card-like digit sequences."""
    if not value:
        return value
    redacted = SENSITIVE_QUERY_PATTERN.sub(r"\1[redacted]", value)
    return CREDIT_CARD_PATTERN.sub("[redacted]", redacted)


def redact_attributes(attributes: dict[str, str], tag_name: str) -> dict[str, str]:
    """Return a copy of element attributes with sensitive values redacted."""
    redacted: dict[str, str] = {}
    input_type = str(attributes.get("type", "")).lower()
    is_secret_input = tag_name.lower() == "input" and input_type in ("password", "hidden")

    for name, value in attributes.items():
        lower = name.lower()
        if (
            lower in SENSITIVE_ATTR_NAMES
            or SENSITIVE_ATTR_PATTERN.search(lower)
            or (lower == "value" and is_secret_input)
        ):
            redacted[name] = "[redacted]"
        else:
            redacted[name] = redact_text(str(value))
    return redacted
