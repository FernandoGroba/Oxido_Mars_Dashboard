"""Configuración central de ÓXIDO — MVP meteorológico de Marte.

Rutas del proyecto, rangos físicos de validación, catálogo de misiones y
selección curada de sols que se ingieren desde NASA PDS (PDS4).
"""
from __future__ import annotations

from pathlib import Path

# ---------------------------------------------------------------------------
# Rutas
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
DB_PATH = DATA_DIR / "mars_mvp.sqlite"
MANIFEST_PATH = RAW_DIR / "manifest.json"
INGEST_REPORT_PATH = PROCESSED_DIR / "ingest_report.json"

# ---------------------------------------------------------------------------
# Fuentes (NASA PDS — Planetary Atmospheres Node, NMSU)
# ---------------------------------------------------------------------------
PDS_HOST = "https://atmos.nmsu.edu"
USER_AGENT = "OxidoMars/1.0 (proyecto open-data; contacto local)"

MEDA_BUNDLE_URL = f"{PDS_HOST}/PDS/data/PDS4/Mars2020/mars2020_meda/"
REMS_BUNDLE_URL = f"{PDS_HOST}/PDS/data/PDS4/msl_rems_bundle/"
INSIGHT_TWINS_URL = f"{PDS_HOST}/PDS/data/PDS4/InSight/twins_bundle/data_derived/"
INSIGHT_PS_URL = f"{PDS_HOST}/PDS/data/PDS4/InSight/ps_bundle/data_calibrated/"

# ---------------------------------------------------------------------------
# Validación (rangos físicos) y centinelas
# ---------------------------------------------------------------------------
VALIDATION_RANGES: dict[str, tuple[float, float]] = {
    "temp_c": (-130.0, 40.0),
    "pressure_pa": (100.0, 1500.0),
    "wind_speed_mps": (0.0, 60.0),
    "wind_dir_deg": (0.0, 360.0),
}

# Valores usados por los equipos de misión para "sin dato".
SENTINEL_VALUES: tuple[float, ...] = (
    -999.0,
    -9999.0,
    999999999.0,
    999999.0,
    99999.0,
)

# Conversión de temperaturas de los productos PDS (Kelvin) a °C.
KELVIN_OFFSET = 273.15

