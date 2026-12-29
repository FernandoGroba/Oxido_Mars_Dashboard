# ÓXIDO — Boletín meteorológico de Marte

Landing page y panel de datos para explorar telemetría meteorológica real de Marte: **temperatura (°C)**, **presión (Pa)**, **velocidad de viento (m/s)** y **dirección de viento (0–360°)**.

Los datos salen de archivos abiertos del **Planetary Data System (NASA PDS / Atmospheres Node)**. No hay streaming ni descarga en tiempo real: el proyecto descarga archivos publicados, los guarda intactos en `data/raw/`, los resume en franjas horarias LMST y los sirve desde una base SQLite local.

## Qué incluye

- **Landing** (`/`): portada con la última lectura de Perseverance, qué se mide, las tres misiones, panorama del cráter Jezero, explicación del ciclo diurno con gráfica real, método, capas de frescura, fuentes con DOI y pie.
- **Panel** (`/dashboard`): selector de misión, sol y gráficas del ciclo diurno (temperatura, presión, viento y rosa de viento), evolución entre sols, tabla horaria, archivos PDS por sol y comparativa entre misiones. Estado en la URL: `/dashboard?mision=MSL&sol=700`.
- **CLI** (`python -m src.cli`): `ingest`, `status` y `serve`.
- **API JSON** propia (solo lectura) que alimenta la web.

Stack: Python 3.15 + Flask 3.1.3 + SQLite + Jinja + JavaScript sin dependencias + SVG hecho a mano. Sin npm, sin build, sin ORM.

## Datos ingeridos

