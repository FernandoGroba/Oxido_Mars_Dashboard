"""Adaptadores InSight (APSS): TWINS derived y barómetro PS calibrado.

- TWINS (``twins_model_<sol>_<seq>.csv``): BMY_AIR_TEMP / BPY_AIR_TEMP en K,
  HORIZONTAL_WIND_SPEED (m/s) y WIND_DIRECTION (°).
- PS (``ps_calib_<sol>_<seq>.csv``): PRESSURE en Pa (~10 Hz).

Ambos archivos se agregan en el mismo acumulador (instrument_id ``APSS``)
para reconstruir el paquete meteorológico del aterrizador.
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Optional

from src.config import KELVIN_OFFSET, VALIDATION_RANGES
from src.transform.normalizer import HourlyAccumulator, clean_sensor, parse_lmst

_INSIGHT_SENTINELS = (999999.0, 999999999.0, 99999.0)


def _to_float(value: object) -> Optional[float]:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def load_insight_twins(path: str | Path, acc: HourlyAccumulator, source_name: str = "") -> int:
    """Temperatura del aire y viento desde TWINS derived."""
    temp_min, temp_max = VALIDATION_RANGES["temp_c"]
    accepted = 0
    with open(path, "r", encoding="utf-8", errors="replace", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            sol_hour = parse_lmst(row.get("LMST") or "")
            if sol_hour is None:
                continue

            temp_c = None
            for column in ("BMY_AIR_TEMP", "BPY_AIR_TEMP"):
                kelvin = clean_sensor(_to_float(row.get(column)), 120.0, 360.0, sentinels=_INSIGHT_SENTINELS)
                if kelvin is not None:
                    temp_c = clean_sensor(kelvin - KELVIN_OFFSET, temp_min, temp_max)
                    if temp_c is not None:
                        break
            pressure = clean_sensor(
                _to_float(row.get("PRESSURE")),
                *VALIDATION_RANGES["pressure_pa"],
                sentinels=_INSIGHT_SENTINELS,
            )
            wind_speed = clean_sensor(
                _to_float(row.get("HORIZONTAL_WIND_SPEED")),
                *VALIDATION_RANGES["wind_speed_mps"],
                sentinels=_INSIGHT_SENTINELS,
            )
            wind_dir = clean_sensor(
                _to_float(row.get("WIND_DIRECTION")),
                *VALIDATION_RANGES["wind_dir_deg"],
                sentinels=_INSIGHT_SENTINELS,
            )
            if temp_c is None and pressure is None and wind_speed is None and wind_dir is None:
                continue
            acc.add(
                sol_hour[0],
                sol_hour[1],
                source_name,
                temp_c=temp_c,
                pressure_pa=pressure,
                wind_speed_mps=wind_speed,
                wind_dir_deg=wind_dir,
            )
            accepted += 1
    return accepted


def load_insight_ps(path: str | Path, acc: HourlyAccumulator, source_name: str = "") -> int:
    """Presión atmosférica desde el barómetro PS calibrado."""
    accepted = 0
    with open(path, "r", encoding="utf-8", errors="replace", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            sol_hour = parse_lmst(row.get("LMST") or "")
            if sol_hour is None:
                continue
            pressure = clean_sensor(
                _to_float(row.get("PRESSURE")),
                *VALIDATION_RANGES["pressure_pa"],
                sentinels=_INSIGHT_SENTINELS,
            )
            if pressure is None:
                continue
            acc.add(sol_hour[0], sol_hour[1], source_name, pressure_pa=pressure)
            accepted += 1
    return accepted
