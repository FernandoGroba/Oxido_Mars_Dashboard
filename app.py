"""Punto de entrada web de ÓXIDO.

Uso:
    python app.py                      # http://127.0.0.1:5000
    flask --app app run --port 5000
    python -m src.cli serve --port 5000
"""
from __future__ import annotations

import os

from src.web import create_app

app = create_app()


if __name__ == "__main__":
    host = os.environ.get("OXIDO_HOST", "127.0.0.1")
    port = int(os.environ.get("OXIDO_PORT", "5000"))
    debug = os.environ.get("OXIDO_DEBUG", "0") == "1"
    app.run(host=host, port=port, debug=debug)
