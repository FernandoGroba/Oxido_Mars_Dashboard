"""Capa de almacenamiento SQLite del MVP meteorológico de Marte.

- Tabla ``mars_weather``: lecturas horarias normalizadas con clave única
  ``(mission_id, instrument_id, sol, lmst)`` y UPSERT idempotente.
- Tabla ``ingest_sources``: trazabilidad de cada archivo PDS ingerido
  (URL, SHA-256, tamaño, fecha de modificación en PDS, release).
- Tabla ``ingest_runs``: historial de ejecuciones de ingesta.
- Consultas agregadas que alimentan la API del dashboard.
"""
from __future__ import annotations

import math
import sqlite3
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Optional

from src.transform.normalizer import WeatherReading

DDL_SQLITE = """
CREATE TABLE IF NOT EXISTS mars_weather (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mission_id TEXT NOT NULL,
    instrument_id TEXT NOT NULL,
    sol INTEGER NOT NULL,
    lmst TEXT NOT NULL,
    temp_c REAL,
    pressure_pa REAL,
    wind_speed_mps REAL,
    wind_dir_deg REAL,
    qc_flag TEXT NOT NULL,
    source_file TEXT NOT NULL,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (mission_id, instrument_id, sol, lmst)
);

CREATE INDEX IF NOT EXISTS idx_mars_weather_sol
    ON mars_weather (mission_id, sol);

CREATE TABLE IF NOT EXISTS ingest_sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mission_id TEXT NOT NULL,
    instrument_id TEXT,
    sol INTEGER,
    product TEXT,
    dataset TEXT,
    role TEXT DEFAULT 'data',
    subset TEXT,
    file_name TEXT NOT NULL,
    source_url TEXT,
    sha256 TEXT,
    bytes INTEGER,
    downloaded_at TEXT,
    last_modified TEXT,
    UNIQUE (mission_id, file_name)
);

CREATE INDEX IF NOT EXISTS idx_ingest_sources_mission
    ON ingest_sources (mission_id, sol);

CREATE TABLE IF NOT EXISTS ingest_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    missions TEXT,
    files_downloaded INTEGER DEFAULT 0,
    readings_upserted INTEGER DEFAULT 0,
    notes TEXT
);
"""

UPSERT_SQLITE = """
INSERT INTO mars_weather (
    mission_id, instrument_id, sol, lmst,
    temp_c, pressure_pa, wind_speed_mps, wind_dir_deg,
    qc_flag, source_file
) VALUES (
    :mission_id, :instrument_id, :sol, :lmst,
    :temp_c, :pressure_pa, :wind_speed_mps, :wind_dir_deg,
    :qc_flag, :source_file
)
ON CONFLICT (mission_id, instrument_id, sol, lmst) DO UPDATE SET
    temp_c = excluded.temp_c,
    pressure_pa = excluded.pressure_pa,
    wind_speed_mps = excluded.wind_speed_mps,
    wind_dir_deg = excluded.wind_dir_deg,
    qc_flag = excluded.qc_flag,
    source_file = excluded.source_file,
    updated_at = CURRENT_TIMESTAMP;
"""

_READING_COLUMNS = (
    "mission_id, instrument_id, sol, lmst, temp_c, pressure_pa, "
    "wind_speed_mps, wind_dir_deg, qc_flag, source_file"
)

