"""Orquestador de ingesta: PDS → data/raw → normalización → SQLite.

Separación estricta de capas:
1. ``catalog`` descubre los archivos exactos en PDS.
2. ``downloader`` los guarda intactos en ``data/raw`` con SHA-256 y manifiesto.
3. Los loaders de cada misión agregan la alta cadencia en bins horarios LMST.
4. ``normalizer`` valida rangos/centinelas y asigna ``qc_flag``.
5. ``storage.db`` hace UPSERT idempotente y registra fuentes y ejecución.
"""
from __future__ import annotations

import csv
import json
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from src.config import (
    DB_PATH,
    INGEST_REPORT_PATH,
    MANIFEST_PATH,
    MISSIONS,
    PROCESSED_DIR,
    PRODUCT_LABELS,
    RAW_DIR,
)
from src.ingest import catalog, downloader
from src.ingest.catalog import RemoteFile
from src.ingest.insight_loader import load_insight_ps, load_insight_twins
from src.ingest.meda_loader import load_meda_ats, load_meda_ps, load_meda_ws
from src.ingest.rems_loader import load_rems_modrdr
from src.storage.db import MarsWeatherDB
from src.transform.normalizer import HourlyAccumulator, WeatherReading, normalize_row

# parser → (producto esperado, función de carga)
PARSERS = {
    "meda_ats": ("temperature", load_meda_ats),
    "meda_ps": ("pressure", load_meda_ps),
    "meda_ws": ("wind", load_meda_ws),
    "rems_modrdr": ("weather", load_rems_modrdr),
    "insight_twins": ("temperature_wind", load_insight_twins),
    "insight_ps": ("pressure", load_insight_ps),
}


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _record_from_disk(remote: RemoteFile, raw_dir: Path, manifest: dict) -> dict:
    """Obtiene el registro de manifiesto de un archivo (o lo reconstruye desde disco)."""
    existing = manifest.get(remote.url)
    dest = downloader.raw_path_for(remote, raw_dir)
    if existing and dest.exists() and existing.get("sha256"):
        return dict(existing)
    if not dest.exists():
        raise FileNotFoundError(f"Falta el archivo en caché local: {dest}")
    record = downloader.manifest_record(remote, dest, downloader.sha256_of(dest), dest.stat().st_size, _now())
    return record


