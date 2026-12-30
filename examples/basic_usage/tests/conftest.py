"""Example pytest fixture wiring LoginPage to PPSH's healable_page."""

from __future__ import annotations

import functools
import http.server
import threading
from pathlib import Path
from typing import Iterator

import pytest
from ppsh import HealablePage
from examples.basic_usage.pages.login_page import LoginPage


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path: str) -> str:
        # The example page object opens /login, like a real app route.
        if path.split("?")[0].rstrip("/") == "/login":
            path = "/login.html"
        return super().translate_path(path)
    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


@pytest.fixture(scope="session")
def base_url(base_url: str | None) -> Iterator[str]:
    """Use --base-url when given; otherwise serve the bundled example app locally.

    Without this, the documented command `pytest examples/basic_usage/tests`
    navigates to "None/login" because pytest-playwright leaves base_url unset.
    """
    if base_url:
        yield base_url
        return
    app_dir = Path(__file__).parent.parent / "app"
    handler = functools.partial(_QuietHandler, directory=str(app_dir))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture
def login_page(healable_page: HealablePage) -> LoginPage:
    return LoginPage(healable_page)
