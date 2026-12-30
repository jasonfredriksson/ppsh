"""Playwright selector builders matching PSH selector-utils."""

from __future__ import annotations


def escape_css(value: str) -> str:
    """Escape special characters inside CSS/Playwright quoted selector values."""
    return (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("'", "\\'")
        .replace("\n", "\\n")
        .replace("\t", "\\t")
    )


def build_role_selector(role: str, name: str | None = None, exact: bool = False) -> str:
    """Build a Playwright role selector string."""
    selector = f"role={role}"
    if name is not None:
        escaped = escape_css(name)
        suffix = "" if exact else "i"
        selector += f'[name="{escaped}"{suffix}]'
    return selector


def build_text_selector(text: str, exact: bool = False) -> str:
    """Build a Playwright text selector string."""
    escaped = escape_css(text)
    return f'text="{escaped}"' if exact else f"text={escaped}"


def build_label_selector(text: str, exact: bool = False) -> str:
    """Build a Playwright label selector string."""
    escaped = escape_css(text)
    return f'label="{escaped}"' if exact else f"label={escaped}"


def build_placeholder_selector(text: str, exact: bool = False) -> str:
    """Build a Playwright placeholder selector string."""
    escaped = escape_css(text)
    return f'placeholder="{escaped}"' if exact else f"placeholder={escaped}"
