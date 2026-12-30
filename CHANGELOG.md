# Changelog

All notable changes to **PPSH (`pytest-playwright-self-healing`)** will be documented in this file.

## [1.0.0] - 2026-12-30

### Fixed
- The basic usage example now serves its own bundled login page and sets `base_url` when `--base-url` is not given, so the documented `pytest examples/basic_usage/tests` command passes.

### Added
- Initial Python port of [PSH (`playwright-self-healing`)](https://github.com/jasonfredriksson/playwright-self-healing) v1.3.0.
- Six-dimension deterministic DOM similarity scoring engine (`textContent`, `tagName`, `attributes`, `structure`, `visualPosition`, `ariaRole`) with semantic tag groups, hash-class filtering, and ambiguity margin checks.
- Sync (`HealablePage`, `HealableLocator`, `BasePage`) and Async (`AsyncHealablePage`, `AsyncHealableLocator`, `AsyncBasePage`) APIs.
- `pytest11` plugin (`ppsh`) providing `healable_page`, `make_async_healable_page`, `ppsh_config`, `ppsh_store`, and `ppsh_reporter` fixtures plus CLI options.
- SQLite snapshot store (stdlib `sqlite3`) with automatic JSON file fallback and `healing_log` pruning.
- Secret & PII redaction before snapshot persistence and word/camelCase-boundary `no_heal_patterns` guard.
- HTML and JSON healing reports (`.healing-data/reports/healing-report.html` and `.json`) with 6-dimension score breakdown bars and suggested Python page-object patch diffs.
- Strict CI review mode (`approved-heals.json` + `maxUnreviewedHeals` / `--ppsh-max-unreviewed-heals`) and `ppsh-approve` / `self-healing-approve` CLI.
