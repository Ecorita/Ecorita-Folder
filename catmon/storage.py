"""분석 결과를 SQLite 파일 하나에 저장하는 모듈.

테이블
  minute_stats : 카메라별 1분 단위 기록 (분석 프레임 수, 고양이 보인 프레임 수, 활동량)
  zone_visits  : 구역 방문 기록 (시작~끝)
  alerts       : 보낸 알림 기록 (보냈는지, 제한에 걸려 기록만 했는지)
시각은 모두 유닉스 시간(초)입니다.
"""
from __future__ import annotations

import sqlite3
import threading
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS minute_stats (
    camera    TEXT    NOT NULL,
    minute_ts INTEGER NOT NULL,
    samples   INTEGER NOT NULL,
    present   INTEGER NOT NULL,
    movement  REAL    NOT NULL,
    PRIMARY KEY (camera, minute_ts)
);
CREATE TABLE IF NOT EXISTS zone_visits (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    camera   TEXT NOT NULL,
    zone     TEXT NOT NULL,
    start_ts REAL NOT NULL,
    end_ts   REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_visits_zone ON zone_visits (zone, start_ts);
CREATE TABLE IF NOT EXISTS alerts (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    ts      REAL NOT NULL,
    rule    TEXT NOT NULL,
    message TEXT NOT NULL,
    status  TEXT NOT NULL   -- sent | console | suppressed | failed
);
"""


class Storage:
    def __init__(self, db_path: str | Path):
        path = Path(db_path)
        if str(db_path) != ":memory:":
            path.parent.mkdir(parents=True, exist_ok=True)
        # 여러 카메라 스레드가 함께 쓰므로 잠금(lock)으로 순서를 지킵니다.
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.executescript(SCHEMA)
        if str(db_path) != ":memory:":
            self._conn.execute("PRAGMA journal_mode=WAL")

    def close(self):
        with self._lock:
            self._conn.close()

    def _write(self, sql: str, params=()):
        with self._lock:
            self._conn.execute(sql, params)
            self._conn.commit()

    def _read(self, sql: str, params=()) -> list[tuple]:
        with self._lock:
            return self._conn.execute(sql, params).fetchall()

    # ------------------------------------------------------------- 쓰기
    def add_minute(self, camera: str, minute_ts: int, samples: int, present: int, movement: float):
        """같은 분의 기록이 이미 있으면 더합니다."""
        self._write(
            """INSERT INTO minute_stats VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(camera, minute_ts) DO UPDATE SET
                 samples = samples + excluded.samples,
                 present = present + excluded.present,
                 movement = movement + excluded.movement""",
            (camera, int(minute_ts), samples, present, movement),
        )

    def add_minutes_bulk(self, rows: list[tuple]):
        """(camera, minute_ts, samples, present, movement) 여러 개를 한 번에 저장 (데모 데이터용)."""
        with self._lock:
            self._conn.executemany("INSERT OR REPLACE INTO minute_stats VALUES (?, ?, ?, ?, ?)", rows)
            self._conn.commit()

    def add_visit(self, camera: str, zone: str, start_ts: float, end_ts: float):
        self._write("INSERT INTO zone_visits (camera, zone, start_ts, end_ts) VALUES (?, ?, ?, ?)",
                    (camera, zone, start_ts, end_ts))

    def add_alert(self, ts: float, rule: str, message: str, status: str):
        self._write("INSERT INTO alerts (ts, rule, message, status) VALUES (?, ?, ?, ?)",
                    (ts, rule, message, status))

    # ------------------------------------------------------------- 읽기
    def first_record_ts(self) -> float | None:
        return self._read("SELECT MIN(minute_ts) FROM minute_stats")[0][0]

    def last_record_ts(self) -> float | None:
        return self._read("SELECT MAX(minute_ts) FROM minute_stats")[0][0]

    def covered_minutes(self, t0: float, t1: float, camera: str | None = None) -> int:
        """[t0, t1) 동안 기록이 있는 분의 수 = 카메라가 켜져 있던 시간(분)."""
        sql = "SELECT COUNT(DISTINCT minute_ts) FROM minute_stats WHERE minute_ts >= ? AND minute_ts < ?"
        params: tuple = (t0, t1)
        if camera:
            sql += " AND camera = ?"
            params += (camera,)
        return self._read(sql, params)[0][0]

    def movement_between(self, t0: float, t1: float) -> float:
        return self._read(
            "SELECT COALESCE(SUM(movement), 0) FROM minute_stats WHERE minute_ts >= ? AND minute_ts < ?",
            (t0, t1))[0][0]

    def last_seen_ts(self, before: float) -> float | None:
        return self._read(
            "SELECT MAX(minute_ts) FROM minute_stats WHERE present > 0 AND minute_ts < ?", (before,))[0][0]

    def visit_count(self, zone: str, t0: float, t1: float) -> int:
        return self._read(
            "SELECT COUNT(*) FROM zone_visits WHERE zone = ? AND start_ts >= ? AND start_ts < ?",
            (zone, t0, t1))[0][0]

    def visit_stats(self, zone: str, t0: float, t1: float) -> tuple[int, float]:
        """(방문 횟수, 총 머문 시간 초)"""
        row = self._read(
            "SELECT COUNT(*), COALESCE(SUM(end_ts - start_ts), 0) FROM zone_visits "
            "WHERE zone = ? AND start_ts >= ? AND start_ts < ?", (zone, t0, t1))[0]
        return row[0], row[1]

    def alert_count(self, since: float, statuses=("sent", "console")) -> int:
        marks = ",".join("?" * len(statuses))
        return self._read(f"SELECT COUNT(*) FROM alerts WHERE ts >= ? AND status IN ({marks})",
                          (since, *statuses))[0][0]

    def last_alert_ts(self, rule: str, statuses=("sent", "console")) -> float | None:
        marks = ",".join("?" * len(statuses))
        return self._read(f"SELECT MAX(ts) FROM alerts WHERE rule = ? AND status IN ({marks})",
                          (rule, *statuses))[0][0]

    def recent_alerts(self, since: float) -> list[tuple]:
        return self._read("SELECT ts, rule, message, status FROM alerts WHERE ts >= ? ORDER BY ts", (since,))
