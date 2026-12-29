# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Público curioso y aficionado a la exploración espacial. Llega desde el móvil o el escritorio buscando una lectura rápida e impactante del tiempo en Marte, y si le engancha pasa a explorar el panel por misiones y sols. No es una herramienta de trabajo de un científico: el rigor se demuestra con trazabilidad visible, no con densidad burocrática.

## Product Purpose

ÓXIDO es un boletín meteorológico de Marte: muestra temperatura, presión, velocidad y dirección del viento medidos por Perseverance (MEDA), Curiosity (REMS) e InSight (APSS), resumidos en franjas horarias LMST a partir de archivos abiertos del Planetary Data System de la NASA. La portada explica qué se mide y por qué importa; el panel permite explorar sol a sol, comparar misiones y ver los archivos PDS originales de cada sol. El éxito es que alguien entienda el ciclo diurno marciano en segundos y pueda verificar de dónde sale cada cifra sin salir de la web.

## Positioning

Datos reales y trazables de tres misiones, presentados con la inmersión visual de un puesto de observación marciano. La diferencia no es tener más datos, sino hacer visible la cadena archivo PDS → lectura horaria → gráfica, sin inventar streaming ni pronósticos.

## Operating Context

Uso web doméstico (móvil y escritorio). El proyecto se sirve con Flask + SQLite y datos ya ingeridos en `data/`. La portada es una pieza de persuasión/descubrimiento; el panel es una superficie de operación/exploración con estado en la URL (`/dashboard?mision=MSL&sol=700`). Se puede cambiar de misión con pestañas, recorrer sols con chips y flechas, abrir un sol desde la tendencia y consultar tabla horaria, archivos PDS y comparativa.

## Capabilities and Constraints

- Misiones disponibles: M2020 (Perseverance/MEDA), MSL (Curiosity/REMS), InSight (APSS). Muestra curada de 22 sols y 445 lecturas horarias; no es serie continua ni climatología.
- La web solo lee la base; si algo no está ingerido no aparece y no se rellena con estimaciones.
- Sin streaming ni modelos orbitales: tres capas de frescura siempre separadas (TELEMETRY LINK, ORBITAL MODEL, LATEST RELEASE).
- API JSON propia de solo lectura (`/api/health`, `/api/missions`, `/api/overview`, `/api/missions/<id>`, `/sols`, `/sols/<sol>`, `/trend`, `/sources`, `/api/sources`).
- Stack existente: Python/Flask + Jinja + JavaScript sin dependencias + SVG a mano + CSS propio. Sin npm ni build.
- Idioma: español (es-ES), con terminología LMST, sol, PDS.
- Funciones y estado que deben seguir operativos: selector de misión y sol, gráficas (temperatura, presión, viento, rosa de viento, tendencia), tabla horaria, fuentes del sol, comparativa, URL compartible, teclado y foco visible.

## Brand Commitments

- Nombre: ÓXIDO. Wordmark circular con retícula de globo y punto ámbar.
- El look editorial anterior (papel + óxido) se reemplaza por un mundo visual nuevo inspirado en la referencia aportada (`refe/8f8268013c59b8d9333324fd27204995.webp`), conservando la marca y el rigor divulgativo.
- Tono: divulgativo, preciso, con personalidad; nunca sensacionalista ni con cifras inventadas.
- El usuario descartó explícitamente quedarse tímido en imagen y movimiento; el rediseño debe ser expresivo e inmersivo.
- Créditos obligatorios: NASA PDS (Atmospheres Node), NASA/JPL-Caltech en imágenes, proyecto independiente sin afiliación con NASA ni JPL.

## Evidence on Hand

- Imágenes locales: `src/web/static/img/jezero-pano.jpg` (panorama del cráter Jezero, PIA23727) y `src/web/static/img/mars-globe.jpg` (Marte entero, Viking 1, PIA00407).
- Referencia visual: `refe/8f8268013c59b8d9333324fd27204995.webp` (HUD cálido de exploración marciana: paisaje fotorrealista a pantalla completa, tipografía display centrada, paneles de cristal translúcido con estadísticas, orbe de actividad solar, proyección 3D, histograma y medidor de arco).
- Datos y cómo citarlos: `README.md`; definiciones de misiones y sols curados en `src/config.py`; agregados por misión/sol en SQLite.
- No hay testimonios, precios ni claims de terceros; no inventarlos.

## Product Principles

1. Primero la lectura, después el detalle: cada viewport debe dejar claro qué está pasando en Marte antes de pedir interacción.
2. Datos reales con la fuente a la vista: toda cifra o gráfica debe poder rastrearse hasta el archivo PDS o la capa de frescura correspondiente.
3. Inmersión al servicio de la comprensión: imagen, movimiento e interacción existen para explicar el ciclo diurno y la comparación entre misiones, no como adorno.
4. Sin telemetría falsa: si algo parece en vivo, debe etiquetarse como última copia ingerida del archivo PDS.
5. Móvil y teclado de primera clase: la experiencia inmersiva no puede romper la legibilidad, el foco ni los controles.

## Accessibility & Inclusion

- Mantener navegación completa por teclado, foco visible y atributos ARIA existentes (tablist, regiones, etiquetas de gráficas).
- Respetar `prefers-reduced-motion`: ninguna animación o bucle es imprescindible para comprender el contenido.
- Contraste WCAG AA para texto y controles sobre fondos con imagen o cristal.
