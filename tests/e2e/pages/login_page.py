"""Page Objects for the PPSH demo login app (sync and async).

Strict Page Object Model:
- ALL locators live here, never in test files.
- Interactive locators use self.healable_page (self-healing).
- Assertion locators use raw self.page (never healed).
- NO assertions live in page objects; assertions belong in test files.
"""

from __future__ import annotations

from typing import Any

from ppsh import AsyncBasePage, BasePage


class LoginPage(BasePage):
    """Synchronous Page Object for the demo login page."""

    @property
    def email_input(self) -> Any:
        return self.healable_page.get_by_label("Email")

    @property
    def password_input(self) -> Any:
        return self.healable_page.get_by_label("Password")

    @property
    def submit_button(self) -> Any:
        return self.healable_page.locator("#login-submit")

    @property
    def welcome_banner(self) -> Any:
        """Read-only raw Playwright locator for assertions (never healed)."""
        return self.page.get_by_role("status")

    def navigate(self, url: str) -> None:
        self.healable_page.goto(url)

    def login(self, email: str, password: str) -> None:
        self.email_input.fill(email)
        self.password_input.fill(password)
        self.submit_button.click()


class AsyncLoginPage(AsyncBasePage):
    """Asynchronous Page Object for the demo login page."""

    @property
    def email_input(self) -> Any:
        return self.healable_page.get_by_label("Email")

    @property
    def password_input(self) -> Any:
        return self.healable_page.get_by_label("Password")

    @property
    def submit_button(self) -> Any:
        return self.healable_page.locator("#login-submit")

    @property
    def welcome_banner(self) -> Any:
        """Read-only raw Playwright locator for assertions (never healed)."""
        return self.page.get_by_role("status")

    async def navigate(self, url: str) -> None:
        await self.healable_page.goto(url)

    async def login(self, email: str, password: str) -> None:
        await self.email_input.fill(email)
        await self.password_input.fill(password)
        await self.submit_button.click()
