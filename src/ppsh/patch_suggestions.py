"""Suggested Python Page Object patch builder for PPSH healing reports."""

from __future__ import annotations

import os
import re
from pathlib import Path

from ppsh.types import SuggestedPatch

_SKIP_DIRS = {".venv", "venv", "__pycache__", ".git", ".healing-data", "node_modules", "dist", "build"}
_ROLE_RE = re.compile(r'^role=([a-zA-Z0-9_-]+)(?:\[name="([^"]+)"(i)?\])?$')


def healed_selector_to_expression(selector: str) -> str:
    """Convert a healed Playwright selector string to a Python HealablePage expression."""
    role_m = _ROLE_RE.match(selector)
    if role_m:
        role, name, ci = role_m.groups()
        if name is not None:
            exact_arg = ", exact=True" if not ci else ""
            return f"self.healable_page.get_by_role({role!r}, name={name!r}{exact_arg})"
        return f"self.healable_page.get_by_role({role!r})"
    if selector.startswith("text="):
        val = selector[5:]
        exact = val.startswith('"') and val.endswith('"')
        clean = val[1:-1] if exact else val
        return f"self.healable_page.get_by_text({clean!r}, exact=True)" if exact else f"self.healable_page.get_by_text({clean!r})"
    if selector.startswith("label="):
        val = selector[6:]
        exact = val.startswith('"') and val.endswith('"')
        clean = val[1:-1] if exact else val
        return f"self.healable_page.get_by_label({clean!r}, exact=True)" if exact else f"self.healable_page.get_by_label({clean!r})"
    if selector.startswith("placeholder="):
        val = selector[12:]
        exact = val.startswith('"') and val.endswith('"')
        clean = val[1:-1] if exact else val
        return (
            f"self.healable_page.get_by_placeholder({clean!r}, exact=True)"
            if exact
            else f"self.healable_page.get_by_placeholder({clean!r})"
        )
    return f"self.healable_page.locator({selector!r})"


def find_locator_declaration(
    original_selector: str, source_root: str | Path
) -> tuple[str | None, int | None, str | None]:
    """Scan Python files under source_root for a locator declaration containing original_selector."""
    root = Path(source_root)
    if not root.exists():
        return None, None, None

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in _SKIP_DIRS]
        for fname in sorted(filenames):
            if not fname.endswith(".py"):
                continue
            fpath = Path(dirpath) / fname
            try:
                lines = fpath.read_text(encoding="utf-8", errors="ignore").splitlines()
            except OSError:
                continue
            for idx, line in enumerate(lines, start=1):
                if original_selector in line and ("healable_page" in line or "locator(" in line or "get_by_" in line):
                    rel = str(fpath.relative_to(root)).replace("\\", "/")
                    return rel, idx, line
    return None, None, None


def build_suggested_patch(
    original_selector: str, healed_selector: str | None, source_root: str | Path
) -> SuggestedPatch:
    """Build a SuggestedPatch with a unified-style diff for updating a Page Object."""
    if not healed_selector:
        return SuggestedPatch(
            old_locator=original_selector,
            new_locator=None,
            file=None,
            line=None,
            located=False,
            diff="",
            suggestion="No replacement selector available.",
        )

    expr = healed_selector_to_expression(healed_selector)
    rel_file, line_no, line_text = find_locator_declaration(original_selector, source_root)
    if rel_file and line_no and line_text is not None:
        indent = line_text[: len(line_text) - len(line_text.lstrip())]
        new_line = f"{indent}return {expr}" if line_text.lstrip().startswith("return ") else f"{indent}{expr}"
        diff = f"--- {rel_file}:{line_no}\n- {line_text.strip()}\n+ {new_line.strip()}"
        return SuggestedPatch(
            old_locator=original_selector,
            new_locator=healed_selector,
            file=rel_file,
            line=line_no,
            located=True,
            diff=diff,
            suggestion=f"Update {rel_file}:{line_no} to use {expr}",
        )

    diff = f"- {healed_selector_to_expression(original_selector)}\n+ {expr}"
    return SuggestedPatch(
        old_locator=original_selector,
        new_locator=healed_selector,
        file=None,
        line=None,
        located=False,
        diff=diff,
        suggestion=f"Update your page object locator to: {expr}",
    )
