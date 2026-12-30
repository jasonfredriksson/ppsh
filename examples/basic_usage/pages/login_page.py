"""Example Page Object extending PPSH BasePage."""

from __future__ import annotations

from typing import Any

from ppsh import BasePage


class LoginPage(BasePage):
    @property
    def email_input(self) -> Any:
        return self.healable_page.get_by_label("Email")

    @property
    def password_input(self) -> Any:
        return self.healable_page.get_by_label("Password")

    @property
    def submit_button(self) -> Any:
        return self.healable_page.get_by_role("button", name="Sign in")

    @property
    def welcome_banner(self) -> Any:
        return self.page.get_by_role("status")

    def navigate(self, base_url: str) -> None:
        self.healable_page.goto(f"{base_url}/login")

    def login(self, email: str, password: str) -> None:
        self.email_input.fill(email)
        self.password_input.fill(password)
        self.submit_button.click()
