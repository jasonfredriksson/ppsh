"""End-to-end tests proving PPSH heals broken locators and NEVER heals assertions.

All locators live in tests/e2e/pages/login_page.py.
All assertions live here in the test functions.
"""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor

import pytest
from playwright.async_api import async_playwright, expect as async_expect
from playwright.sync_api import expect

from tests.e2e.pages.login_page import AsyncLoginPage, LoginPage


def test_baseline_login_captures_snapshots_without_healing(
    login_page: LoginPage, demo_server_url: str
) -> None:
    login_page.navigate(f"{demo_server_url}/login_v1.html")
    login_page.login("jason@example.com", "demo-pass-123")
    expect(login_page.welcome_banner).to_contain_text("Welcome back, jason@example.com")
    assert len(login_page.healable_page.engine.event_sink) == 0


def test_broken_locator_heals_after_ui_refactor(
    login_page: LoginPage, demo_server_url: str
) -> None:
    # Step 1: Passing baseline run captures snapshots on v1 (#login-submit)
    login_page.navigate(f"{demo_server_url}/login_v1.html")
    login_page.login("jason@example.com", "demo-pass-123")
    expect(login_page.welcome_banner).to_contain_text("Welcome back, jason@example.com")

    # Step 2: UI refactors #login-submit -> #sign-in-cta on v2; PPSH heals automatically
    login_page.navigate(f"{demo_server_url}/login_v2.html")
    login_page.login("jason@example.com", "demo-pass-123")
    expect(login_page.welcome_banner).to_contain_text("Welcome back, jason@example.com")

    events = login_page.healable_page.engine.event_sink
    assert len(events) == 1
    assert events[0].healed is True
    assert events[0].original_selector == "#login-submit"
    assert events[0].healed_selector == "#sign-in-cta"
    assert events[0].confidence >= 0.75


def test_assertion_failure_is_never_healed(
    login_page: LoginPage, demo_server_url: str
) -> None:
    # Real application bug: welcome banner shows an error message instead of Welcome back.
    # Assertions use raw self.page and must NEVER be masked or healed.
    login_page.navigate(f"{demo_server_url}/login_bug.html")
    login_page.login("jason@example.com", "demo-pass-123")

    with pytest.raises(AssertionError):
        expect(login_page.welcome_banner).to_contain_text("Welcome back", timeout=1500)

    assert len(login_page.healable_page.engine.event_sink) == 0


def test_async_broken_locator_heals(
    make_async_healable_page, demo_server_url: str
) -> None:
    """Run AsyncHealablePage + AsyncBasePage end-to-end on its own event loop."""

    async def _run() -> list:
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page()
            try:
                async_hp = make_async_healable_page(page)
                login_page = AsyncLoginPage(async_hp)

                await login_page.navigate(f"{demo_server_url}/login_v1.html")
                await login_page.login("async@example.com", "demo-pass-123")
                await async_expect(login_page.welcome_banner).to_contain_text("Welcome back, async@example.com")

                await login_page.navigate(f"{demo_server_url}/login_v2.html")
                await login_page.login("async@example.com", "demo-pass-123")
                await async_expect(login_page.welcome_banner).to_contain_text("Welcome back, async@example.com")
                return list(async_hp.engine.event_sink)
            finally:
                await browser.close()

    with ThreadPoolExecutor(max_workers=1) as pool:
        events = pool.submit(asyncio.run, _run()).result()

    assert len(events) == 1
    assert events[0].healed is True
    assert events[0].original_selector == "#login-submit"
    assert events[0].healed_selector == "#sign-in-cta"