_SOL_SUMMARY_SQL = """
SELECT
    sol,
    COUNT(*) AS readings,
    SUM(CASE WHEN temp_c IS NOT NULL THEN 1 ELSE 0 END) AS temp_hours,
    SUM(CASE WHEN pressure_pa IS NOT NULL THEN 1 ELSE 0 END) AS pressure_hours,
    SUM(CASE WHEN wind_speed_mps IS NOT NULL THEN 1 ELSE 0 END) AS wind_hours,
    MIN(temp_c) AS temp_min,
    MAX(temp_c) AS temp_max,
    AVG(temp_c) AS temp_avg,
    MIN(pressure_pa) AS pressure_min,
    MAX(pressure_pa) AS pressure_max,
    AVG(pressure_pa) AS pressure_avg,
    MIN(wind_speed_mps) AS wind_min,
    AVG(wind_speed_mps) AS wind_avg,
    MAX(wind_speed_mps) AS wind_max,
    SUM(CASE WHEN qc_flag = 'OK' THEN 1 ELSE 0 END) AS qc_ok,
    SUM(CASE WHEN qc_flag = 'DEGRADED' THEN 1 ELSE 0 END) AS qc_degraded,
    SUM(CASE WHEN qc_flag = 'MISSING' THEN 1 ELSE 0 END) AS qc_missing
FROM mars_weather
WHERE mission_id = ?
GROUP BY sol
ORDER BY sol ASC
"""


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def circular_mean_deg(degrees: Iterable[Optional[float]]) -> Optional[float]:
    """Media circular (vector unitario medio) de direcciones en grados."""
    sin_sum = 0.0
    cos_sum = 0.0
    count = 0
    for deg in degrees:
        if deg is None:
            continue
        rad = math.radians(float(deg))
        sin_sum += math.sin(rad)
        cos_sum += math.cos(rad)
        count += 1
    if count == 0 or (abs(sin_sum) < 1e-9 and abs(cos_sum) < 1e-9):
        return None
    return (math.degrees(math.atan2(sin_sum, cos_sum)) + 360.0) % 360.0


def _round_optional(value: Optional[float], ndigits: int = 2) -> Optional[float]:
    return None if value is None else round(float(value), ndigits)


