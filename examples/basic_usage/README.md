# Basic Usage Example (PPSH)

This example shows the recommended Page Object Model structure with PPSH (`pytest-playwright-self-healing`):

- All locators live inside `pages/login_page.py` (extending `BasePage`).
- Interactive action locators use `self.healable_page`.
- Assertion locators use raw `self.page` and are never healed.
- All `expect(...)` assertions live in `tests/test_login.py`.

Run with:

```bash
pytest examples/basic_usage/tests
```

The example serves its bundled `app/login.html` on a local port and maps `/login` to it, so no `--base-url` is needed. Pass `--base-url` to run it against another site.
