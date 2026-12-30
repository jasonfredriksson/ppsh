"""Example test file — zero inline locators, assertions only in tests."""

from playwright.sync_api import expect


def test_user_can_sign_in(login_page, base_url: str) -> None:
    login_page.navigate(base_url)
    login_page.login("qa@example.com", "secret-pass")
    expect(login_page.welcome_banner).to_contain_text("Welcome back")
