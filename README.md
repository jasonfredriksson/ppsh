# PPSH (`pytest-playwright-self-healing`)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![PSH (TypeScript/JS)](https://img.shields.io/badge/TypeScript%20sibling-PSH-purple.svg)](https://github.com/jasonfredriksson/playwright-self-healing)

**PPSH is the Python port of [PSH (`playwright-self-healing`)](https://github.com/jasonfredriksson/playwright-self-healing).** It ships as a `pytest-playwright` plugin with both **sync** and **async** APIs, recovering from broken selectors using deterministic 6-dimension DOM similarity scoring while ensuring real bugs are never masked.

> **Runs on any laptop · no GPU, model, or subscription needed.** Healing is fully automatic and deterministic: PPSH scores candidate elements locally in your pytest process using fixed similarity rules. No LLM API keys, no GPU, no cloud lock-in, works offline and in CI, and every heal is explainable from its 6-dimension score breakdown.

*(Published on PyPI as `pytest-playwright-self-healing` because `playwright-self-healing` is already taken by an unrelated AI-based package.)*

---

## Design Philosophy

| Principle | How PPSH works |
|---|---|
| **Heal locators, never assertions** | Only interactive element-finding heals. `expect()` assertions use raw `self.page` and always surface real bugs. |
| **6-dimension deterministic scoring** | Compares text (30%), attributes (25%), DOM structure (15%), tag group (10%), visual position (10%), and ARIA (10%). |
| **Confidence tiers** | High (`>= 0.75`): auto-heal. Medium (`0.50–0.75`): flag for review. Low (`< 0.50`) or ambiguous: fail normally. |
| **Strict CI review** | Enforce `--ppsh-max-unreviewed-heals=0` with `approved-heals.json` and approve accepted heals via `ppsh-approve`. |
| **Page Object Model first** | Extend `BasePage` / `AsyncBasePage`; keep all locators in page objects and all assertions in tests. |
| **Runs on any laptop** | Zero AI model or subscription required; uses Python stdlib SQLite with JSON fallback. |

---

## Quick Start

### 1. Install

```bash
pip install pytest-playwright-self-healing
playwright install chromium
```

### 2. Write a Page Object (locators live here, never in tests)

```python
# pages/login_page.py
from ppsh import BasePage

class LoginPage(BasePage):
    @property
    def email_input(self):
        return self.healable_page.get_by_label("Email")

    @property
    def password_input(self):
        return self.healable_page.get_by_label("Password")

    @property
    def submit_button(self):
        return self.healable_page.get_by_role("button", name="Sign in")

    @property
    def welcome_banner(self):
        # Raw Playwright page — assertions are NEVER healed
        return self.page.get_by_role("status")

    def navigate(self, url: str) -> None:
        self.healable_page.goto(url)

    def login(self, email: str, password: str) -> None:
        self.email_input.fill(email)
        self.password_input.fill(password)
        self.submit_button.click()
```

### 3. Register a fixture and write clean tests

```python
# tests/conftest.py
import pytest
from ppsh import HealablePage
from pages.login_page import LoginPage

@pytest.fixture
def login_page(healable_page: HealablePage) -> LoginPage:
    return LoginPage(healable_page)
```

```python
# tests/test_login.py
from playwright.sync_api import expect

def test_user_can_sign_in(login_page, base_url: str) -> None:
    login_page.navigate(base_url)
    login_page.login("qa@example.com", "secret-pass")
    expect(login_page.welcome_banner).to_contain_text("Welcome back")
```

### Async API

Use `AsyncBasePage` and the `make_async_healable_page` fixture (or `AsyncHealablePage(page)`) with `playwright.async_api`.

---

## Reports & Strict CI

PPSH writes both **HTML** (`.healing-data/reports/healing-report.html`) and **JSON** (`.healing-data/reports/healing-report.json`) reports with 6-dimension score bars and suggested Python page-object patch diffs.

```bash
# Fail CI if any unreviewed heal occurs
pytest --ppsh-max-unreviewed-heals=0

# Preview and approve reviewed heals into .healing-data/approved-heals.json
ppsh-approve --dry-run
ppsh-approve
ppsh-approve --list
```

---

## Documentation

- [Getting Started](docs/getting-started.md)
- [Configuration Reference](docs/config-reference.md)
- [Strict CI Review](docs/strict-ci.md)
- [Architecture](docs/architecture.md)
- [Basic Usage Example](examples/basic_usage/README.md)
- [Changelog](CHANGELOG.md)

## Sibling Project

Looking for TypeScript / JavaScript? Use **[PSH (`playwright-self-healing`)](https://github.com/jasonfredriksson/playwright-self-healing)** on npm.

## License

MIT — see [LICENSE](LICENSE).
