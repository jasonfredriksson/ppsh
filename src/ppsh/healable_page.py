"""Sync and Async HealablePage, HealableLocator, HealableFrame, and BasePage."""

from __future__ import annotations

from typing import Any, Callable

from ppsh.config import HealingConfig, create_config
from ppsh.healing_engine import AsyncHealingEngine, SyncHealingEngine
from ppsh.selector_utils import (
    build_label_selector,
    build_placeholder_selector,
    build_role_selector,
    build_text_selector,
)
from ppsh.snapshot_store import SnapshotStore
from ppsh.types import HealingEvent


class ReviewRequiredError(RuntimeError):
    """Raised when fail_on_review is True and a heal lands in the review tier."""


class HealableLocator:
    """Synchronous self-healing Playwright locator wrapper."""

    def __init__(
        self,
        scope: Any,
        engine: SyncHealingEngine,
        selector_key: str,
        locator_factory: Callable[[Any], Any],
    ) -> None:
        self._scope = scope
        self._engine = engine
        self._selector_key = selector_key
        self._factory = locator_factory

    @property
    def raw(self) -> Any:
        """Return the underlying raw Playwright Locator (never heals)."""
        return self._factory(self._scope)

    def _resolve_for_action(self, action_name: str, timeout: int | None = None) -> tuple[Any, str]:
        cfg = self._engine.config
        probe = min(cfg.probe_timeout, timeout) if timeout is not None else cfg.probe_timeout
        original = self._factory(self._scope)
        try:
            original.first.wait_for(state="attached", timeout=probe)
            self._engine.capture_from_locator(original, self._selector_key, self._selector_key)
            return original, self._selector_key
        except Exception:
            pass

        if not cfg.fast_heal and cfg.heal_grace_timeout > 0:
            try:
                original.first.wait_for(state="attached", timeout=cfg.heal_grace_timeout)
                self._engine.capture_from_locator(original, self._selector_key, self._selector_key)
                return original, self._selector_key
            except Exception:
                pass

        result = self._engine.heal(self._scope, self._selector_key, action=action_name)
        if result.healed and result.new_selector:
            if result.needs_review and cfg.fail_on_review:
                raise ReviewRequiredError(
                    f"[PPSH fail_on_review] {result.explanation}"
                )
            healed_loc = self._scope.locator(result.new_selector)
            self._engine.capture_from_locator(healed_loc, self._selector_key, result.new_selector)
            return healed_loc, result.new_selector

        return original, self._selector_key

    def _run_action(self, method: str, *args: Any, **kwargs: Any) -> Any:
        timeout = kwargs.get("timeout")
        loc, _ = self._resolve_for_action(method, timeout=timeout)
        return getattr(loc, method)(*args, **kwargs)

    # Interactive actions (self-healing)
    def click(self, **kwargs: Any) -> None:
        self._run_action("click", **kwargs)

    def dblclick(self, **kwargs: Any) -> None:
        self._run_action("dblclick", **kwargs)

    def fill(self, value: str, **kwargs: Any) -> None:
        self._run_action("fill", value, **kwargs)

    def type(self, text: str, **kwargs: Any) -> None:
        self._run_action("type", text, **kwargs)

    def press(self, key: str, **kwargs: Any) -> None:
        self._run_action("press", key, **kwargs)

    def check(self, **kwargs: Any) -> None:
        self._run_action("check", **kwargs)

    def uncheck(self, **kwargs: Any) -> None:
        self._run_action("uncheck", **kwargs)

    def select_option(self, *args: Any, **kwargs: Any) -> Any:
        return self._run_action("select_option", *args, **kwargs)

    def hover(self, **kwargs: Any) -> None:
        self._run_action("hover", **kwargs)

    def focus(self, **kwargs: Any) -> None:
        self._run_action("focus", **kwargs)

    def tap(self, **kwargs: Any) -> None:
        self._run_action("tap", **kwargs)

    def clear(self, **kwargs: Any) -> None:
        self._run_action("clear", **kwargs)

    def set_input_files(self, files: Any, **kwargs: Any) -> None:
        self._run_action("set_input_files", files, **kwargs)

    def scroll_into_view_if_needed(self, **kwargs: Any) -> None:
        self._run_action("scroll_into_view_if_needed", **kwargs)

    def inner_text(self, **kwargs: Any) -> str:
        return str(self._run_action("inner_text", **kwargs))

    def text_content(self, **kwargs: Any) -> str | None:
        return self._run_action("text_content", **kwargs)

    def input_value(self, **kwargs: Any) -> str:
        return str(self._run_action("input_value", **kwargs))

    def get_attribute(self, name: str, **kwargs: Any) -> str | None:
        return self._run_action("get_attribute", name, **kwargs)

    def wait_for(self, **kwargs: Any) -> None:
        self._run_action("wait_for", **kwargs)

    # Absence / state queries: do NOT heal by default unless heal_absence_queries=True
    def count(self) -> int:
        if not self._engine.config.heal_absence_queries:
            return int(self.raw.count())
        loc, _ = self._resolve_for_action("count")
        return int(loc.count())

    def is_visible(self, **kwargs: Any) -> bool:
        if not self._engine.config.heal_absence_queries:
            return bool(self.raw.is_visible(**kwargs))
        loc, _ = self._resolve_for_action("is_visible")
        return bool(loc.is_visible(**kwargs))

    def is_hidden(self, **kwargs: Any) -> bool:
        if not self._engine.config.heal_absence_queries:
            return bool(self.raw.is_hidden(**kwargs))
        loc, _ = self._resolve_for_action("is_hidden")
        return bool(loc.is_hidden(**kwargs))

    def is_enabled(self, **kwargs: Any) -> bool:
        return bool(self._run_action("is_enabled", **kwargs))

    def is_checked(self, **kwargs: Any) -> bool:
        return bool(self._run_action("is_checked", **kwargs))


