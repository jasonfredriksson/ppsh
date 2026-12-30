# Strict CI Review (`maxUnreviewedHeals` & `approved-heals.json`)

PPSH lets your tests recover automatically during local development while preventing silent locator drift in CI.

## Enabling Strict CI

Pass `--ppsh-max-unreviewed-heals=0` in CI:

```bash
pytest --ppsh-max-unreviewed-heals=0 --ppsh-approved-heals=.healing-data/approved-heals.json
```

If any applied heal is not listed in `.healing-data/approved-heals.json`, pytest exits with a non-zero status and lists every unreviewed heal alongside the HTML report path.

## Approving Heals

Review `.healing-data/reports/healing-report.html`, update your page objects (or accept the heal temporarily), and run:

```bash
ppsh-approve --dry-run
ppsh-approve
ppsh-approve --list
```
