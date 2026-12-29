"""Descubrimiento de archivos en los directorios públicos de NASA PDS.

Los bundles PDS4 se publican como listados Apache; este módulo los recorre
para localizar, por misión y sol, los archivos exactos que necesita el MVP
(no se adivinan nombres: los nombres de REMS incluyen el SCLK y cambian).

El resultado es un plan de descarga: lista de ``RemoteFile``.
"""
from __future__ import annotations

import concurrent.futures as cf
import functools
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

from src.config import (
    CURATED_SOLS,
    INSIGHT_PS_URL,
    INSIGHT_TWINS_URL,
    MEDA_BUNDLE_URL,
    MISSIONS,
    REMS_BUNDLE_URL,
    USER_AGENT,
    all_curated_sols,
)

_ROW_RE = re.compile(
    r'<a href="([^"]+)">[^<]+</a></td><td[^>]*>([^<]*)</td><td[^>]*>([^<]*)</td>', re.IGNORECASE
)


@dataclass(frozen=True)
class DirEntry:
    name: str
    is_dir: bool
    last_modified: str = ""
    size: str = ""


@dataclass(frozen=True)
class RemoteFile:
    mission_id: str
    instrument_id: str
    sol: int
    product: str  # temperature | pressure | wind | weather | temperature_wind | label
    parser: str  # meda_ats | meda_ps | meda_ws | rems_modrdr | insight_twins | insight_ps | ""
    dataset: str  # código legible del producto PDS, p. ej. "MEDA · CAL_ATS"
    subset: str  # recent | wind | seasonal
    url: str
    filename: str
    role: str = "data"  # data | label
    last_modified: str = ""
    extra: dict = field(default_factory=dict)


def _http_get(url: str, timeout: int = 45) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def fetch_text(url: str) -> str:
    return _http_get(url).decode("utf-8", errors="replace")


def parse_listing(html: str) -> list[DirEntry]:
    """Extrae entradas de un listado Apache (nombre, si es directorio, fecha, tamaño)."""
    entries: list[DirEntry] = []
    for match in _ROW_RE.finditer(html):
        href = match.group(1).strip()
        modified = match.group(2).strip()
        size = match.group(3).strip()
        if not href or href.startswith("?") or href.startswith("/") or href.startswith("http"):
            continue
        if href in ("../",) or href.startswith("Parent"):
            continue
        entries.append(DirEntry(name=href, is_dir=href.endswith("/"), last_modified=modified, size=size))
    return entries


@functools.lru_cache(maxsize=512)
def list_dir(url: str) -> tuple[DirEntry, ...]:
    if not url.endswith("/"):
        url += "/"
    return tuple(parse_listing(fetch_text(url)))


def _join(base: str, name: str) -> str:
    return urllib.parse.urljoin(base if base.endswith("/") else base + "/", name)


def _sol_range(block_name: str) -> tuple[int, int] | None:
    match = re.search(r"(\d+)_(\d+)", block_name)
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))


def _block_for_sol(blocks: list[str], sol: int) -> str | None:
    for block in blocks:
        rng = _sol_range(block)
        if rng and rng[0] <= sol <= rng[1]:
            return block
    return None


# ---------------------------------------------------------------------------
# MEDA (Perseverance / Mars 2020)
# ---------------------------------------------------------------------------
@functools.lru_cache(maxsize=4)
def _meda_index(kind: str) -> dict[int, str]:
    """Mapa sol → URL del directorio del sol dentro de ``kind`` (derived/calibrated)."""
    base = f"{MEDA_BUNDLE_URL}{kind}/"
    blocks = [e.name.rstrip("/") for e in list_dir(base) if e.is_dir and e.name.startswith("sol_")]
    index: dict[int, str] = {}
    with cf.ThreadPoolExecutor(max_workers=8) as pool:
        listings = dict(zip(blocks, pool.map(lambda b: list_dir(f"{base}{b}/"), blocks)))
    for block, entries in listings.items():
        for entry in entries:
            if entry.is_dir and entry.name.startswith("sol_"):
                match = re.search(r"(\d+)", entry.name)
                if match:
                    index[int(match.group(1))] = f"{base}{block}/{entry.name}"
    return index


