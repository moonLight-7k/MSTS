from __future__ import annotations

import csv
import json
import logging
import sqlite3
import time
from pathlib import Path
from typing import Any

from rich.logging import RichHandler


def setup_logging(level: str = "INFO", log_dir: str = "data/logs") -> logging.Logger:
    log_dir_path = Path(log_dir)
    log_dir_path.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("msts")
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.handlers.clear()

    console_handler = RichHandler(rich_tracebacks=True, markup=True)
    console_handler.setLevel(logging.DEBUG)
    logger.addHandler(console_handler)

    return logger


class DataLogger:
    def __init__(
        self,
        log_dir: str = "data/logs",
        sqlite_enabled: bool = True,
        csv_enabled: bool = True,
    ) -> None:
        self._log_dir = Path(log_dir)
        self._log_dir.mkdir(parents=True, exist_ok=True)
        self._sqlite_enabled = sqlite_enabled
        self._csv_enabled = csv_enabled
        self._db: sqlite3.Connection | None = None
        self._csv_file: Any | None = None
        self._csv_writer: csv.writer | None = None

    def initialize(self) -> None:
        if self._sqlite_enabled:
            db_path = self._log_dir / "msts.db"
            self._db = sqlite3.connect(str(db_path))
            self._create_tables()

        if self._csv_enabled:
            csv_path = self._log_dir / "decisions.csv"
            write_header = not csv_path.exists() or csv_path.stat().st_size == 0
            self._csv_file = open(csv_path, "a", newline="")
            self._csv_writer = csv.writer(self._csv_file)
            if write_header:
                self._csv_writer.writerow([
                    "timestamp", "active_phase", "green_road",
                    "green_duration_s", "scores_json", "fallback",
                    "scene_description",
                ])

    def log_decision(self, decision: Any) -> None:
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        scores_json = json.dumps(decision.scores) if hasattr(decision, "scores") else "{}"
        scene_desc = getattr(decision, "scene_description", "")

        if self._db is not None:
            self._db.execute(
                "INSERT INTO decisions VALUES (?, ?, ?, ?, ?, ?, ?)",
                [
                    ts,
                    decision.active_phase,
                    decision.green_road,
                    decision.green_duration_s,
                    scores_json,
                    decision.fallback,
                    scene_desc,
                ],
            )
            self._db.commit()

        if self._csv_writer is not None:
            self._csv_writer.writerow([
                ts,
                decision.active_phase,
                decision.green_road,
                decision.green_duration_s,
                scores_json,
                decision.fallback,
                scene_desc,
            ])

    def log_cycle(
        self,
        vehicle_count: int,
        detections_count: int,
        confidence: float,
        decision_phase: str,
        inference_ms: float,
    ) -> None:
        if self._db is not None:
            self._db.execute(
                "INSERT INTO cycles VALUES (?, ?, ?, ?, ?, ?)",
                [
                    time.strftime("%Y-%m-%d %H:%M:%S"),
                    vehicle_count,
                    detections_count,
                    confidence,
                    decision_phase,
                    inference_ms,
                ],
            )
            self._db.commit()

    def log_error(self, module: str, error: str) -> None:
        if self._db is not None:
            self._db.execute(
                "INSERT INTO errors VALUES (?, ?, ?)",
                [time.strftime("%Y-%m-%d %H:%M:%S"), module, error],
            )
            self._db.commit()

    def _create_tables(self) -> None:
        if self._db is None:
            return

        self._db.executescript("""
            CREATE TABLE IF NOT EXISTS decisions (
                timestamp TEXT,
                active_phase TEXT,
                green_road TEXT,
                green_duration_s REAL,
                scores_json TEXT,
                fallback INTEGER,
                scene_description TEXT
            );
            CREATE TABLE IF NOT EXISTS cycles (
                timestamp TEXT,
                vehicle_count INTEGER,
                detections_count INTEGER,
                confidence REAL,
                decision_phase TEXT,
                inference_ms REAL
            );
            CREATE TABLE IF NOT EXISTS errors (
                timestamp TEXT,
                module TEXT,
                error TEXT
            );
        """)
        self._migrate_tables()
        self._db.commit()

    def _migrate_tables(self) -> None:
        if self._db is None:
            return
        cols = [row[1] for row in self._db.execute("PRAGMA table_info(decisions)").fetchall()]
        if "scene_description" not in cols:
            self._db.execute("ALTER TABLE decisions ADD COLUMN scene_description TEXT")

    def shutdown(self) -> None:
        if self._db is not None:
            self._db.close()
        if self._csv_file is not None:
            self._csv_file.close()