class MarsWeatherDB:
    def __init__(self, db_path: str | Path = "data/mars_mvp.sqlite", readonly: bool = False) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.readonly = readonly
        if readonly:
            uri = self.db_path.resolve().as_uri() + "?mode=ro"
            self.conn = sqlite3.connect(uri, uri=True, timeout=30)
        else:
            self.conn = sqlite3.connect(self.db_path, timeout=30)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        if not readonly:
            self.conn.execute("PRAGMA journal_mode = WAL")
            self.init_schema()

    # ------------------------------------------------------------------ setup
    def init_schema(self) -> None:
        with self.conn:
            self.conn.executescript(DDL_SQLITE)

    def close(self) -> None:
        try:
            self.conn.close()
        except sqlite3.Error:
            pass

    # ------------------------------------------------------------------ writes
    def upsert_readings(self, readings: Iterable[WeatherReading]) -> int:
        payload = [asdict(r) for r in readings]
        if not payload:
            return 0
        with self.conn:
            self.conn.executemany(UPSERT_SQLITE, payload)
        return len(payload)

    def delete_mission_readings(self, mission_id: str) -> int:
        with self.conn:
            cur = self.conn.execute("DELETE FROM mars_weather WHERE mission_id = ?", (mission_id,))
        return cur.rowcount

    def replace_sources(self, mission_id: str, records: Iterable[dict]) -> int:
        rows = list(records)
        with self.conn:
            self.conn.execute("DELETE FROM ingest_sources WHERE mission_id = ?", (mission_id,))
            self.conn.executemany(
                """
                INSERT OR REPLACE INTO ingest_sources (
                    mission_id, instrument_id, sol, product, dataset, role, subset,
                    file_name, source_url, sha256, bytes, downloaded_at, last_modified
                ) VALUES (
                    :mission_id, :instrument_id, :sol, :product, :dataset, :role, :subset,
                    :file_name, :source_url, :sha256, :bytes, :downloaded_at, :last_modified
                )
                """,
                [
                    {
                        "mission_id": r.get("mission_id") or mission_id,
                        "instrument_id": r.get("instrument_id"),
                        "sol": r.get("sol"),
                        "product": r.get("product"),
                        "dataset": r.get("dataset"),
                        "role": r.get("role") or "data",
                        "subset": r.get("subset"),
                        "file_name": r.get("file_name") or r.get("filename"),
                        "source_url": r.get("source_url") or r.get("url"),
                        "sha256": r.get("sha256"),
                        "bytes": r.get("bytes"),
                        "downloaded_at": r.get("downloaded_at"),
                        "last_modified": r.get("last_modified"),
                    }
                    for r in rows
                ],
            )
        return len(rows)

    def record_run(
        self,
        started_at: str,
        finished_at: str,
        missions: str,
        files_downloaded: int,
        readings_upserted: int,
        notes: str = "",
    ) -> int:
        with self.conn:
            cur = self.conn.execute(
                """
                INSERT INTO ingest_runs (started_at, finished_at, missions, files_downloaded, readings_upserted, notes)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (started_at, finished_at, missions, files_downloaded, readings_upserted, notes),
            )
        return int(cur.lastrowid)

    # ------------------------------------------------------------------- reads
    def fetch_by_sol(self, mission_id: str, sol_start: int, sol_end: int) -> list[dict]:
        cur = self.conn.execute(
            f"""
            SELECT {_READING_COLUMNS}
            FROM mars_weather
            WHERE mission_id = ? AND sol BETWEEN ? AND ?
            ORDER BY sol ASC, lmst ASC
            """,
            (mission_id, sol_start, sol_end),
        )
        return [dict(row) for row in cur.fetchall()]

    def sol_readings(self, mission_id: str, sol: int) -> list[dict]:
        cur = self.conn.execute(
            f"""
            SELECT {_READING_COLUMNS}
            FROM mars_weather
            WHERE mission_id = ? AND sol = ?
            ORDER BY lmst ASC, instrument_id ASC
            """,
            (mission_id, sol),
        )
        return [dict(row) for row in cur.fetchall()]

    def mission_instruments(self, mission_id: str) -> list[str]:
        cur = self.conn.execute(
            "SELECT DISTINCT instrument_id FROM mars_weather WHERE mission_id = ? ORDER BY instrument_id",
            (mission_id,),
        )
        return [row["instrument_id"] for row in cur.fetchall()]

    def mission_overview(self, mission_id: str) -> Optional[dict]:
        cur = self.conn.execute(
            """
            SELECT
                COUNT(*) AS readings,
                COUNT(DISTINCT sol) AS sols,
                MIN(sol) AS first_sol,
                MAX(sol) AS last_sol,
                MIN(temp_c) AS temp_min,
                MAX(temp_c) AS temp_max,
                AVG(temp_c) AS temp_avg,
                MIN(pressure_pa) AS pressure_min,
                MAX(pressure_pa) AS pressure_max,
                AVG(pressure_pa) AS pressure_avg,
                MIN(wind_speed_mps) AS wind_min,
                AVG(wind_speed_mps) AS wind_avg,
                MAX(wind_speed_mps) AS wind_max,
                SUM(CASE WHEN qc_flag = 'OK' THEN 1 ELSE 0 END) AS qc_ok,
                SUM(CASE WHEN qc_flag = 'DEGRADED' THEN 1 ELSE 0 END) AS qc_degraded,
                SUM(CASE WHEN qc_flag = 'MISSING' THEN 1 ELSE 0 END) AS qc_missing,
                MAX(updated_at) AS updated_at
            FROM mars_weather
            WHERE mission_id = ?
            """,
            (mission_id,),
        )
        row = cur.fetchone()
        if row is None or not row["readings"]:
            return None
        overview = dict(row)
        wind_dirs = [
            r["wind_dir_deg"]
            for r in self.conn.execute(
                "SELECT wind_dir_deg FROM mars_weather WHERE mission_id = ? AND wind_dir_deg IS NOT NULL",
                (mission_id,),
            )
        ]
        overview["wind_dir_mean"] = _round_optional(circular_mean_deg(wind_dirs), 1)
        for key in (
            "temp_min",
            "temp_max",
            "temp_avg",
            "pressure_min",
            "pressure_max",
            "pressure_avg",
            "wind_min",
            "wind_avg",
            "wind_max",
        ):
            overview[key] = _round_optional(overview[key], 2)
        src = self.conn.execute(
            """
            SELECT
                SUM(CASE WHEN role = 'data' THEN 1 ELSE 0 END) AS data_files,
                COUNT(*) AS total_files,
                COALESCE(SUM(CASE WHEN role = 'data' THEN bytes ELSE 0 END), 0) AS data_bytes,
                MAX(CASE WHEN role = 'data' THEN last_modified END) AS latest_pds_modified,
                MAX(downloaded_at) AS last_downloaded_at
            FROM ingest_sources
            WHERE mission_id = ?
            """,
            (mission_id,),
        ).fetchone()
        overview.update(dict(src))
        overview["mission_id"] = mission_id
        return overview

    def list_missions(self) -> list[str]:
        cur = self.conn.execute("SELECT DISTINCT mission_id FROM mars_weather ORDER BY mission_id")
        return [row["mission_id"] for row in cur.fetchall()]

    def sol_summaries(self, mission_id: str) -> list[dict]:
        rows = [dict(r) for r in self.conn.execute(_SOL_SUMMARY_SQL, (mission_id,)).fetchall()]
        if not rows:
            return []
        # Media circular de la dirección del viento por sol (calculada en Python).
        wind_by_sol: dict[int, list[float]] = {}
        for r in self.conn.execute(
            "SELECT sol, wind_dir_deg FROM mars_weather WHERE mission_id = ? AND wind_dir_deg IS NOT NULL",
            (mission_id,),
        ):
            wind_by_sol.setdefault(r["sol"], []).append(r["wind_dir_deg"])
        out: list[dict] = []
        for row in rows:
            sol = row["sol"]
            out.append(
                {
                    "sol": sol,
                    "readings": row["readings"],
                    "temp_hours": row["temp_hours"],
                    "pressure_hours": row["pressure_hours"],
                    "wind_hours": row["wind_hours"],
                    "temp_min": _round_optional(row["temp_min"], 2),
                    "temp_max": _round_optional(row["temp_max"], 2),
                    "temp_avg": _round_optional(row["temp_avg"], 2),
                    "pressure_min": _round_optional(row["pressure_min"], 2),
                    "pressure_max": _round_optional(row["pressure_max"], 2),
                    "pressure_avg": _round_optional(row["pressure_avg"], 2),
                    "wind_min": _round_optional(row["wind_min"], 2),
                    "wind_avg": _round_optional(row["wind_avg"], 2),
                    "wind_max": _round_optional(row["wind_max"], 2),
                    "wind_dir_mean": _round_optional(circular_mean_deg(wind_by_sol.get(sol, [])), 1),
                    "qc_ok": row["qc_ok"],
                    "qc_degraded": row["qc_degraded"],
                    "qc_missing": row["qc_missing"],
                }
            )
        return out

    def latest_snapshot(self, mission_id: str) -> Optional[dict]:
        """Último sol disponible + última hora con dato válido + sol anterior."""
        summaries = self.sol_summaries(mission_id)
        if not summaries:
            return None
        latest = summaries[-1]
        previous = summaries[-2] if len(summaries) > 1 else None
        readings = self.sol_readings(mission_id, latest["sol"])
        last_valid = None
        for reading in reversed(readings):
            if reading["temp_c"] is not None or reading["pressure_pa"] is not None:
                last_valid = reading
                break
        return {
            "sol": latest["sol"],
            "summary": latest,
            "previous": previous,
            "last_reading": last_valid,
            "hours": len(readings),
        }

    def list_sources(self, mission_id: Optional[str] = None, include_labels: bool = False) -> list[dict]:
        clauses: list[str] = []
        params: list = []
        if mission_id:
            clauses.append("mission_id = ?")
            params.append(mission_id)
        if not include_labels:
            clauses.append("role = 'data'")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        cur = self.conn.execute(
            f"""
            SELECT mission_id, instrument_id, sol, product, dataset, role, subset,
                   file_name, source_url, sha256, bytes, downloaded_at, last_modified
            FROM ingest_sources
            {where}
            ORDER BY mission_id ASC, sol ASC, product ASC, file_name ASC
            """,
            params,
        )
        return [dict(row) for row in cur.fetchall()]

    def recent_runs(self, limit: int = 10) -> list[dict]:
        cur = self.conn.execute(
            """
            SELECT id, started_at, finished_at, missions, files_downloaded, readings_upserted, notes
            FROM ingest_runs
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        )
        return [dict(row) for row in cur.fetchall()]

    def table_counts(self) -> dict:
        counts = {}
        for table in ("mars_weather", "ingest_sources", "ingest_runs"):
            try:
                counts[table] = self.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            except sqlite3.Error:
                counts[table] = 0
        return counts