_MEDA_PRODUCT_BY_CODE = {
    "DER_PS": ("pressure", "meda_ps", "MEDA · DER_PS (presión derivada)"),
    "DER_WS": ("wind", "meda_ws", "MEDA · DER_WS (viento derivado)"),
    "CAL_ATS": ("temperature", "meda_ats", "MEDA · CAL_ATS (temperatura ATS)"),
}


def discover_meda(sol: int, subset: str, want_wind: bool) -> list[RemoteFile]:
    out: list[RemoteFile] = []
    needed_derived = {"DER_PS"} | ({"DER_WS"} if want_wind else set())
    wanted = {
        "data_derived_env": needed_derived,
        "data_calibrated_env": {"CAL_ATS"},
    }
    for kind, codes in wanted.items():
        index = _meda_index(kind)
        sol_dir = index.get(sol)
        if not sol_dir:
            continue
        entries = list_dir(sol_dir)
        for entry in entries:
            if entry.is_dir or not entry.name.upper().endswith(".CSV"):
                continue
            code = next((c for c in codes if f"_{c}_" in entry.name.upper()), None)
            if code is None:
                continue
            product, parser, dataset = _MEDA_PRODUCT_BY_CODE[code]
            out.append(
                RemoteFile(
                    mission_id="M2020",
                    instrument_id="MEDA",
                    sol=sol,
                    product=product,
                    parser=parser,
                    dataset=dataset,
                    subset=subset,
                    url=_join(sol_dir, entry.name),
                    filename=entry.name,
                    last_modified=entry.last_modified,
                )
            )
            label = next(
                (
                    e
                    for e in entries
                    if e.name.lower() == entry.name.lower().replace(".csv", ".xml")
                ),
                None,
            )
            if label:
                out.append(
                    RemoteFile(
                        mission_id="M2020",
                        instrument_id="MEDA",
                        sol=sol,
                        product="label",
                        parser="",
                        dataset=dataset,
                        subset=subset,
                        url=_join(sol_dir, label.name),
                        filename=label.name,
                        role="label",
                        last_modified=label.last_modified,
                    )
                )
    return out


# ---------------------------------------------------------------------------
# REMS (Curiosity / Mars Science Laboratory)
# ---------------------------------------------------------------------------
@functools.lru_cache(maxsize=2)
def _rems_blocks() -> tuple[str, ...]:
    base = f"{REMS_BUNDLE_URL}data_calibrated/"
    return tuple(e.name.rstrip("/") for e in list_dir(base) if e.is_dir and e.name.startswith("SOL_"))


def discover_rems(sol: int, subset: str) -> list[RemoteFile]:
    base = f"{REMS_BUNDLE_URL}data_calibrated/"
    block = _block_for_sol(list(_rems_blocks()), sol)
    if not block:
        return []
    block_url = f"{base}{block}/"
    sol_dir_name = f"SOL{sol:05d}"
    names = {e.name.rstrip("/") for e in list_dir(block_url) if e.is_dir}
    if sol_dir_name not in names:
        return []
    sol_url = f"{block_url}{sol_dir_name}/"
    entries = list_dir(sol_url)
    rmd = [e for e in entries if not e.is_dir and e.name.upper().endswith(".TAB") and f"RMD{sol:04d}" in e.name.upper()]
    if not rmd:
        return []
    data = rmd[0]
    out = [
        RemoteFile(
            mission_id="MSL",
            instrument_id="REMS",
            sol=sol,
            product="weather",
            parser="rems_modrdr",
            dataset="REMS · MOD RDR (temperatura, presión y viento)",
            subset=subset,
            url=_join(sol_url, data.name),
            filename=data.name,
            last_modified=data.last_modified,
        )
    ]
    label = next((e for e in entries if e.name.lower() == data.name.lower().replace(".tab", ".xml")), None)
    if label:
        out.append(
            RemoteFile(
                mission_id="MSL",
                instrument_id="REMS",
                sol=sol,
                product="label",
                parser="",
                dataset="REMS · MOD RDR (temperatura, presión y viento)",
                subset=subset,
                url=_join(sol_url, label.name),
                filename=label.name,
                role="label",
                last_modified=label.last_modified,
            )
        )
    return out


# ---------------------------------------------------------------------------
# InSight (APSS: TWINS + PS)
# ---------------------------------------------------------------------------
@functools.lru_cache(maxsize=4)
def _insight_blocks(kind: str) -> tuple[str, ...]:
    base = INSIGHT_TWINS_URL if kind == "twins" else INSIGHT_PS_URL
    return tuple(e.name.rstrip("/") for e in list_dir(base) if e.is_dir and e.name.startswith("sol_"))


