"""Descarga de archivos PDS a ``data/raw`` con trazabilidad SHA-256.

- Los archivos originales se guardan intactos en ``data/raw/<mission_id>/``.
- Cada descarga se registra en ``data/raw/manifest.json`` (URL, tamaño, SHA-256,
  fecha de descarga y fecha de modificación en PDS).
- Descargas concurrentes con reintentos; los archivos ya verificados se omiten.
"""
from __future__ import annotations

import concurrent.futures as cf
import hashlib
import json
import os
import threading
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable

from src.config import MANIFEST_PATH, RAW_DIR, USER_AGENT
from src.ingest.catalog import RemoteFile

CHUNK_SIZE = 128 * 1024
MAX_RETRIES = 3
_TIMEOUT = 120

ProgressFn = Callable[[str], None]


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256_of(path: str | Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_manifest(path: str | Path = MANIFEST_PATH) -> dict:
    manifest_path = Path(path)
    if not manifest_path.exists():
        return {}
    try:
        return json.loads(manifest_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def save_manifest(manifest: dict, path: str | Path = MANIFEST_PATH) -> None:
    manifest_path = Path(path)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = manifest_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    os.replace(tmp, manifest_path)


def raw_path_for(remote: RemoteFile, raw_dir: str | Path = RAW_DIR) -> Path:
    return Path(raw_dir) / remote.mission_id / remote.filename


def manifest_record(remote: RemoteFile, dest: Path, sha256: str, size: int, downloaded_at: str) -> dict:
    return {
        "mission_id": remote.mission_id,
        "instrument_id": remote.instrument_id,
        "sol": remote.sol,
        "product": remote.product,
        "parser": remote.parser,
        "dataset": remote.dataset,
        "subset": remote.subset,
        "role": remote.role,
        "filename": remote.filename,
        "url": remote.url,
        "last_modified": remote.last_modified,
        "sha256": sha256,
        "bytes": size,
        "downloaded_at": downloaded_at,
    }


def _fetch_to_file(url: str, tmp_path: Path, progress: Callable[[int], None] | None = None) -> tuple[str, int]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    digest = hashlib.sha256()
    size = 0
    with urllib.request.urlopen(request, timeout=_TIMEOUT) as response, open(tmp_path, "wb") as handle:
        while True:
            chunk = response.read(CHUNK_SIZE)
            if not chunk:
                break
            handle.write(chunk)
            digest.update(chunk)
            size += len(chunk)
            if progress:
                progress(size)
    return digest.hexdigest(), size


def download_file(
    remote: RemoteFile,
    raw_dir: str | Path = RAW_DIR,
    existing: dict | None = None,
    force: bool = False,
    progress: Callable[[int], None] | None = None,
) -> dict:
    """Descarga un archivo si no está ya verificado. Devuelve su registro de manifiesto."""
    dest = raw_path_for(remote, raw_dir)
    dest.parent.mkdir(parents=True, exist_ok=True)

    if dest.exists() and not force and existing and existing.get("sha256"):
        if existing.get("bytes") == dest.stat().st_size and sha256_of(dest) == existing["sha256"]:
            record = dict(existing)
            record["cached"] = True
            return record

    tmp_path = dest.with_name(dest.name + ".part")
    last_error: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            sha, size = _fetch_to_file(remote.url, tmp_path, progress)
            os.replace(tmp_path, dest)
            record = manifest_record(remote, dest, sha, size, utc_now())
            record["cached"] = False
            return record
        except Exception as exc:  # noqa: BLE001 - se reintenta cualquier fallo de red
            last_error = exc
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
            if attempt < MAX_RETRIES:
                time.sleep(2 * attempt)
    raise RuntimeError(f"No se pudo descargar {remote.url}: {last_error}")


def download_plan(
    plan: Iterable[RemoteFile],
    raw_dir: str | Path = RAW_DIR,
    manifest_path: str | Path = MANIFEST_PATH,
    workers: int = 8,
    force: bool = False,
    log: ProgressFn | None = None,
) -> list[dict]:
    """Descarga concurrente de un plan completo, actualizando el manifiesto."""
    files = list(plan)
    manifest = load_manifest(manifest_path)
    lock = threading.Lock()
    say = log or (lambda _msg: None)

    def task(remote: RemoteFile) -> dict:
        record = download_file(remote, raw_dir, manifest.get(remote.url), force=force)
        with lock:
            manifest[remote.url] = {k: v for k, v in record.items() if k != "cached"}
        return {"remote": remote, **record}

    results: list[dict] = []
    if not files:
        return results
    say(f"Descargando {len(files)} archivos con {workers} conexiones…")
    with cf.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(task, remote): remote for remote in files}
        done = 0
        for future in cf.as_completed(futures):
            remote = futures[future]
            done += 1
            try:
                record = future.result()
                state = "en caché" if record.get("cached") else f"{record['bytes'] / 1024:.0f} KB"
                results.append(record)
                if done % 3 == 0 or done == len(files) or not record.get("cached"):
                    say(f"  [{done:>2}/{len(files)}] {remote.mission_id} sol {remote.sol} · {remote.filename} ({state})")
            except Exception as exc:  # noqa: BLE001
                say(f"  [ERROR] {remote.mission_id} sol {remote.sol} · {remote.filename}: {exc}")
                raise
            finally:
                save_manifest(manifest, manifest_path)
    save_manifest(manifest, manifest_path)
    return results
