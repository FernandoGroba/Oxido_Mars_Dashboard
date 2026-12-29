"""Rutas web y API JSON de ÓXIDO."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from flask import Blueprint, current_app, g, jsonify, render_template, request

from src.config import MISSIONS
from src.storage.db import MarsWeatherDB

bp = Blueprint("main", __name__)

MISSION_ORDER = ("M2020", "MSL", "InSight")

META_KEYS = (
    "id",
    "rover",
    "mission",
    "instrument",
    "instrument_id",
    "instrument_long",
    "site",
    "coords",
    "landed",
    "status",
    "color",
    "color_soft",
    "ink_color",
    "bundle_url",
    "bundle_name",
    "release",
    "doi",
    "doi_url",
    "note",
    "csv_columns",
)

VARIABLE_DEFS = (
    {
        "key": "temp",
        "field": "temp_c",
        "name": "Temperatura atmosférica",
        "unit": "°C",
        "decimals": 1,
        "desc": "El aire junto al mástil del rover. En Marte oscila decenas de grados entre el mediodía y la madrugada.",
        "sensors": "MEDA ATS · REMS AMBIENT_TEMP · InSight TWINS",
    },
    {
        "key": "pressure",
        "field": "pressure_pa",
        "name": "Presión atmosférica",
        "unit": "Pa",
        "decimals": 1,
        "desc": "Una atmósfera fina, menos del 1 % de la terrestre, que respira cada día con la marea térmica.",
        "sensors": "MEDA PS · REMS PRESSURE · InSight PS",
    },
    {
        "key": "wind",
        "field": "wind_speed_mps",
        "name": "Velocidad del viento",
        "unit": "m/s",
        "decimals": 1,
        "desc": "Brisas y rachas que levantan polvo. MEDA solo publica viento derivado para los sols 36–315.",
        "sensors": "MEDA WS · REMS · InSight TWINS",
    },
    {
        "key": "wind_dir",
        "field": "wind_dir_deg",
        "name": "Dirección del viento",
        "unit": "°",
        "decimals": 0,
        "desc": "De dónde sopla, en grados desde el norte y en sentido horario. Los promedios usan media circular.",
        "sensors": "MEDA WS · REMS · InSight TWINS",
    },
)


# ---------------------------------------------------------------------------
# Base de datos por petición
# ---------------------------------------------------------------------------
def get_db() -> MarsWeatherDB:
    if "db" not in g:
        g.db = MarsWeatherDB(current_app.config["DB_PATH"], readonly=True)
    return g.db


def close_db(_exc=None) -> None:
    """Cierra la conexión SQLite de la petición (registrado como teardown en la app)."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


# ---------------------------------------------------------------------------
# Constructores de payload
# ---------------------------------------------------------------------------
def _meta(mission_id: str) -> dict:
    meta = MISSIONS[mission_id]
    return {key: meta.get(key) for key in META_KEYS}


def _mission_bundle(db: MarsWeatherDB, mission_id: str, with_sols: bool = False) -> dict:
    meta = _meta(mission_id)
    overview = None
    latest = None
    sols: list[dict] = []
    try:
        overview = db.mission_overview(mission_id)
        if overview is not None:
            sols = db.sol_summaries(mission_id)
            latest = db.latest_snapshot(mission_id)
    except sqlite3.OperationalError:
        overview = None
    payload = {
        "id": mission_id,
        "meta": meta,
        "has_data": overview is not None,
        "overview": overview,
        "latest": latest,
        "sols": sols if with_sols else [s["sol"] for s in sols],
    }
    return payload


def _build_totals(bundles: list[dict]) -> dict:
    with_data = [b for b in bundles if b["has_data"]]
    return {
        "missions_total": len(bundles),
        "missions_with_data": len(with_data),
        "readings": sum(b["overview"]["readings"] for b in with_data),
        "sols": sum(b["overview"]["sols"] for b in with_data),
        "data_files": sum(b["overview"]["data_files"] or 0 for b in with_data),
        "data_bytes": sum(b["overview"]["data_bytes"] or 0 for b in with_data),
        "first_sol": min((b["overview"]["first_sol"] for b in with_data), default=None),
        "last_sol": max((b["overview"]["last_sol"] for b in with_data), default=None),
    }