def _write_processed_csv(db: MarsWeatherDB, path: Path) -> int:
    """Exporta las lecturas horarias normalizadas a CSV (auditoría)."""
    rows = []
    for mission_id in db.list_missions():
        for sol in [s["sol"] for s in db.sol_summaries(mission_id)]:
            rows.extend(db.sol_readings(mission_id, sol))
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = [
        "mission_id",
        "instrument_id",
        "sol",
        "lmst",
        "temp_c",
        "pressure_pa",
        "wind_speed_mps",
        "wind_dir_deg",
        "qc_flag",
        "source_file",
    ]
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def _merge_report(report: dict) -> None:
    existing: dict = {}
    if INGEST_REPORT_PATH.exists():
        try:
            existing = json.loads(INGEST_REPORT_PATH.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            existing = {}
    missions = existing.get("missions", {})
    missions.update(report.get("missions", {}))
    merged = {"generated_at": _now(), "missions": dict(sorted(missions.items()))}
    INGEST_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    INGEST_REPORT_PATH.write_text(json.dumps(merged, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def ingest(
    missions: list[str] | None = None,
    *,
    workers: int = 8,
    force: bool = False,
    reset: bool = False,
    skip_download: bool = False,
    db_path: str | Path = DB_PATH,
    raw_dir: str | Path = RAW_DIR,
    manifest_path: str | Path = MANIFEST_PATH,
    log=print,
    plan_override: list[RemoteFile] | None = None,
) -> dict:
    """Ejecuta la ingesta completa y devuelve un reporte estructurado."""
    started_at = _now()
    t0 = time.time()
    raw_dir = Path(raw_dir)
    selected = missions or list(MISSIONS.keys())
    unknown = [m for m in selected if m not in MISSIONS]
    if unknown:
        raise ValueError(f"Misiones desconocidas: {unknown}. Válidas: {list(MISSIONS)}")

    # 1) Plan
    log(f"→ Descubriendo archivos en PDS para: {', '.join(selected)}")
    plan = plan_override if plan_override is not None else catalog.build_plan(selected)
    if not plan:
        raise RuntimeError("El plan de descarga está vacío: revisa la conectividad o la selección de sols.")
    summary = catalog.plan_summary(plan)
    for mission_id, info in summary.items():
        missions_info = MISSIONS[mission_id]
        log(
            f"  · {missions_info['rover']} ({mission_id}/{missions_info['instrument_id']}): "
            f"{info['data_files']} archivos de datos + {info['labels']} etiquetas · sols {info['sols']}"
        )
    log(f"  Total: {len(plan)} archivos ({sum(1 for r in plan if r.role == 'data')} de datos)")

    # 2) Descarga
    manifest = downloader.load_manifest(manifest_path)
    if skip_download:
        log("→ Descarga omitida (--skip-download): se usa lo que ya existe en data/raw")
        records = [_record_from_disk(remote, raw_dir, manifest) for remote in plan]
    else:
        results = downloader.download_plan(plan, raw_dir=raw_dir, manifest_path=manifest_path, workers=workers, force=force, log=log)
        records = [{k: v for k, v in r.items() if k != "remote"} for r in results]
        manifest = downloader.load_manifest(manifest_path)

    record_by_url = {record["url"]: record for record in records}

    # 3) Parseo + agregación horaria por misión/instrumento
    accumulators: dict[tuple[str, str], HourlyAccumulator] = {}
    file_stats: dict[str, list[dict]] = defaultdict(list)
    for remote in plan:
        if remote.role != "data":
            continue
        parser_entry = PARSERS.get(remote.parser)
        if parser_entry is None:
            raise ValueError(f"Parser desconocido: {remote.parser}")
        expected_product, parser_fn = parser_entry
        if remote.product != expected_product:
            raise ValueError(f"Producto {remote.product} no coincide con el parser {remote.parser}")
        path = downloader.raw_path_for(remote, raw_dir)
        acc = accumulators.setdefault((remote.mission_id, remote.instrument_id), HourlyAccumulator())
        accepted = parser_fn(path, acc, remote.filename)
        file_stats[remote.mission_id].append(
            {
                "file": remote.filename,
                "dataset": remote.dataset,
                "product": remote.product,
                "sol": remote.sol,
                "observations_accepted": accepted,
            }
        )
        log(f"  · parseado {remote.mission_id} sol {remote.sol} [{remote.product}]: {accepted:,} observaciones")

    # 4) Normalización
    readings_by_mission: dict[str, list[WeatherReading]] = {}
    for (mission_id, instrument_id), acc in accumulators.items():
        rows = acc.rows(mission_id, instrument_id)
        readings = [normalize_row(row, row["source_file"]) for row in rows]
        readings_by_mission.setdefault(mission_id, []).extend(readings)

    # 5) Persistencia
    db = MarsWeatherDB(db_path)
    run_report: dict = {"missions": {}}
    total_upserted = 0
    try:
        for mission_id in selected:
            readings = readings_by_mission.get(mission_id, [])
            if reset:
                deleted = db.delete_mission_readings(mission_id)
                log(f"  · reset {mission_id}: {deleted} lecturas eliminadas")
            upserted = db.upsert_readings(readings)
            total_upserted += upserted
            mission_records = [r for r in records if r["mission_id"] == mission_id]
            db.replace_sources(mission_id, mission_records)

            qc_counts = {"OK": 0, "DEGRADED": 0, "MISSING": 0}
            for reading in readings:
                qc_counts[reading.qc_flag] = qc_counts.get(reading.qc_flag, 0) + 1
            sols = sorted({r.sol for r in readings})
            data_bytes = sum(int(r.get("bytes") or 0) for r in mission_records if r.get("role") == "data")
            run_report["missions"][mission_id] = {
                "rover": MISSIONS[mission_id]["rover"],
                "instrument_id": MISSIONS[mission_id]["instrument_id"],
                "sols": sols,
                "files_data": sum(1 for r in mission_records if r.get("role") == "data"),
                "files_label": sum(1 for r in mission_records if r.get("role") == "label"),
                "bytes_data": data_bytes,
                "hourly_readings": len(readings),
                "qc": qc_counts,
                "datasets": sorted({r.get("dataset") for r in mission_records if r.get("role") == "data"}),
                "files": file_stats.get(mission_id, []),
            }

        finished_at = _now()
        total_files = sum(1 for r in records if not r.get("cached"))
        db.record_run(
            started_at,
            finished_at,
            ",".join(selected),
            total_files,
            total_upserted,
            notes=f"{len(plan)} archivos en plan · {time.time() - t0:.1f}s",
        )
        exported = _write_processed_csv(db, PROCESSED_DIR / "hourly_readings.csv")
        counts = db.table_counts()
    finally:
        db.close()

    run_report["generated_at"] = finished_at
    run_report["duration_s"] = round(time.time() - t0, 1)
    run_report["exported_processed_rows"] = exported
    run_report["table_counts"] = counts
    _merge_report(run_report)

    log(
        f"✓ Ingesta completada en {run_report['duration_s']} s · "
        f"{total_upserted} lecturas horarias · {exported} filas exportadas a data/processed/hourly_readings.csv"
    )
    return run_report


def status(db_path: str | Path = DB_PATH) -> dict:
    """Resumen del estado de la base para ``python -m src.cli status``."""
    db = MarsWeatherDB(db_path, readonly=True)
    try:
        missions = {}
        for mission_id in db.list_missions():
            overview = db.mission_overview(mission_id)
            summaries = db.sol_summaries(mission_id)
            missions[mission_id] = {
                "overview": overview,
                "sols": [s["sol"] for s in summaries],
            }
        return {
            "db_path": str(db_path),
            "missions": missions,
            "recent_runs": db.recent_runs(5),
        }
    finally:
        db.close()
