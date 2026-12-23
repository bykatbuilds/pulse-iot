"""Lưu trữ lịch sử sự cố bất thường vào SQLite cục bộ (chống SQL Injection & chống ghi trùng)."""

import json
from pathlib import Path
import sqlite3

from pulse_iot.models import DetectionResult, SensorReading


class IncidentStore:
    """Quản lý bảng `incidents` trong SQLite."""

    def __init__(self, db_path: str | Path = "pulse_incidents.db") -> None:
        self.db_path = Path(db_path)
        self._active_episode_key: str | None = None
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS incidents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp_ms INTEGER NOT NULL,
                    tick INTEGER NOT NULL,
                    node_id TEXT NOT NULL,
                    fault_mode TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    max_z_score REAL NOT NULL,
                    triggered_channels TEXT NOT NULL,
                    temperature_c REAL NOT NULL,
                    vibration_rms_g REAL NOT NULL,
                    current_a REAL NOT NULL,
                    voltage_v REAL NOT NULL,
                    summary_vi TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def notify_mode_change(self, new_mode: str) -> None:
        if new_mode == "normal":
            self._active_episode_key = None

    def record_if_needed(self, reading: SensorReading, detection: DetectionResult) -> bool:
        """Chỉ ghi 1 bản ghi cho mỗi đợt sự cố mới (tránh spam hàng nghìn dòng giống nhau)."""
        if detection.status == "NORMAL" or reading.fault_mode == "normal":
            if detection.status == "NORMAL":
                self._active_episode_key = None
            return False

        episode_key = f"{reading.node_id}:{reading.fault_mode}"
        if self._active_episode_key == episode_key:
            return False

        self._active_episode_key = episode_key
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO incidents (
                    timestamp_ms, tick, node_id, fault_mode, severity,
                    max_z_score, triggered_channels, temperature_c,
                    vibration_rms_g, current_a, voltage_v, summary_vi
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    reading.timestamp_ms,
                    reading.tick,
                    reading.node_id,
                    reading.fault_mode,
                    detection.status,
                    detection.max_z_score,
                    json.dumps(detection.triggered_channels),
                    reading.temperature_c,
                    reading.vibration_rms_g,
                    reading.current_a,
                    reading.voltage_v,
                    detection.summary_vi,
                ),
            )
            conn.commit()
        return True

    def count(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM incidents").fetchone()
            return int(row["cnt"]) if row else 0

    def list_recent(self, limit: int = 20) -> list[dict[str, object]]:
        safe_limit = max(1, min(100, limit))
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM incidents ORDER BY id DESC LIMIT ?",
                (safe_limit,),
            ).fetchall()
        results: list[dict[str, object]] = []
        for row in rows:
            item = dict(row)
            item["triggered_channels"] = json.loads(str(item["triggered_channels"]))
            results.append(item)
        return results

    def clear(self) -> None:
        self._active_episode_key = None
        with self._connect() as conn:
            conn.execute("DELETE FROM incidents")
            conn.commit()
