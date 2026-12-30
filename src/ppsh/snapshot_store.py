"""Snapshot and healing-log persistence (SQLite default with JSON fallback)."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ppsh.config import StorageBackend
from ppsh.types import ElementSnapshot, HealingEvent


def normalize_test_file(test_file: str) -> str:
    """Normalize paths to portable forward-slash form."""
    text = str(test_file or "").replace("\\", "/")
    if text.startswith("./"):
        text = text[2:]
    return text


class SnapshotStore:
    """Persists element snapshots and healing audit logs in SQLite or JSON."""

    def __init__(
        self,
        db_path: str = ".healing-data/snapshots.db",
        storage: StorageBackend = "auto",
        healing_log_limit: int = 5000,
    ) -> None:
        self.db_path = Path(db_path)
        self.storage = storage
        self.healing_log_limit = max(1, int(healing_log_limit))
        self._lock = threading.RLock()
        self._backend: str = "sqlite"
        self._conn: sqlite3.Connection | None = None
        self._json_path: Path = self.db_path.with_suffix(".json")
        self._json_data: dict[str, Any] = {"snapshots": {}, "healing_log": []}
        self._init_backend()

    @property
    def backend_name(self) -> str:
        return self._backend

    @staticmethod
    def make_key(test_file: str, test_name: str, original_selector: str) -> str:
        return f"{normalize_test_file(test_file)}::{test_name}::{original_selector}"

    def _init_backend(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        if self.storage == "json":
            self._init_json()
            return
        try:
            self._init_sqlite()
        except sqlite3.Error:
            if self.storage == "sqlite":
                raise
            self._init_json()

    def _init_sqlite(self) -> None:
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._conn:
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    snapshot_key TEXT UNIQUE NOT NULL,
                    test_file TEXT NOT NULL,
                    test_name TEXT NOT NULL,
                    original_selector TEXT NOT NULL,
                    tag_name TEXT NOT NULL,
                    text_content TEXT NOT NULL,
                    attributes TEXT NOT NULL,
                    dom_context TEXT NOT NULL,
                    bounding_box TEXT,
                    aria_role TEXT,
                    aria_label TEXT,
                    captured_at TEXT NOT NULL,
                    resolved_selector TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS healing_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    test_file TEXT NOT NULL,
                    test_name TEXT NOT NULL,
                    original_selector TEXT NOT NULL,
                    healed_selector TEXT,
                    healed INTEGER NOT NULL,
                    confidence REAL NOT NULL,
                    needs_review INTEGER NOT NULL,
                    explanation TEXT NOT NULL,
                    timestamp TEXT NOT NULL
                )
                """
            )
        self._backend = "sqlite"

    def _init_json(self) -> None:
        self._backend = "json"
        if self._json_path.exists():
            try:
                raw = json.loads(self._json_path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    self._json_data = {
                        "snapshots": dict(raw.get("snapshots", {})),
                        "healing_log": list(raw.get("healing_log", [])),
                    }
            except (json.JSONDecodeError, OSError):
                self._json_data = {"snapshots": {}, "healing_log": []}

    def _flush_json(self) -> None:
        self._json_path.parent.mkdir(parents=True, exist_ok=True)
        self._json_path.write_text(json.dumps(self._json_data, indent=2), encoding="utf-8")

    def upsert_snapshot(self, snapshot: ElementSnapshot) -> None:
        with self._lock:
            if self._backend == "sqlite" and self._conn is not None:
                with self._conn:
                    self._conn.execute(
                        """
                        INSERT INTO snapshots (
                            snapshot_key, test_file, test_name, original_selector,
                            tag_name, text_content, attributes, dom_context,
                            bounding_box, aria_role, aria_label, captured_at, resolved_selector
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(snapshot_key) DO UPDATE SET
                            tag_name=excluded.tag_name,
                            text_content=excluded.text_content,
                            attributes=excluded.attributes,
                            dom_context=excluded.dom_context,
                            bounding_box=excluded.bounding_box,
                            aria_role=excluded.aria_role,
                            aria_label=excluded.aria_label,
                            captured_at=excluded.captured_at,
                            resolved_selector=excluded.resolved_selector
                        """,
                        (
                            snapshot.snapshot_key,
                            normalize_test_file(snapshot.test_file),
                            snapshot.test_name,
                            snapshot.original_selector,
                            snapshot.tag_name,
                            snapshot.text_content,
                            snapshot.attributes,
                            snapshot.dom_context,
                            snapshot.bounding_box,
                            snapshot.aria_role,
                            snapshot.aria_label,
                            snapshot.captured_at,
                            snapshot.resolved_selector,
                        ),
                    )
            else:
                self._json_data["snapshots"][snapshot.snapshot_key] = {
                    "snapshot_key": snapshot.snapshot_key,
                    "test_file": normalize_test_file(snapshot.test_file),
                    "test_name": snapshot.test_name,
                    "original_selector": snapshot.original_selector,
                    "tag_name": snapshot.tag_name,
                    "text_content": snapshot.text_content,
                    "attributes": snapshot.attributes,
                    "dom_context": snapshot.dom_context,
                    "bounding_box": snapshot.bounding_box,
                    "aria_role": snapshot.aria_role,
                    "aria_label": snapshot.aria_label,
                    "captured_at": snapshot.captured_at,
                    "resolved_selector": snapshot.resolved_selector,
                }
                self._flush_json()

    def get_snapshot(self, test_file: str, test_name: str, original_selector: str) -> ElementSnapshot | None:
        key = self.make_key(test_file, test_name, original_selector)
        with self._lock:
            if self._backend == "sqlite" and self._conn is not None:
                row = self._conn.execute(
                    "SELECT * FROM snapshots WHERE snapshot_key = ?", (key,)
                ).fetchone()
                if row is None:
                    return None
                return ElementSnapshot(
                    id=row["id"],
                    snapshot_key=row["snapshot_key"],
                    test_file=row["test_file"],
                    test_name=row["test_name"],
                    original_selector=row["original_selector"],
                    tag_name=row["tag_name"],
                    text_content=row["text_content"],
                    attributes=row["attributes"],
                    dom_context=row["dom_context"],
                    bounding_box=row["bounding_box"],
                    aria_role=row["aria_role"],
                    aria_label=row["aria_label"],
                    captured_at=row["captured_at"],
                    resolved_selector=row["resolved_selector"],
                )
            data = self._json_data["snapshots"].get(key)
            if not data:
                return None
            return ElementSnapshot(**data)

    def log_healing_event(self, event: HealingEvent) -> None:
        with self._lock:
            if self._backend == "sqlite" and self._conn is not None:
                with self._conn:
                    self._conn.execute(
                        """
                        INSERT INTO healing_log (
                            test_file, test_name, original_selector, healed_selector,
                            healed, confidence, needs_review, explanation, timestamp
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            normalize_test_file(event.test_file),
                            event.test_name,
                            event.original_selector,
                            event.healed_selector,
                            1 if event.healed else 0,
                            float(event.confidence),
                            1 if event.needs_review else 0,
                            event.explanation,
                            event.timestamp or datetime.now(timezone.utc).isoformat(),
                        ),
                    )
                    self._conn.execute(
                        """
                        DELETE FROM healing_log
                        WHERE id NOT IN (
                            SELECT id FROM healing_log ORDER BY id DESC LIMIT ?
                        )
                        """,
                        (self.healing_log_limit,),
                    )
            else:
                self._json_data["healing_log"].append(event.to_dict())
                if len(self._json_data["healing_log"]) > self.healing_log_limit:
                    self._json_data["healing_log"] = self._json_data["healing_log"][-self.healing_log_limit :]
                self._flush_json()

    def get_healing_log(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock:
            if self._backend == "sqlite" and self._conn is not None:
                rows = self._conn.execute(
                    "SELECT * FROM healing_log ORDER BY id DESC LIMIT ?", (limit,)
                ).fetchall()
                return [dict(r) for r in rows]
            return list(reversed(self._json_data["healing_log"][-limit:]))

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                self._conn.close()
                self._conn = None
