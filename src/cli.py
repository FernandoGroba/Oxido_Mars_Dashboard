"""CLI de ÓXIDO — orquestador ejecutable con ``python -m src.cli``.

Comandos:
    ingest   Descarga (o reutiliza) archivos PDS, normaliza y carga SQLite.
    status   Muestra el estado de la base de datos.
    serve    Arranca la web (landing + dashboard) con el servidor de Flask.
"""
from __future__ import annotations

import argparse
import json
import sys

from src.config import DB_PATH, MISSIONS
from src.pipeline import ingest, status


def _cmd_ingest(args: argparse.Namespace) -> int:
    report = ingest(
        missions=args.missions or None,
        workers=args.workers,
        force=args.force,
        reset=args.reset,
        skip_download=args.skip_download,
    )
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
    return 0


def _cmd_status(args: argparse.Namespace) -> int:
    data = status()
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2, default=str))
        return 0
    missions = data.get("missions") or {}
    if not missions:
        print("Base vacía. Ejecuta: python -m src.cli ingest")
        return 0
    print(f"Base: {data['db_path']}\n")
    for mission_id, info in missions.items():
        meta = MISSIONS.get(mission_id, {})
        ov = info["overview"]
        print(f"• {meta.get('rover', mission_id)} ({mission_id}/{meta.get('instrument_id', '?')})")
        print(f"    sols ingeridos : {info['sols']}")
        print(f"    lecturas       : {ov['readings']}  (OK {ov['qc_ok']} · DEGRADED {ov['qc_degraded']} · MISSING {ov['qc_missing']})")
        print(f"    temperatura    : {ov['temp_min']} … {ov['temp_max']} °C  (media {ov['temp_avg']})")
        print(f"    presión        : {ov['pressure_min']} … {ov['pressure_max']} Pa  (media {ov['pressure_avg']})")
        print(f"    viento         : máx {ov['wind_max']} m/s  (media {ov['wind_avg']})  dir. media {ov['wind_dir_mean']}°")
        print(f"    archivos PDS   : {ov['data_files']} de datos · {ov['data_bytes'] / 1e6:.1f} MB · PDS mod. {ov['latest_pds_modified']}")
        print()
    runs = data.get("recent_runs") or []
    if runs:
        last = runs[0]
        print(f"Última ingesta: {last['finished_at']} · {last['readings_upserted']} lecturas · {last['notes']}")
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    from app import create_app

    app = create_app()
    app.run(host=args.host, port=args.port, debug=args.debug)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m src.cli", description="ÓXIDO · MVP meteorológico de Marte")
    sub = parser.add_subparsers(dest="command", required=True)

    p_ingest = sub.add_parser("ingest", help="Descarga PDS, normaliza y carga SQLite")
    p_ingest.add_argument(
        "--missions",
        nargs="+",
        choices=list(MISSIONS.keys()),
        help="Misiones a ingerir (por defecto: todas)",
    )
    p_ingest.add_argument("--workers", type=int, default=8, help="Descargas concurrentes (por defecto 8)")
    p_ingest.add_argument("--force", action="store_true", help="Volver a descargar aunque el SHA-256 coincida")
    p_ingest.add_argument("--reset", action="store_true", help="Borrar las lecturas de la misión antes de insertar")
    p_ingest.add_argument("--skip-download", action="store_true", help="No descargar; usar solo data/raw existente")
    p_ingest.add_argument("--json", action="store_true", help="Imprimir el reporte JSON completo")
    p_ingest.set_defaults(func=_cmd_ingest)

    p_status = sub.add_parser("status", help="Estado de la base de datos")
    p_status.add_argument("--json", action="store_true")
    p_status.set_defaults(func=_cmd_status)

    p_serve = sub.add_parser("serve", help="Arrancar landing + dashboard")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=5000)
    p_serve.add_argument("--debug", action="store_true")
    p_serve.set_defaults(func=_cmd_serve)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        code = args.func(args)
    except KeyboardInterrupt:
        print("\nInterrumpido por el usuario.")
        code = 130
    sys.exit(code)


if __name__ == "__main__":
    main()
