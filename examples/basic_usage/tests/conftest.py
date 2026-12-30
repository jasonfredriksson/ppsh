"""Example pytest fixture wiring LoginPage to PPSH's healable_page."""

import pytest
from ppsh import HealablePage
from examples.basic_usage.pages.login_page import LoginPage


@pytest.fixture
def login_page(healable_page: HealablePage) -> LoginPage:
    return LoginPage(healable_page)