# ---------------------------------------------------------------------------
# Catálogo de misiones (modelado multi-misión desde el día 1)
# ---------------------------------------------------------------------------
MISSIONS: dict[str, dict] = {
    "M2020": {
        "id": "M2020",
        "rover": "Perseverance",
        "mission": "Mars 2020",
        "instrument_id": "MEDA",
        "instrument": "MEDA",
        "instrument_long": "Mars Environmental Dynamics Analyzer",
        "site": "Cráter Jezero",
        "coords": "18,44° N · 77,45° E",
        "landed": "2021-02-18",
        "status": "Activa",
        "color": "#f2a516",
        "color_soft": "#f6c453",
        "ink_color": "#ffc36b",
        "bundle_url": MEDA_BUNDLE_URL,
        "bundle_name": "mars2020_meda · PDS4 v6.0",
        "release": "Archivos PDS modificados el 8 dic 2026 · datos hasta el sol 1979",
        "doi": "10.17189/1522849",
        "doi_url": "https://doi.org/10.17189/1522849",
        "note": "Atmósfera de Jezero: temperatura ATS, presión derivada y viento (solo sols 36–315).",
        "csv_columns": {
            "temp": "CAL_ATS · ATS_LOCAL_TEMP1…5 (K)",
            "pressure": "DER_PS · PRESSURE (Pa)",
            "wind": "DER_WS · HORIZONTAL_WIND_SPEED / WIND_DIRECTION",
        },
    },
    "MSL": {
        "id": "MSL",
        "rover": "Curiosity",
        "mission": "Mars Science Laboratory",
        "instrument_id": "REMS",
        "instrument": "REMS",
        "instrument_long": "Rover Environmental Monitoring Station",
        "site": "Cráter Gale · Aeolis Mons",
        "coords": "5,40° S · 137,80° E",
        "landed": "2012-08-06",
        "status": "Activa",
        "color": "#22b3a4",
        "color_soft": "#5fd3c4",
        "ink_color": "#62e3d3",
        "bundle_url": REMS_BUNDLE_URL,
        "bundle_name": "msl_rems · PDS4 v1.0",
        "release": "Archivos PDS modificados en 2026 · datos hasta el sol 4967",
        "doi": "10.17189/vwva-ms24",
        "doi_url": "https://doi.org/10.17189/vwva-ms24",
        "note": "Serie más larga: más de 4.900 sols midiendo temperatura y presión en Gale; el viento aparece en sols concretos.",
        "csv_columns": {
            "temp": "MOD RDR · AMBIENT_TEMP (K)",
            "pressure": "MOD RDR · PRESSURE (Pa)",
            "wind": "MOD RDR · HORIZONTAL_WIND_SPEED / WIND_DIRECTION",
        },
    },
    "InSight": {
        "id": "InSight",
        "rover": "InSight",
        "mission": "InSight Mars Lander",
        "instrument_id": "APSS",
        "instrument": "APSS",
        "instrument_long": "Auxiliary Payload Sensor Suite (TWINS + PS)",
        "site": "Elysium Planitia",
        "coords": "4,50° N · 135,62° E",
        "landed": "2018-11-26",
        "status": "Finalizada (dic 2022)",
        "color": "#a48eff",
        "color_soft": "#b3a0ff",
        "ink_color": "#c3b2ff",
        "bundle_url": f"{PDS_HOST}/PDS/data/PDS4/InSight/",
        "bundle_name": "insight twins + ps · PDS4",
        "release": "Archivos PDS modificados en 2023 · datos hasta el sol 1333",
        "doi": "10.17189/1518950",
        "doi_url": "https://doi.org/10.17189/1518950",
        "note": "Referencia histórica y comparación: sensor TWINS (temperatura y viento) y barómetro PS.",
        "csv_columns": {
            "temp": "TWINS derived · BMY_AIR_TEMP (K)",
            "pressure": "PS calibrado · PRESSURE (Pa)",
            "wind": "TWINS derived · HORIZONTAL_WIND_SPEED / WIND_DIRECTION",
        },
    },
}

# ---------------------------------------------------------------------------
# Selección curada de sols por misión
# ---------------------------------------------------------------------------
# El bundle MEDA publica ~4 TB de datos de alta cadencia; para el MVP se
# ingiere una ventana reciente (ciclo diurno), una ventana con viento y una
# muestra distribuida a lo largo de la misión (tendencia estacional).
CURATED_SOLS: dict[str, dict[str, list[int]]] = {
    "M2020": {
        "recent": [1977, 1978, 1979],
        "wind": [301, 305, 310],
        "seasonal": [200, 500, 1100, 1700],
    },
    "MSL": {
        "recent": [4965, 4966, 4967],
        "wind": [100, 400, 700],
        "seasonal": [1, 500, 2500],
    },
    "InSight": {
        "recent": [939, 965, 1333],
    },
}

# Nombres legibles de los productos descargados.
PRODUCT_LABELS: dict[str, str] = {
    "temperature": "Temperatura",
    "pressure": "Presión",
    "wind": "Viento",
    "weather": "Paquete meteorológico (MOD RDR)",
    "temperature_wind": "TWINS (temperatura y viento)",
    "label": "Etiqueta PDS4 (metadatos)",
}


def all_curated_sols(mission_id: str) -> list[int]:
    """Lista ordenada y sin duplicados de sols seleccionados para una misión."""
    groups = CURATED_SOLS.get(mission_id, {})
    return sorted({sol for sols in groups.values() for sol in sols})