class HealablePage:
    """Synchronous self-healing wrapper around a Playwright Page."""

    def __init__(
        self,
        page: Any,
        *,
        config: HealingConfig | dict[str, Any] | None = None,
        store: SnapshotStore | None = None,
        test_file: str = "",
        test_name: str = "",
        event_sink: list[HealingEvent] | None = None,
    ) -> None:
        self.page = page
        self.config = create_config(config)
        self.store = store or SnapshotStore(
            db_path=self.config.db_path,
            storage=self.config.storage,
            healing_log_limit=self.config.healing_log_limit,
        )
        self.engine = SyncHealingEngine(
            store=self.store,
            config=self.config,
            test_file=test_file,
            test_name=test_name,
            event_sink=event_sink,
        )

    def goto(self, url: str, **kwargs: Any) -> Any:
        return self.page.goto(url, **kwargs)

    def locator(self, selector: str, **kwargs: Any) -> HealableLocator:
        return HealableLocator(self.page, self.engine, selector, lambda s: s.locator(selector, **kwargs))

    def get_by_role(self, role: str, **kwargs: Any) -> HealableLocator:
        key = build_role_selector(role, kwargs.get("name"), bool(kwargs.get("exact", False)))
        return HealableLocator(self.page, self.engine, key, lambda s: s.get_by_role(role, **kwargs))

    def get_by_text(self, text: str, **kwargs: Any) -> HealableLocator:
        key = build_text_selector(text, bool(kwargs.get("exact", False)))
        return HealableLocator(self.page, self.engine, key, lambda s: s.get_by_text(text, **kwargs))

    def get_by_label(self, text: str, **kwargs: Any) -> HealableLocator:
        key = build_label_selector(text, bool(kwargs.get("exact", False)))
        return HealableLocator(self.page, self.engine, key, lambda s: s.get_by_label(text, **kwargs))

    def get_by_placeholder(self, text: str, **kwargs: Any) -> HealableLocator:
        key = build_placeholder_selector(text, bool(kwargs.get("exact", False)))
        return HealableLocator(self.page, self.engine, key, lambda s: s.get_by_placeholder(text, **kwargs))

    def get_by_test_id(self, test_id: str) -> HealableLocator:
        key = f'[data-testid="{test_id}"]'
        return HealableLocator(self.page, self.engine, key, lambda s: s.get_by_test_id(test_id))

    def get_by_alt_text(self, text: str, **kwargs: Any) -> HealableLocator:
        key = f'alt="{text}"'
        return HealableLocator(self.page, self.engine, key, lambda s: s.get_by_alt_text(text, **kwargs))

    def get_by_title(self, text: str, **kwargs: Any) -> HealableLocator:
        key = f'title="{text}"'
        return HealableLocator(self.page, self.engine, key, lambda s: s.get_by_title(text, **kwargs))


