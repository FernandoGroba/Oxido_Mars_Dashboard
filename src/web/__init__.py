"""Aplicación web de ÓXIDO (Flask): landing + dashboard + API JSON."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, jsonify, request

from src.config import DB_PATH

_MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")


def _parse_dt(value) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    text = str(value).strip()
    if not text:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            parsed = datetime.strptime(text.replace("Z", "+0000"), fmt)
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def format_number(value, decimals: int = 1) -> str:
    """Número en formato español: coma decimal, punto de millares, menos tipográfico."""
    if value is None or value == "":
        return "—"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    decimals = int(decimals)
    text = f"{number:,.{decimals}f}"
    text = text.replace(",", "\x00").replace(".", ",").replace("\x00", ".")
    return text.replace("-", "\u2212")


def format_date(value, style: str = "long") -> str:
    """Fecha legible en español a partir de ISO / datetime de SQLite (UTC)."""
    parsed = _parse_dt(value)
    if parsed is None:
        return "—"
    month = _MESES[parsed.month - 1]
    if style == "short":
        return f"{parsed.day} {month} {parsed.year}"
    return f"{parsed.day} {month} {parsed.year}, {parsed.hour:02d}:{parsed.minute:02d} UTC"


def format_bytes(value) -> str:
    try:
        size = float(value or 0)
    except (TypeError, ValueError):
        return "—"
    if size >= 1024 * 1024:
        return f"{format_number(size / (1024 * 1024), 1)} MB"
    if size >= 1024:
        return f"{format_number(size / 1024, 0)} kB"
    return f"{int(size)} B"


def create_app(db_path: str | Path | None = None, testing: bool = False) -> Flask:
    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.config["DB_PATH"] = str(db_path or DB_PATH)
    app.config["TESTING"] = testing
    app.json.ensure_ascii = False
    app.json.sort_keys = False
    app.add_template_filter(format_number, "num")
    app.add_template_filter(format_date, "fecha")
    app.add_template_filter(format_bytes, "bytes")

    from .routes import bp, close_db

    app.register_blueprint(bp)
    app.teardown_appcontext(close_db)

    @app.after_request
    def _headers(response):
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.errorhandler(404)
    def _not_found(_error):
        if request.path.startswith("/api/"):
            return jsonify({"error": "not_found", "message": "Recurso no encontrado"}), 404
        from flask import render_template

        return (
            render_template(
                "error.html",
                code=404,
                title="Señal perdida",
                message="Esta página no forma parte del boletín. Vuelve al parte diario o abre el panel.",
            ),
            404,
        )

    @app.errorhandler(500)
    def _server_error(_error):
        if request.path.startswith("/api/"):
            return jsonify({"error": "server_error", "message": "Error interno"}), 500
        from flask import render_template

        return (
            render_template(
                "error.html",
                code=500,
                title="Interferencia",
                message="Algo falló al preparar la respuesta. Inténtalo de nuevo en unos segundos.",
            ),
            500,
        )

    return app
