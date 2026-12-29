"""Adaptador genérico CSV/TAB → ``WeatherReading``.

Sirve para incorporar tablas ya normalizadas (una fila por sol/hora LMST con
columnas ``mission_id``, ``instrument_id``, ``sol``, ``lmst``, ``temp_c``,
``pressure_pa``, ``wind_speed_mps``, ``wind_dir_deg``). Es el punto de entrada
para datos externos al pipeline PDS o para pruebas manuales.

Uso::

    from src.ingest.csv_loader import load_curated_csv
    readings = load_curated_csv("data/raw/extra/mi_tabla.csv")
"""
from __future__ import annotations

import csv
from pathlib import Path

from src.transform.normalizer import WeatherReading, normalize_row

REQUIRED_COLUMNS = ("mission_id", "instrument_id", "sol", "lmst")


def _blank_to_none(row: dict) -> dict:
    clean = dict(row)
    for key in ("temp_c", "pressure_pa", "wind_speed_mps", "wind_dir_deg"):
        value = clean.get(key)
        if value is None or str(value).strip() == "":
            clean[key] = None
    return clean


def load_curated_csv(path: str | Path, source_name: str | None = None) -> list[WeatherReading]:
    """Lee un CSV/TAB delimitado por comas y devuelve lecturas normalizadas."""
    file_path = Path(path)
    source = source_name or file_path.name
    readings: list[WeatherReading] = []
    with open(file_path, "r", encoding="utf-8-sig", errors="replace", newline="") as handle:
        reader = csv.DictReader(handle, skipinitialspace=True)
        if reader.fieldnames is None:
            return readings
        normalized_names = {name.strip(): name for name in reader.fieldnames}
        missing = [col for col in REQUIRED_COLUMNS if col not in normalized_names]
        if missing:
            raise ValueError(f"{file_path.name}: faltan columnas obligatorias {missing}")
        for raw in reader:
            row = {key.strip(): (value.strip() if isinstance(value, str) else value) for key, value in raw.items() if key}
            if not row.get("sol") or not row.get("lmst"):
                continue
            readings.append(normalize_row(_blank_to_none(row), source))
    return readings