class BasePage:
    """Reusable Page Object Model base class wrapping HealablePage (sync).

    - Use self.healable_page for interactive action locators (self-healing).
    - Use self.page for raw Playwright locators returned to tests for expect(...) assertions (never healed).
    """

    def __init__(self, healable_page: HealablePage) -> None:
        self.healable_page = healable_page
        self.page = healable_page.page


# ─── Async API ───────────────────────────────────────────────────────


class AsyncHealableLocator:
    """Asynchronous self-healing Playwright locator wrapper."""

    def __init__(
        self,
        scope: Any,
        engine: AsyncHealingEngine,
        selector_key: str,
        locator_factory: Callable[[Any], Any],
    ) -> None:
        self._scope = scope
        self._engine = engine
        self._selector_key = selector_key
        self._factory = locator_factory

    @property
    def raw(self) -> Any:
        return self._factory(self._scope)

    async def _resolve_for_action(self, action_name: str, timeout: int | None = None) -> tuple[Any, str]:
        cfg = self._engine.config
        probe = min(cfg.probe_timeout, timeout) if timeout is not None else cfg.probe_timeout
        original = self._factory(self._scope)
        try:
            await original.first.wait_for(state="attached", timeout=probe)
            await self._engine.capture_from_locator(original, self._selector_key, self._selector_key)
            return original, self._selector_key
        except Exception:
            pass

        if not cfg.fast_heal and cfg.heal_grace_timeout > 0:
            try:
                await original.first.wait_for(state="attached", timeout=cfg.heal_grace_timeout)
                await self._engine.capture_from_locator(original, self._selector_key, self._selector_key)
                return original, self._selector_key
            except Exception:
                pass

        result = await self._engine.heal(self._scope, self._selector_key, action=action_name)
        if result.healed and result.new_selector:
            if result.needs_review and cfg.fail_on_review:
                raise ReviewRequiredError(f"[PPSH fail_on_review] {result.explanation}")
            healed_loc = self._scope.locator(result.new_selector)
            await self._engine.capture_from_locator(healed_loc, self._selector_key, result.new_selector)
            return healed_loc, result.new_selector

        return original, self._selector_key

    async def _run_action(self, method: str, *args: Any, **kwargs: Any) -> Any:
        timeout = kwargs.get("timeout")
        loc, _ = await self._resolve_for_action(method, timeout=timeout)
        return await getattr(loc, method)(*args, **kwargs)

    async def click(self, **kwargs: Any) -> None:
        await self._run_action("click", **kwargs)

    async def dblclick(self, **kwargs: Any) -> None:
        await self._run_action("dblclick", **kwargs)

    async def fill(self, value: str, **kwargs: Any) -> None:
        await self._run_action("fill", value, **kwargs)

    async def type(self, text: str, **kwargs: Any) -> None:
        await self._run_action("type", text, **kwargs)

    async def press(self, key: str, **kwargs: Any) -> None:
        await self._run_action("press", key, **kwargs)

    async def check(self, **kwargs: Any) -> None:
        await self._run_action("check", **kwargs)

    async def uncheck(self, **kwargs: Any) -> None:
        await self._run_action("uncheck", **kwargs)

    async def select_option(self, *args: Any, **kwargs: Any) -> Any:
        return await self._run_action("select_option", *args, **kwargs)

    async def hover(self, **kwargs: Any) -> None:
        await self._run_action("hover", **kwargs)

    async def focus(self, **kwargs: Any) -> None:
        await self._run_action("focus", **kwargs)

    async def clear(self, **kwargs: Any) -> None:
        await self._run_action("clear", **kwargs)

    async def inner_text(self, **kwargs: Any) -> str:
        return str(await self._run_action("inner_text", **kwargs))

    async def text_content(self, **kwargs: Any) -> str | None:
        return await self._run_action("text_content", **kwargs)

    async def input_value(self, **kwargs: Any) -> str:
        return str(await self._run_action("input_value", **kwargs))

    async def get_attribute(self, name: str, **kwargs: Any) -> str | None:
        return await self._run_action("get_attribute", name, **kwargs)

    async def wait_for(self, **kwargs: Any) -> None:
        await self._run_action("wait_for", **kwargs)

    async def count(self) -> int:
        if not self._engine.config.heal_absence_queries:
            return int(await self.raw.count())
        loc, _ = await self._resolve_for_action("count")
        return int(await loc.count())

    async def is_visible(self, **kwargs: Any) -> bool:
        if not self._engine.config.heal_absence_queries:
            return bool(await self.raw.is_visible(**kwargs))
        loc, _ = await self._resolve_for_action("is_visible")
        return bool(await loc.is_visible(**kwargs))

    async def is_hidden(self, **kwargs: Any) -> bool:
        if not self._engine.config.heal_absence_queries:
            return bool(await self.raw.is_hidden(**kwargs))
        loc, _ = await self._resolve_for_action("is_hidden")
        return bool(await loc.is_hidden(**kwargs))


