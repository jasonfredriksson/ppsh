# Getting Started with PPSH

PPSH (`pytest-playwright-self-healing`) plugs directly into `pytest-playwright`.

## Installation

```bash
pip install pytest-playwright-self-healing
playwright install chromium
```

## Page Object Model Setup

1. Extend `BasePage` (sync) or `AsyncBasePage` (async).
2. Declare interactive locators on `self.healable_page`.
3. Declare assertion locators on raw `self.page` so assertions are never healed.
4. Keep all `expect(...)` assertions in your test functions.

## Running Tests

```bash
pytest --ppsh-verbose
```

After any run with healing events, open `.healing-data/reports/healing-report.html` to inspect the 6-dimension score breakdown and suggested page-object diffs.