def _insight_sol_files(kind: str, sol: int, pattern: str) -> tuple[str, list[DirEntry]]:
    base = INSIGHT_TWINS_URL if kind == "twins" else INSIGHT_PS_URL
    block = _block_for_sol(list(_insight_blocks(kind)), sol)
    if not block:
        return "", []
    block_url = f"{base}{block}/"
    regex = re.compile(pattern, re.IGNORECASE)
    return block_url, [e for e in list_dir(block_url) if not e.is_dir and regex.match(e.name)]


def discover_insight(sol: int, subset: str) -> list[RemoteFile]:
    out: list[RemoteFile] = []
    specs = [
        ("twins", rf"twins_model_{sol:04d}_\d+\.csv$", "temperature_wind", "insight_twins", "TWINS derived (temperatura y viento)"),
        ("ps", rf"ps_calib_{sol:04d}_\d+\.csv$", "pressure", "insight_ps", "PS calibrado (presión)"),
    ]
    for kind, pattern, product, parser, dataset in specs:
        block_url, files = _insight_sol_files(kind, sol, pattern)
        if not files:
            continue
        all_entries = list_dir(block_url)
        for entry in files:
            out.append(
                RemoteFile(
                    mission_id="InSight",
                    instrument_id="APSS",
                    sol=sol,
                    product=product,
                    parser=parser,
                    dataset=dataset,
                    subset=subset,
                    url=_join(block_url, entry.name),
                    filename=entry.name,
                    last_modified=entry.last_modified,
                )
            )
            label = next(
                (e for e in all_entries if e.name.lower() == entry.name.lower().replace(".csv", ".xml")), None
            )
            if label:
                out.append(
                    RemoteFile(
                        mission_id="InSight",
                        instrument_id="APSS",
                        sol=sol,
                        product="label",
                        parser="",
                        dataset=dataset,
                        subset=subset,
                        url=_join(block_url, label.name),
                        filename=label.name,
                        role="label",
                        last_modified=label.last_modified,
                    )
                )
    return out


# ---------------------------------------------------------------------------
# Plan de descarga
# ---------------------------------------------------------------------------
def build_plan(mission_ids: list[str] | None = None) -> list[RemoteFile]:
    """Construye el plan de descarga para las misiones seleccionadas."""
    selected = mission_ids or list(CURATED_SOLS.keys())
    plan: dict[str, RemoteFile] = {}

    def add(files: list[RemoteFile]) -> None:
        for remote in files:
            plan.setdefault(remote.url, remote)

    for mission_id in selected:
        groups = CURATED_SOLS.get(mission_id)
        if not groups:
            continue
        if mission_id == "M2020":
            wind_sols = set(groups.get("wind", []))
            for subset in ("recent", "wind", "seasonal"):
                for sol in groups.get(subset, []):
                    add(discover_meda(sol, subset, want_wind=(sol in wind_sols)))
        elif mission_id == "MSL":
            for subset in ("recent", "wind", "seasonal"):
                for sol in groups.get(subset, []):
                    add(discover_rems(sol, subset))
        elif mission_id == "InSight":
            for subset in ("recent",):
                for sol in groups.get(subset, []):
                    add(discover_insight(sol, subset))
    return sorted(plan.values(), key=lambda r: (r.mission_id, r.sol, r.role, r.parser, r.filename))


def plan_summary(plan: list[RemoteFile]) -> dict:
    """Resumen legible del plan (para logs y reportes)."""
    summary: dict[str, dict] = {}
    for remote in plan:
        info = summary.setdefault(
            remote.mission_id,
            {"files": 0, "data_files": 0, "labels": 0, "sols": set(), "products": set()},
        )
        info["files"] += 1
        if remote.role == "label":
            info["labels"] += 1
        else:
            info["data_files"] += 1
            info["sols"].add(remote.sol)
            info["products"].add(remote.dataset)
    for info in summary.values():
        info["sols"] = sorted(info["sols"])
        info["products"] = sorted(info["products"])
    return summary


__all__ = [
    "DirEntry",
    "RemoteFile",
    "build_plan",
    "discover_insight",
    "discover_meda",
    "discover_rems",
    "list_dir",
    "parse_listing",
    "plan_summary",
    "MISSIONS",
    "all_curated_sols",
]
