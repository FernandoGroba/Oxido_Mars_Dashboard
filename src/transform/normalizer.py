"""Normalización y control de calidad de lecturas meteorológicas de Marte.

- ``WeatherReading``: registro canónico que se guarda en SQLite.
- ``clean_sensor``: descarta centinelas y valores fuera de rango físico.
- ``normalize_row``: valida una fila ya expresada en unidades canónicas
  (°C, Pa, m/s, grados) y asigna ``qc_flag``.
- ``parse_lmst`` y ``HourlyAccumulator``: utilidades para convertir las
  series de alta cadencia de PDS (1–10 Hz) en bins horarios por sol.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Optional

from src.config import SENTINEL_VALUES, VALIDATION_RANGES

_LMST_RE = re.compile(r"^\s*0*(\d{1,5})M(\d{1,2}):(\d{1,2})")


@dataclass
class WeatherReading:
    mission_id: str
    instrument_id: str
    sol: int
    lmst: str
    temp_c: Optional[float]
    pressure_pa: Optional[float]
    wind_speed_mps: Optional[float]
    wind_dir_deg: Optional[float]
    qc_flag: str
    source_file: str


def clean_sensor(
    value: Optional[float],
    min_v: float,
    max_v: float,
    sentinels: tuple[float, ...] = SENTINEL_VALUES,
) -> Optional[float]:
    """Devuelve ``value`` si es un número finito, no centinela y está en rango.

    Cualquier otro caso (None, NaN, centinela -999, fuera de rango) → None.
    """
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    if any(abs(number - s) < 1e-6 for s in sentinels):
        return None
    if number < min_v or number > max_v:
        return None
    return number


def parse_lmst(raw: str) -> Optional[tuple[int, int]]:
    """Extrae ``(sol, hora)`` de un LMST de PDS.

    Formatos observados: ``01860M00:00:00.771`` (MEDA), ``00001M13:13:15.824``
    y ``00939M11:39:19.010`` (REMS / InSight).
    """
    if not raw:
        return None
    match = _LMST_RE.match(str(raw))
    if not match:
        return None
    sol, hour = int(match.group(1)), int(match.group(2))
    if not 0 <= hour <= 23:
        return None
    return sol, hour


def km_to_c(value: Optional[float]) -> Optional[float]:
    """Kelvin → Celsius sin redondear (el redondeo es solo de presentación)."""
    if value is None:
        return None
    return round(float(value) - 273.15, 3)


def normalize_row(row: dict, source_file: str) -> WeatherReading:
    """Valida una fila en unidades canónicas y calcula ``qc_flag``.

    Reglas:
    - ``OK``: las cuatro variables son válidas.
    - ``DEGRADED``: temperatura y presión válidas, falta velocidad y/o dirección
      del viento (el caso habitual en MEDA fuera de los sols 36–315).
    - ``MISSING``: falta temperatura o presión.
    """
    temp_c = clean_sensor(row.get("temp_c"), *VALIDATION_RANGES["temp_c"])
    pressure_pa = clean_sensor(row.get("pressure_pa"), *VALIDATION_RANGES["pressure_pa"])
    wind_speed = clean_sensor(row.get("wind_speed_mps"), *VALIDATION_RANGES["wind_speed_mps"])
    wind_dir = clean_sensor(row.get("wind_dir_deg"), *VALIDATION_RANGES["wind_dir_deg"])

    def _round(v: Optional[float], ndigits: int) -> Optional[float]:
        return None if v is None else round(v, ndigits)

    temp_c = _round(temp_c, 2)
    pressure_pa = _round(pressure_pa, 2)
    wind_speed = _round(wind_speed, 2)
    wind_dir = _round(wind_dir % 360.0, 1) if wind_dir is not None else None

    missing_count = sum(x is None for x in (temp_c, pressure_pa, wind_speed, wind_dir))
    if missing_count == 0:
        qc_flag = "OK"
    elif temp_c is not None and pressure_pa is not None:
        qc_flag = "DEGRADED"
    else:
        qc_flag = "MISSING"

    return WeatherReading(
        mission_id=str(row["mission_id"]),
        instrument_id=str(row["instrument_id"]),
        sol=int(row["sol"]),
        lmst=str(row["lmst"]),
        temp_c=temp_c,
        pressure_pa=pressure_pa,
        wind_speed_mps=wind_speed,
        wind_dir_deg=wind_dir,
        qc_flag=qc_flag,
        source_file=source_file,
    )


# ---------------------------------------------------------------------------
# Agregación horaria (alta cadencia PDS → 24 bins LMST por sol)
# ---------------------------------------------------------------------------
@dataclass
class _Cell:
    temp_sum: float = 0.0
    temp_n: int = 0
    pressure_sum: float = 0.0
    pressure_n: int = 0
    wind_speed_sum: float = 0.0
    wind_speed_n: int = 0
    wind_sin_sum: float = 0.0
    wind_cos_sum: float = 0.0
    wind_dir_n: int = 0
    sources: set[str] = field(default_factory=set)


class HourlyAccumulator:
    """Acumula observaciones y produce una fila por ``(sol, hora LMST)``.

    Las magnitudes son promedios del bin; la dirección del viento usa media
    circular (vector unitario medio) para no romperse en la frontera 0°/360°.
    """

    def __init__(self) -> None:
        self._cells: dict[tuple[int, int], _Cell] = {}

    def __len__(self) -> int:
        return len(self._cells)

    def _cell(self, sol: int, hour: int, source: str) -> _Cell:
        key = (sol, hour)
        cell = self._cells.get(key)
        if cell is None:
            cell = self._cells[key] = _Cell()
        if source:
            cell.sources.add(source)
        return cell

    def add(
        self,
        sol: int,
        hour: int,
        source: str = "",
        *,
        temp_c: Optional[float] = None,
        pressure_pa: Optional[float] = None,
        wind_speed_mps: Optional[float] = None,
        wind_dir_deg: Optional[float] = None,
    ) -> None:
        if not 0 <= hour <= 23:
            return
        if temp_c is None and pressure_pa is None and wind_speed_mps is None and wind_dir_deg is None:
            return
        cell = self._cell(sol, hour, source)
        if temp_c is not None:
            cell.temp_sum += temp_c
            cell.temp_n += 1
        if pressure_pa is not None:
            cell.pressure_sum += pressure_pa
            cell.pressure_n += 1
        if wind_speed_mps is not None:
            cell.wind_speed_sum += wind_speed_mps
            cell.wind_speed_n += 1
        if wind_dir_deg is not None:
            rad = math.radians(wind_dir_deg)
            cell.wind_sin_sum += math.sin(rad)
            cell.wind_cos_sum += math.cos(rad)
            cell.wind_dir_n += 1

    def rows(self, mission_id: str, instrument_id: str) -> list[dict]:
        """Filas en unidades canónicas listas para ``normalize_row``."""
        out: list[dict] = []
        for (sol, hour) in sorted(self._cells):
            cell = self._cells[(sol, hour)]
            wind_dir: Optional[float] = None
            if cell.wind_dir_n:
                wind_dir = (math.degrees(math.atan2(cell.wind_sin_sum, cell.wind_cos_sum)) + 360.0) % 360.0
            out.append(
                {
                    "mission_id": mission_id,
                    "instrument_id": instrument_id,
                    "sol": sol,
                    "lmst": f"{hour:02d}:00",
                    "temp_c": (cell.temp_sum / cell.temp_n) if cell.temp_n else None,
                    "pressure_pa": (cell.pressure_sum / cell.pressure_n) if cell.pressure_n else None,
                    "wind_speed_mps": (cell.wind_speed_sum / cell.wind_speed_n) if cell.wind_speed_n else None,
                    "wind_dir_deg": wind_dir,
                    "source_file": ";".join(sorted(cell.sources)),
                }
            )
        return out
