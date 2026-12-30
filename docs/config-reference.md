# PPSH Configuration Reference

This document provides a comprehensive reference for the configuration options available in PPSH (pytest-playwright-self-healing). These options are defined in the `HealingConfig` class and can be set either via the `pytest` CLI or in a configuration file.

## Configuration Fields

### `confidence_threshold`
- **Type:** float
- **Default:** 0.7
- **Description:** The minimum confidence level required for a healing action to be considered valid. This value ranges from 0 to 1.

### `review_floor_threshold`
- **Type:** float
- **Default:** 0.5
- **Description:** The minimum confidence level required for a healing action to be reviewed. This value ranges from 0 to 1.

### `max_heals_per_test`
- **Type:** int
- **Default:** 5
- **Description:** The maximum number of healing actions allowed per test.

### `max_heals_per_run`
- **Type:** int
- **Default:** 100
- **Description:** The maximum number of healing actions allowed per test run.

### `enabled`
- **Type:** bool
- **Default:** True
- **Description:** Whether PPSH is enabled or not.

### `db_path`
- **Type:** str
- **Default:** `~/.ppsh.db`
- **Description:** The path to the database file used by PPSH for storing healing data.

### `report_dir`
- **Type:** str
- **Default:** `./ppsh-reports`
- **Description:** The directory where PPSH will store its reports.

### `storage`
- **Type:** str
- **Default:** `~/.ppsh`
- **Description:** The directory where PPSH will store its internal storage files.

### `dom_context_depth`
- **Type:** int
- **Default:** 3
- **Description:** The depth of the DOM context used for healing. This determines how deep PPSH will search for elements in the DOM.

### `similarity_weights`
- **Type:** dict
- **Default:** 
  ```python
  {
    "semantic": 0.30,
    "structural": 0.10,
    "visual": 0.25,
    "spatial": 0.15,
    "temporal": 0.10,
    "accessibility": 0.10
  }
  ```
- **Description:** A dictionary of weights used to calculate the similarity between elements during healing. The keys represent the different dimensions of similarity, and the values represent the weight assigned to each dimension.

### `no_heal_patterns`
- **Type:** list
- **Default:** `[]`
- **Description:** A list of regex patterns that match elements that should not be healed.

### `timeout`
- **Type:** int
- **Default:** 30
- **Description:** The maximum time (in seconds) that PPSH will wait for a healing action to complete.

### `probe_timeout`
- **Type:** int
- **Default:** 10
- **Description:** The maximum time (in seconds) that PPSH will wait for a probe to complete.

### `heal_grace_timeout`
- **Type:** int
- **Default:** 5
- **Description:** The grace period (in seconds) that PPSH will wait before timing out a healing action.

### `fail_on_review`
- **Type:** bool
- **Default:** False
- **Description:** Whether PPSH should fail the test if a healing action requires review.

### `fast_heal`
- **Type:** bool
- **Default:** False
- **Description:** Whether PPSH should use fast healing mode, which may sacrifice some accuracy for speed.

### `heal_absence_queries`
- **Type:** bool
- **Default:** True
- **Description:** Whether PPSH should heal absence queries, which are queries that look for elements that are not present.

### `min_ambiguity_margin`
- **Type:** float
- **Default:** 0.1
- **Description:** The minimum ambiguity margin required for a healing action to be considered valid. This value ranges from 0 to 1.

### `max_candidates`
- **Type:** int
- **Default:** 10
- **Description:** The maximum number of candidate elements that PPSH will consider for healing.

### `redact_sensitive_data`
- **Type:** bool
- **Default:** True
- **Description:** Whether PPSH should redact sensitive data from healing logs.

### `healing_log_limit`
- **Type:** int
- **Default:** 1000
- **Description:** The maximum number of healing logs that PPSH will store.

### `max_unreviewed_heals`
- **Type:** int
- **Default:** 10
- **Description:** The maximum number of unreviewed healing actions that PPSH will allow.

### `approved_heals_path`
- **Type:** str
- **Default:** `~/.ppsh/approved_heals.json`
- **Description:** The path to the file that contains approved healing actions.

### `verbose`
- **Type:** bool
- **Default:** False
- **Description:** Whether PPSH should output verbose logging information.

## pytest CLI Flags

The following CLI flags are available for configuring PPSH:

- `--ppsh-disabled`: Disable PPSH.
- `--ppsh-confidence-threshold`: Set the confidence threshold for healing actions.
- `--ppsh-review-floor`: Set the review floor threshold for healing actions.
- `--ppsh-max-unreviewed-heals`: Set the maximum number of unreviewed healing actions.
- `--ppsh-approved-heals`: Set the path to the approved heals file.
- `--ppsh-db-path`: Set the path to the PPSH database file.
- `--ppsh-report-dir`: Set the directory where PPSH reports will be stored.
- `--ppsh-storage`: Set the directory where PPSH will store its internal storage files.
- `--ppsh-fail-on-review`: Fail the test if a healing action requires review.
- `--ppsh-verbose`: Enable verbose logging for PPSH.

Both `snake_case` and `camelCase` configuration keys are accepted.
