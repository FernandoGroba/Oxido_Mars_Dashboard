"""Adaptador MEDA (Perseverance / Mars 2020) — CSV PDS4 de alta cadencia.

Productos usados (uno por sensor y sol):
- ``CAL_ATS`` (calibrado): ATS_LOCAL_TEMP1…5 en Kelvin → temperatura del aire
  junto al mástil (promedio de los sensores válidos).
- ``DER_PS`` (derivado): PRESSURE en Pa.
- ``DER_WS`` (derivado, solo sols 36–315): HORIZONTAL_WIND_SPEED (m/s) y
  WIND_DIRECTION (°). El centinela 999999999 se descarta.
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Optional

from src.config import KELVIN_OFFSET, VALIDATION_RANGES
from src.transform.normalizer import HourlyAccumulator, clean_sensor, parse_lmst

_ATS_COLUMNS = tuple(f"ATS_LOCAL_TEMP{i}" for i in range(1, 6))
_MEDA_SENTINELS = (999999999.0, 999999.0, 99999.0)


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


def _open_rows(path: str | Path):
    handle = open(path, "r", encoding="utf-8", errors="replace", newline="")
    return handle, csv.DictReader(handle)


def load_meda_ats(path: str | Path, acc: HourlyAccumulator, source_name: str = "") -> int:
    """Temperatura ATS (K → °C). Devuelve observaciones aceptadas."""
    t_min, t_max = VALIDATION_RANGES["temp_c"]
    accepted = 0
    handle, reader = _open_rows(path)
    try:
        for row in reader:
            sol_hour = parse_lmst(row.get("LMST") or "")
            if sol_hour is None:
                continue
            temps_c = []
            for column in _ATS_COLUMNS:
                kelvin = clean_sensor(_to_float(row.get(column)), 120.0, 360.0, sentinels=_MEDA_SENTINELS)
                if kelvin is None:
                    continue
                celsius = clean_sensor(kelvin - KELVIN_OFFSET, t_min, t_max)
                if celsius is not None:
                    temps_c.append(celsius)
            if not temps_c:
                continue
            acc.add(sol_hour[0], sol_hour[1], source_name, temp_c=sum(temps_c) / len(temps_c))
            accepted += 1
    finally:
        handle.close()
    return accepted


def load_meda_ps(path: str | Path, acc: HourlyAccumulator, source_name: str = "") -> int:
    """Presión atmosférica del barómetro MEDA (Pa)."""
    accepted = 0
    handle, reader = _open_rows(path)
    try:
        for row in reader:
            sol_hour = parse_lmst(row.get("LMST") or "")
            if sol_hour is None:
                continue
            pressure = clean_sensor(
                _to_float(row.get("PRESSURE")), *VALIDATION_RANGES["pressure_pa"], sentinels=_MEDA_SENTINELS
            )
            if pressure is None:
                continue
            acc.add(sol_hour[0], sol_hour[1], source_name, pressure_pa=pressure)
            accepted += 1
    finally:
        handle.close()
    return accepted


def load_meda_ws(path: str | Path, acc: HourlyAccumulator, source_name: str = "") -> int:
    """Viento horizontal y dirección del sensor de viento MEDA."""
    accepted = 0
    handle, reader = _open_rows(path)
    try:
        for row in reader:
            sol_hour = parse_lmst(row.get("LMST") or "")
            if sol_hour is None:
                continue
            speed = clean_sensor(
                _to_float(row.get("HORIZONTAL_WIND_SPEED")),
                *VALIDATION_RANGES["wind_speed_mps"],
                sentinels=_MEDA_SENTINELS,
            )
            direction = clean_sensor(
                _to_float(row.get("WIND_DIRECTION")),
                *VALIDATION_RANGES["wind_dir_deg"],
                sentinels=_MEDA_SENTINELS,
            )
            if speed is None and direction is None:
                continue
            acc.add(sol_hour[0], sol_hour[1], source_name, wind_speed_mps=speed, wind_dir_deg=direction)
            accepted += 1
    finally:
        handle.close()
    return accepted