def _build_variables(bundles: list[dict]) -> list[dict]:
    with_data = [b for b in bundles if b["has_data"]]
    out = []
    for spec in VARIABLE_DEFS:
        key = spec["key"]
        observed_min = None
        observed_max = None
        missions_with = []
        for bundle in with_data:
            ov = bundle["overview"]
            if key == "temp":
                lo, hi = ov.get("temp_min"), ov.get("temp_max")
            elif key == "pressure":
                lo, hi = ov.get("pressure_min"), ov.get("pressure_max")
            elif key == "wind":
                lo, hi = ov.get("wind_min"), ov.get("wind_max")
            else:
                lo, hi = 0.0, 360.0
            if key == "wind_dir":
                has = ov.get("wind_dir_mean") is not None
            else:
                has = lo is not None and hi is not None
            if not has:
                continue
            missions_with.append({"id": bundle["id"], "rover": bundle["meta"]["rover"], "color": bundle["meta"]["color"]})
            if key == "wind_dir":
                continue
            observed_min = lo if observed_min is None else min(observed_min, lo)
            observed_max = hi if observed_max is None else max(observed_max, hi)
        entry = dict(spec)
        entry["observed_min"] = observed_min
        entry["observed_max"] = observed_max
        entry["missions"] = missions_with
        out.append(entry)
    return out


def _hero_context(db: MarsWeatherDB, featured: dict | None) -> dict | None:
    """Sol destacado de portada: el último con temperatura, presión y viento válidos.

    Así la portada enseña un ciclo diurno completo (24 h) en lugar de un sol
    reciente sin viento derivado. Si ningún sol tiene las tres variables, cae
    al último sol ingerido.
    """
    if not featured:
        return None
    summaries = db.sol_summaries(featured["id"])
    if not summaries:
        return None
    chosen = None
    for summary in summaries:
        if (summary.get("temp_hours") or 0) > 0 and (summary.get("pressure_hours") or 0) > 0 and (summary.get("wind_hours") or 0) > 0:
            chosen = summary
    if chosen is None:
        chosen = summaries[-1]
    readings = db.sol_readings(featured["id"], chosen["sol"])
    index = next((i for i, s in enumerate(summaries) if s["sol"] == chosen["sol"]), 0)
    return {
        "mission": featured["id"],
        "meta": featured["meta"],
        "sol": chosen["sol"],
        "summary": chosen,
        "readings": readings,
        "sols": summaries,
        "index": index,
    }


def _landing_context(db: MarsWeatherDB) -> dict:
    bundles = [_mission_bundle(db, mid) for mid in MISSION_ORDER]
    with_data = [b for b in bundles if b["has_data"]]
    featured = next((b for b in with_data if b["id"] == "M2020"), with_data[0] if with_data else None)
    featured_series: list[dict] = []
    featured_note = ""
    if featured is not None:
        sol = featured["latest"]["sol"]
        readings = db.sol_readings(featured["id"], sol)
        featured_series = [
            {
                "h": int(r["lmst"][:2]),
                "t": r["temp_c"],
                "p": r["pressure_pa"],
                "w": r["wind_speed_mps"],
            }
            for r in readings
        ]
        featured_note = f"Media horaria · {featured['meta']['instrument']} · Sol {sol}"
    latest_modified = [b["overview"].get("latest_pds_modified") for b in with_data if b["overview"].get("latest_pds_modified")]
    return {
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "missions": bundles,
        "totals": _build_totals(bundles),
        "variables": _build_variables(bundles),
        "featured": featured,
        "featured_series": featured_series,
        "featured_note": featured_note,
        "hero": _hero_context(db, featured),
        "latest_pds_modified": max(latest_modified) if latest_modified else None,
        "has_data": bool(with_data),
        "runs": db.recent_runs(1) if with_data else [],
    }


# ---------------------------------------------------------------------------
# Páginas
# ---------------------------------------------------------------------------
@bp.get("/")
def landing():
    db = get_db()
    try:
        context = _landing_context(db)
    except sqlite3.Error:
        context = {
            "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            "missions": [],
            "totals": {"missions_total": len(MISSION_ORDER), "missions_with_data": 0, "readings": 0, "sols": 0, "data_files": 0, "data_bytes": 0},
            "variables": [],
            "featured": None,
            "featured_series": [],
            "featured_note": "",
            "hero": None,
            "latest_pds_modified": None,
            "has_data": False,
            "runs": [],
        }
    return render_template("landing.html", **context)