| Misión | Instrumento | Fuente PDS4 (Atmospheres Node) | DOI | Sols | Lecturas horarias | Archivos de datos |
| --- | --- | --- | --- | --- | --- | --- |
| Perseverance (`M2020`) | MEDA | `mars2020_meda` (CAL_ATS, DER_PS, DER_WS) | [10.17189/1522849](https://doi.org/10.17189/1522849) | 10 | 239 | 23 |
| Curiosity (`MSL`) | REMS | `msl_rems_bundle` (MOD RDR) | [10.17189/vwva-ms24](https://doi.org/10.17189/vwva-ms24) | 9 | 193 | 9 |
| InSight (`InSight`) | APSS (TWINS + PS) | `twins_bundle` y `ps_bundle` | [10.17189/1518950](https://doi.org/10.17189/1518950) | 3 | 13 | 5 |

Total actual: **22 sols, 445 lecturas horarias, 37 archivos de datos** (≈177 MB, más sus 37 etiquetas PDS4). InSight se agrupa bajo `mission_id="InSight"` e `instrument_id="APSS"` (TWINS + PS).

La selección de sols es **curada** y está en `src/config.py` (`CURATED_SOLS`): una ventana reciente, otra con viento y una muestra repartida a lo largo de la misión. No es una serie continua y la web lo dice en cada vista.

## Puesta en marcha

Requisitos: Python 3.10 o superior (desarrollado y probado con 3.15.2). La base de muestra (`data/mars_mvp.sqlite`, 22 sols y 445 lecturas) viene incluida en el repositorio, así que se puede arrancar directamente. Los archivos PDS crudos (`data/raw/`, ≈169 MB) no se versionan: se regeneran con `python -m src.cli ingest`.

```powershell
# 0. Clonar el repositorio (la base de muestra ya viene dentro)
git clone https://github.com/FernandoGroba/Oxido_Mars_Dashboard.git
cd Oxido_Mars_Dashboard

# 1. Entorno virtual e instalación (solo Flask)
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt

# 2. (Opcional) regenerar datos desde PDS; tarda unos minutos la primera vez
.\.venv\Scripts\python -m src.cli ingest

# 3. Arrancar la web
.\.venv\Scripts\python app.py
# o bien
.\.venv\Scripts\python -m src.cli serve --port 5000
```

Abrir <http://127.0.0.1:5000> (landing) o <http://127.0.0.1:5000/dashboard> (panel).

## Comandos

```powershell
python -m src.cli ingest                      # descarga lo que falte, normaliza y hace UPSERT
python -m src.cli ingest --skip-download      # usa solo lo que ya está en data/raw
python -m src.cli ingest --missions MSL       # solo una misión (M2020, MSL, InSight)
python -m src.cli ingest --reset              # borra las lecturas de la misión antes de insertar
python -m src.cli ingest --force              # vuelve a descargar aunque el SHA-256 coincida
python -m src.cli ingest --json               # reporte completo en JSON
python -m src.cli status                      # estado de la base por misión
python -m src.cli serve --port 5000           # servidor de desarrollo de Flask
python -m unittest discover -s tests -v       # tests (17)
```

Variables de entorno para `app.py`: `OXIDO_HOST` (por defecto `127.0.0.1`), `OXIDO_PORT` (`5000`), `OXIDO_DEBUG` (`0`).

## Cómo funciona la ingesta

1. **Catálogo** (`src/ingest/catalog.py`): consulta las carpetas PDS de cada bundle y descubre URL, tamaño, fecha de modificación y producto de archivos y etiquetas. No se usa `api.nasa.gov` (Mars Rover API).
2. **Descarga** (`src/ingest/downloader.py`): guarda los archivos tal cual en `data/raw/<misión>/`, verifica SHA-256 y registra URL, tamaño, fechas y hash en `data/raw/manifest.json`. Reutiliza lo ya descargado si el hash coincide.
3. **Adaptadores** (`src/ingest/meda_loader.py`, `rems_loader.py`, `insight_loader.py`): leen las columnas documentadas en las etiquetas PDS4 (temperaturas en kelvin, presión en Pa) y agregan la alta cadencia en **bins horarios LMST** (`00:00` … `23:00`).
   - Media aritmética de los valores válidos por hora.
   - Dirección de viento: **media circular** con vectores unitarios (350° y 10° dan 0°, no 180°).
   - `source_file`: nombres de los archivos PDS que alimentaron esa hora, separados por `;`.
4. **Normalización y QC** (`src/transform/normalizer.py`): convierte K a °C, descarta centinelas (`-999`, `-9999`, `999999999`, …) y valores fuera de rango físico (`VALIDATION_RANGES`), y asigna `qc_flag`:
   - `OK`: temperatura, presión, velocidad y dirección de viento válidas.
   - `DEGRADED`: temperatura y presión válidas, viento ausente.
   - `MISSING`: falta temperatura o presión (no se rellena con estimaciones).
5. **SQLite** (`src/storage/db.py`): UPSERT idempotente sobre la clave única `(mission_id, instrument_id, sol, lmst)`. Registra los archivos usados en `ingest_sources` y cada ejecución en `ingest_runs`. Exporta `data/processed/hourly_readings.csv` e `ingest_report.json` (este último refleja la última ejecución de `ingest`).

La base resultante es `data/mars_mvp.sqlite`.

## Modelo de datos

- `mars_weather`: `mission_id`, `instrument_id`, `sol`, `lmst`, `temp_c`, `pressure_pa`, `wind_speed_mps`, `wind_dir_deg`, `qc_flag`, `source_file`, `updated_at`. Única por `(mission_id, instrument_id, sol, lmst)`.
- `ingest_sources`: un registro por archivo PDS (datos o etiqueta) con `sol`, `product`, `dataset`, `role`, `subset`, `file_name`, `source_url`, `sha256`, `bytes`, `downloaded_at`, `last_modified`. Única por `(mission_id, file_name)`.
- `ingest_runs`: auditoría de cada ingesta (`started_at`, `finished_at`, `missions`, `files_downloaded`, `readings_upserted`, `notes`).

## API JSON

| Método y ruta | Contenido |
| --- | --- |
| `GET /api/health` | Estado y conteos de la base |
| `GET /api/missions` | Catálogo de misiones |
| `GET /api/overview` | Resumen por misión: metadatos, totales, sols y última lectura |
| `GET /api/missions/<id>` | Detalle de una misión (metadatos, resumen, sols, última lectura) |
| `GET /api/missions/<id>/sols` | Resúmenes por sol (media, mín/máx, horas con dato, QC) |
| `GET /api/missions/<id>/sols/<sol>` | Lecturas horarias del sol, huecos (`temp_hours`, `pressure_hours`, `wind_hours`, `wind_min`), vecinos y resumen |
| `GET /api/missions/<id>/trend` | Serie entre sols para la gráfica de tendencia |
| `GET /api/missions/<id>/sources?sol=N` | Archivos PDS del sol (URL original, hash, tamaño, fechas) |
| `GET /api/sources` | Todos los archivos registrados |

Misiones disponibles: `M2020`, `MSL`, `InSight`. Un id o sol inexistente devuelve `404` con JSON `{"error": ...}`.

## Web

- **Plantillas** (`src/web/templates/`): `landing.html`, `dashboard.html`, `base.html`, `error.html`. La landing se renderiza completa en servidor; el panel sirve el estado inicial y lo hidrata JavaScript.
- **JS** (`src/web/static/js/`): `charts.js` (librería propia de SVG: líneas, barras con flecha de dirección, rosa de viento, small multiples, tooltip compartido), `landing.js` y `dashboard.js` (estado, pestañas de misión con teclado, chips de sol, flechas anterior/siguiente, historial y URL).
- **CSS** (`src/web/static/css/styles.css`): sin frameworks; fuentes locales Bricolage Grotesque, Archivo y DM Mono en `static/fonts/`. Colores por misión: M2020 ámbar `#f2a516`, MSL verde azulado `#22b3a4`, InSight violeta `#a48eff`.
- **Imágenes** (`static/img/`): panorama de Jezero (PIA23727) y Marte desde Viking 1 (PIA00407), NASA/JPL-Caltech.

El servidor solo lee la base: si un dato no está ingerido, no aparece.

## Capas de frescura

La web separa siempre tres capas que no se mezclan:

- `TELEMETRY LINK`: sin enlace en vivo; se lee la última copia ingerida desde PDS.
- `ORBITAL MODEL`: no se usa; ningún modelo orbital, reanálisis ni pronóstico alimenta las cifras.
- `LATEST RELEASE`: fecha de modificación en PDS, última ingesta y último sol disponible.

## Tests

```powershell
python -m unittest discover -s tests -v
```

`tests/test_normalizer.py` cubre rangos físicos, centinelas, conversión de temperatura, media circular y asignación de `qc_flag`.

## Estructura

```text
Mars/
├── app.py                      # entrada Flask (create_app)
├── requirements.txt
├── .gitignore
├── data/
│   ├── mars_mvp.sqlite         # base de muestra versionada (22 sols, 445 lecturas)
│   ├── raw/                    # no versionado: archivos PDS intactos + manifest.json (lo crea `ingest`)
│   └── processed/              # no versionado: hourly_readings.csv, ingest_report.json (lo crea `ingest`)
├── src/
│   ├── cli.py                  # python -m src.cli ingest|status|serve
│   ├── config.py               # rutas, rangos, misiones, sols curados, DOIs
│   ├── pipeline.py             # orquestador de ingesta
│   ├── ingest/                 # catalog, downloader, loaders MEDA / REMS / InSight
│   ├── transform/              # WeatherReading, clean y QC
│   ├── storage/                # MarsWeatherDB (SQLite)
│   └── web/                    # app Flask, rutas/API, plantillas, estáticos
└── tests/
    └── test_normalizer.py
```

## Límites conocidos

- **Muestra curada, no clima**: 22 sols repartidos en varias misiones sirven para comparar y enseñar el ciclo diurno; no permiten calcular climatologías. InSight aporta solo 3 sols (13 h) como referencia histórica.
- **Viento disperso**: MEDA publica viento derivado (`DER_WS`) solo para los sols 36–315; REMS solo en algunos sols; en el resto la gráfica de viento queda vacía y la fila se marca `DEGRADED`.
- **Sin streaming**: PDS publica por lotes; entre la publicación y la ingesta puede haber días. Los archivos con fecha de 2026 son la última versión disponible en el nodo de Atmósferas.
- **Un archivo de datos puede cubrir varios productos**: en MEDA cada magnitud viene en un producto distinto (`CAL_ATS`, `DER_PS`, `DER_WS`) y la tabla abrevia el producto en la columna «Fuente»; el nombre completo está en «Archivos PDS de este sol».
- **Servidor de desarrollo**: `app.py` usa el servidor integrado de Flask (solo para uso local).
- **SQLite**: suficiente para este MVP; no hay capa MariaDB/MySQL.

## Añadir sols o misiones

1. Edita `CURATED_SOLS` (y, si es una misión nueva, `MISSIONS`) en `src/config.py`.
2. Si la misión necesita un producto o adaptador nuevo, añádelo en `src/ingest/catalog.py` y `src/pipeline.py`.
3. Ejecuta `.\.venv\Scripts\python -m src.cli ingest --missions <id>` y comprueba con `status`.
4. Reinicia la web.

## Créditos

Datos: NASA PDS Planetary Atmospheres Node (NMSU). MEDA: Rodriguez-Manfredi et al. (bundle `mars2020_meda`). REMS: bundle `msl_rems_bundle`. InSight APSS: bundles `twins_bundle` y `ps_bundle`. Imágenes: NASA/JPL-Caltech (PIA23727, PIA00407). Proyecto independiente sin afiliación con NASA ni JPL.