class AsyncHealablePage:
    """Asynchronous self-healing wrapper around a playwright.async_api Page."""

    def __init__(
        self,
        page: Any,
        *,
        config: HealingConfig | dict[str, Any] | None = None,
        store: SnapshotStore | None = None,
        test_file: str = "",
        test_name: str = "",
        event_sink: list[HealingEvent] | None = None,
    ) -> None:
        self.page = page
        self.config = create_config(config)
        self.store = store or SnapshotStore(
            db_path=self.config.db_path,
            storage=self.config.storage,
            healing_log_limit=self.config.healing_log_limit,
        )
        self.engine = AsyncHealingEngine(
            store=self.store,
            config=self.config,
            test_file=test_file,
            test_name=test_name,
            event_sink=event_sink,
        )

    async def goto(self, url: str, **kwargs: Any) -> Any:
        return await self.page.goto(url, **kwargs)

    def locator(self, selector: str, **kwargs: Any) -> AsyncHealableLocator:
        return AsyncHealableLocator(self.page, self.engine, selector, lambda s: s.locator(selector, **kwargs))

    def get_by_role(self, role: str, **kwargs: Any) -> AsyncHealableLocator:
        key = build_role_selector(role, kwargs.get("name"), bool(kwargs.get("exact", False)))
        return AsyncHealableLocator(self.page, self.engine, key, lambda s: s.get_by_role(role, **kwargs))

    def get_by_text(self, text: str, **kwargs: Any) -> AsyncHealableLocator:
        key = build_text_selector(text, bool(kwargs.get("exact", False)))
        return AsyncHealableLocator(self.page, self.engine, key, lambda s: s.get_by_text(text, **kwargs))

    def get_by_label(self, text: str, **kwargs: Any) -> AsyncHealableLocator:
        key = build_label_selector(text, bool(kwargs.get("exact", False)))
        return AsyncHealableLocator(self.page, self.engine, key, lambda s: s.get_by_label(text, **kwargs))

    def get_by_placeholder(self, text: str, **kwargs: Any) -> AsyncHealableLocator:
        key = build_placeholder_selector(text, bool(kwargs.get("exact", False)))
        return AsyncHealableLocator(self.page, self.engine, key, lambda s: s.get_by_placeholder(text, **kwargs))

    def get_by_test_id(self, test_id: str) -> AsyncHealableLocator:
        key = f'[data-testid="{test_id}"]'
        return AsyncHealableLocator(self.page, self.engine, key, lambda s: s.get_by_test_id(test_id))


class AsyncBasePage:
    """Reusable Page Object Model base class wrapping AsyncHealablePage (async)."""

    def __init__(self, healable_page: AsyncHealablePage) -> None:
        self.healable_page = healable_page
        self.page = healable_page.page