@bp.get("/dashboard")
@bp.get("/panel")
def dashboard():
    db = get_db()
    bundles = []
    for mid in MISSION_ORDER:
        try:
            bundles.append(_mission_bundle(db, mid))
        except sqlite3.Error:
            bundles.append({"id": mid, "meta": _meta(mid), "has_data": False, "overview": None, "latest": None, "sols": []})
    requested = request.args.get("mision") or request.args.get("mission")
    available = [b for b in bundles if b["has_data"]]
    default_mission = requested if any(b["id"] == requested for b in available) else (available[0]["id"] if available else None)
    initial = {
        "missions": bundles,
        "default_mission": default_mission,
        "requested_sol": request.args.get("sol", type=int),
        "api_base": "/api",
    }
    return render_template("dashboard.html", initial=initial, has_data=bool(available))


# ---------------------------------------------------------------------------
# API JSON
# ---------------------------------------------------------------------------
@bp.get("/api/health")
def api_health():
    db = get_db()
    return jsonify(
        {
            "status": "ok",
            "db": str(db.db_path.name),
            "counts": db.table_counts(),
            "missions": db.list_missions(),
        }
    )


@bp.get("/api/missions")
def api_missions():
    db = get_db()
    bundles = [_mission_bundle(db, mid) for mid in MISSION_ORDER]
    return jsonify(
        {
            "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            "missions": bundles,
            "totals": _build_totals(bundles),
        }
    )


@bp.get("/api/overview")
def api_overview():
    db = get_db()
    bundles = [_mission_bundle(db, mid) for mid in MISSION_ORDER]
    return jsonify(
        {
            "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            "missions": bundles,
            "totals": _build_totals(bundles),
            "variables": _build_variables(bundles),
        }
    )


@bp.get("/api/missions/<mission_id>")
def api_mission_detail(mission_id: str):
    if mission_id not in MISSIONS:
        return jsonify({"error": "mission_not_found", "message": f"Misión desconocida: {mission_id}"}), 404
    db = get_db()
    payload = _mission_bundle(db, mission_id, with_sols=True)
    return jsonify(payload)


@bp.get("/api/missions/<mission_id>/sols")
def api_mission_sols(mission_id: str):
    if mission_id not in MISSIONS:
        return jsonify({"error": "mission_not_found", "message": f"Misión desconocida: {mission_id}"}), 404
    db = get_db()
    sols = db.sol_summaries(mission_id)
    return jsonify({"mission_id": mission_id, "sols": sols})


@bp.get("/api/missions/<mission_id>/sols/<int:sol>")
def api_mission_sol(mission_id: str, sol: int):
    if mission_id not in MISSIONS:
        return jsonify({"error": "mission_not_found", "message": f"Misión desconocida: {mission_id}"}), 404
    db = get_db()
    readings = db.sol_readings(mission_id, sol)
    if not readings:
        return jsonify({"error": "sol_not_found", "message": f"No hay lecturas ingeridas para {mission_id} en el sol {sol}"}), 404
    summaries = db.sol_summaries(mission_id)
    sols = [s["sol"] for s in summaries]
    summary = next((s for s in summaries if s["sol"] == sol), None)
    idx = sols.index(sol) if sol in sols else None
    payload = {
        "mission_id": mission_id,
        "sol": sol,
        "summary": summary,
        "readings": readings,
        "prev_sol": sols[idx - 1] if idx is not None and idx > 0 else None,
        "next_sol": sols[idx + 1] if idx is not None and idx + 1 < len(sols) else None,
    }
    return jsonify(payload)


@bp.get("/api/missions/<mission_id>/trend")
def api_mission_trend(mission_id: str):
    if mission_id not in MISSIONS:
        return jsonify({"error": "mission_not_found", "message": f"Misión desconocida: {mission_id}"}), 404
    db = get_db()
    return jsonify({"mission_id": mission_id, "points": db.sol_summaries(mission_id)})


@bp.get("/api/missions/<mission_id>/sources")
def api_mission_sources(mission_id: str):
    if mission_id not in MISSIONS:
        return jsonify({"error": "mission_not_found", "message": f"Misión desconocida: {mission_id}"}), 404
    db = get_db()
    sol = request.args.get("sol", type=int)
    sources = db.list_sources(mission_id)
    if sol is not None:
        sources = [s for s in sources if s.get("sol") == sol]
    return jsonify({"mission_id": mission_id, "sol": sol, "sources": sources})


@bp.get("/api/sources")
def api_sources():
    db = get_db()
    mission_id = request.args.get("mission")
    if mission_id and mission_id not in MISSIONS:
        return jsonify({"error": "mission_not_found", "message": f"Misión desconocida: {mission_id}"}), 404
    return jsonify({"sources": db.list_sources(mission_id)})
