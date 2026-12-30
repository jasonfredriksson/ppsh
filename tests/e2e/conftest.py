"""Local static server and Page Object fixtures for PPSH e2e tests."""

from __future__ import annotations

import functools
import http.server
import threading
from pathlib import Path
from typing import Iterator

import pytest

from ppsh import HealablePage
from tests.e2e.pages.login_page import LoginPage


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


@pytest.fixture(scope="session")
def demo_server_url() -> Iterator[str]:
    """Serve tests/e2e/app on a local ephemeral port."""
    app_dir = Path(__file__).parent / "app"
    handler = functools.partial(_QuietHandler, directory=str(app_dir))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture
def login_page(healable_page: HealablePage) -> LoginPage:
    """Page Object fixture wrapping PPSH's healable_page."""
    return LoginPage(healable_page)
