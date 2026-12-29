"""Adaptador REMS (Curiosity / Mars Science Laboratory) — MOD RDR (.TAB).

Cada archivo ``RME_<SCLK>RMD<sol><seq>_______P<ver>.TAB`` cubre un sol completo
con ~1 s de cadencia y 40 columnas definidas en la etiqueta PDS4 (``.xml``).

Columnas usadas (índice 0-based, verificadas contra el XML del bundle):
  3  HORIZONTAL_WIND_SPEED [m/s]
  5  WIND_DIRECTION [°]
  15 AMBIENT_TEMP [K]  (temperatura ambiente estimada)
  37 PRESSURE [Pa]

Los valores ausentes llegan como ``-999.00`` y se descartan en ``clean_sensor``.
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Optional

from src.config import KELVIN_OFFSET, VALIDATION_RANGES
from src.transform.normalizer import HourlyAccumulator, clean_sensor, parse_lmst

IDX_LMST = 1
IDX_WIND_SPEED = 3
IDX_WIND_DIR = 5
IDX_AMBIENT_TEMP_K = 15
IDX_PRESSURE = 37
MIN_COLUMNS = 38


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


def load_rems_modrdr(path: str | Path, acc: HourlyAccumulator, source_name: str = "") -> int:
    """Procesa un MOD RDR de REMS y alimenta el acumulador horario."""
    temp_min, temp_max = VALIDATION_RANGES["temp_c"]
    accepted = 0
    with open(path, "r", encoding="utf-8", errors="replace", newline="") as handle:
        for line in handle:
            if not line.strip():
                continue
            try:
                fields = next(csv.reader([line], skipinitialspace=True))
            except (csv.Error, StopIteration):
                continue
            if len(fields) < MIN_COLUMNS:
                continue
            sol_hour = parse_lmst(fields[IDX_LMST])
            if sol_hour is None:
                continue

            kelvin = clean_sensor(_to_float(fields[IDX_AMBIENT_TEMP_K]), 120.0, 360.0)
            temp_c = None
            if kelvin is not None:
                temp_c = clean_sensor(kelvin - KELVIN_OFFSET, temp_min, temp_max)
            pressure = clean_sensor(_to_float(fields[IDX_PRESSURE]), *VALIDATION_RANGES["pressure_pa"])
            wind_speed = clean_sensor(_to_float(fields[IDX_WIND_SPEED]), *VALIDATION_RANGES["wind_speed_mps"])
            wind_dir = clean_sensor(_to_float(fields[IDX_WIND_DIR]), *VALIDATION_RANGES["wind_dir_deg"])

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
