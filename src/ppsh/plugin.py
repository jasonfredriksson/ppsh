"""pytest11 plugin for PPSH (pytest-playwright-self-healing)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterator

import pytest

from ppsh.config import HealingConfig, create_config
from ppsh.healable_page import AsyncHealablePage, HealablePage
from ppsh.reporter import SelfHealingReporter
from ppsh.snapshot_store import SnapshotStore
from ppsh.types import HealingEvent


def pytest_addoption(parser: pytest.Parser) -> None:
    group = parser.getgroup("ppsh", "PPSH self-healing Playwright locators")
    group.addoption("--ppsh-disabled", action="store_true", default=False, help="Disable PPSH self-healing.")
    group.addoption("--ppsh-confidence-threshold", type=float, default=None, help="Auto-heal confidence threshold (0-1).")
    group.addoption("--ppsh-review-floor", type=float, default=None, help="Minimum confidence to flag for review (0-1).")
    group.addoption("--ppsh-max-unreviewed-heals", type=int, default=None, help="Strict CI limit on unreviewed heals.")
    group.addoption("--ppsh-approved-heals", type=str, default=None, help="Path to approved-heals.json.")
    group.addoption("--ppsh-db-path", type=str, default=None, help="Path to snapshot DB.")
    group.addoption("--ppsh-report-dir", type=str, default=None, help="Directory for HTML/JSON healing reports.")
    group.addoption("--ppsh-storage", choices=["auto", "sqlite", "json"], default=None, help="Snapshot storage backend.")
    group.addoption("--ppsh-fail-on-review", action="store_true", default=False, help="Fail tests when a heal needs review.")
    group.addoption("--ppsh-verbose", action="store_true", default=False, help="Print verbose PPSH logs.")


def _config_from_pytest(pytestconfig: pytest.Config) -> HealingConfig:
    overrides: dict[str, Any] = {}
    if pytestconfig.getoption("--ppsh-disabled"):
        overrides["enabled"] = False
    if pytestconfig.getoption("--ppsh-confidence-threshold") is not None:
        overrides["confidence_threshold"] = pytestconfig.getoption("--ppsh-confidence-threshold")
    if pytestconfig.getoption("--ppsh-review-floor") is not None:
        overrides["review_floor_threshold"] = pytestconfig.getoption("--ppsh-review-floor")
    if pytestconfig.getoption("--ppsh-max-unreviewed-heals") is not None:
        overrides["max_unreviewed_heals"] = pytestconfig.getoption("--ppsh-max-unreviewed-heals")
    if pytestconfig.getoption("--ppsh-approved-heals"):
        overrides["approved_heals_path"] = pytestconfig.getoption("--ppsh-approved-heals")
    if pytestconfig.getoption("--ppsh-db-path"):
        overrides["db_path"] = pytestconfig.getoption("--ppsh-db-path")
    if pytestconfig.getoption("--ppsh-report-dir"):
        overrides["report_dir"] = pytestconfig.getoption("--ppsh-report-dir")
    if pytestconfig.getoption("--ppsh-storage"):
        overrides["storage"] = pytestconfig.getoption("--ppsh-storage")
    if pytestconfig.getoption("--ppsh-fail-on-review"):
        overrides["fail_on_review"] = True
    if pytestconfig.getoption("--ppsh-verbose"):
        overrides["verbose"] = True
    return create_config(overrides)


def pytest_configure(config: pytest.Config) -> None:
    ppsh_cfg = _config_from_pytest(config)
    reporter = SelfHealingReporter(
        output_dir=ppsh_cfg.report_dir,
        source_root=Path(str(config.rootpath)),
        max_unreviewed_heals=ppsh_cfg.max_unreviewed_heals,
        approved_heals_path=ppsh_cfg.approved_heals_path,
    )
    config._ppsh_config = ppsh_cfg  # type: ignore[attr-defined]
    config._ppsh_reporter = reporter  # type: ignore[attr-defined]
    config._ppsh_store = None  # type: ignore[attr-defined]


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo[Any]) -> Iterator[None]:
    outcome = yield
    report = outcome.get_result()
    if call.when == "call":
        reporter: SelfHealingReporter | None = getattr(item.config, "_ppsh_reporter", None)
        if reporter is not None:
            reporter.record_test(item.nodeid)
        events: list[HealingEvent] = getattr(item, "_ppsh_events", [])
        if events:
            for ev in events:
                report.user_properties.append(("self-healing", ev.to_dict()))


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    reporter: SelfHealingReporter | None = getattr(session.config, "_ppsh_reporter", None)
    store: SnapshotStore | None = getattr(session.config, "_ppsh_store", None)
    if store is not None:
        store.close()
    if reporter is None:
        return
    if not reporter.events and reporter.max_unreviewed_heals is None:
        return
    _, _, report, strict_res = reporter.write_reports()
    print(reporter.format_console_summary(report, strict_res))
    if strict_res is not None and strict_res.exceeded:
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


@pytest.fixture(scope="session")
def ppsh_config(pytestconfig: pytest.Config) -> HealingConfig:
    """Session-scoped PPSH configuration."""
    return getattr(pytestconfig, "_ppsh_config", create_config())


@pytest.fixture(scope="session")
def ppsh_store(pytestconfig: pytest.Config, ppsh_config: HealingConfig) -> SnapshotStore:
    """Session-scoped PPSH SnapshotStore."""
    store = SnapshotStore(
        db_path=ppsh_config.db_path,
        storage=ppsh_config.storage,
        healing_log_limit=ppsh_config.healing_log_limit,
    )
    pytestconfig._ppsh_store = store  # type: ignore[attr-defined]
    return store


@pytest.fixture(scope="session")
def ppsh_reporter(pytestconfig: pytest.Config) -> SelfHealingReporter:
    """Session-scoped PPSH SelfHealingReporter."""
    return getattr(pytestconfig, "_ppsh_reporter")


@pytest.fixture
def healable_page(
    page: Any,
    request: pytest.FixtureRequest,
    ppsh_config: HealingConfig,
    ppsh_store: SnapshotStore,
    ppsh_reporter: SelfHealingReporter,
) -> HealablePage:
    """Sync HealablePage fixture wrapping pytest-playwright's page fixture."""
    test_file = str(Path(str(request.path)).relative_to(Path(str(request.config.rootpath))))
    test_name = request.node.name
    test_events: list[HealingEvent] = []
    request.node._ppsh_events = test_events

    class _Sink(list):  # type: ignore[type-arg]
        def append(self, ev: HealingEvent) -> None:
            super().append(ev)
            ppsh_reporter.add_event(ev)

    sink = _Sink()
    request.node._ppsh_events = sink
    return HealablePage(
        page,
        config=ppsh_config,
        store=ppsh_store,
        test_file=test_file,
        test_name=test_name,
        event_sink=sink,
    )


@pytest.fixture
def make_async_healable_page(
    request: pytest.FixtureRequest,
    ppsh_config: HealingConfig,
    ppsh_store: SnapshotStore,
    ppsh_reporter: SelfHealingReporter,
) -> Any:
    """Factory fixture that wraps any playwright.async_api Page into an AsyncHealablePage."""
    test_file = str(Path(str(request.path)).relative_to(Path(str(request.config.rootpath))))
    test_name = request.node.name

    class _Sink(list):  # type: ignore[type-arg]
        def append(self, ev: HealingEvent) -> None:
            super().append(ev)
            ppsh_reporter.add_event(ev)

    sink = _Sink()
    request.node._ppsh_events = sink

    def _factory(async_page: Any, config_override: HealingConfig | dict[str, Any] | None = None) -> AsyncHealablePage:
        return AsyncHealablePage(
            async_page,
            config=config_override or ppsh_config,
            store=ppsh_store,
            test_file=test_file,
            test_name=test_name,
            event_sink=sink,
        )

    return _factory
