---
name: "ÓXIDO — Puesto de escucha marciano"
description: "Boletín meteorológico de Marte sobre el paisaje real de Jezero: cristal cálido, luz ámbar y datos trazables del archivo PDS."
colors:
  bg: "#130905"
  bg-raised: "#1b0d07"
  bg-panel: "#26130a"
  bg-deep: "#34190d"
  ink: "#fff4e2"
  ink-soft: "rgba(255, 238, 214, 0.84)"
  ink-mute: "rgba(255, 232, 204, 0.68)"
  amber: "#ffb23e"
  amber-soft: "#ffd28c"
  amber-deep: "#ef8a24"
  amber-ink: "#341505"
  rust: "#c9642b"
  rust-deep: "#9a4319"
  sand: "#efd2a8"
  oxblood: "#3a1709"
  line: "rgba(255, 228, 196, 0.16)"
  line-strong: "rgba(255, 228, 196, 0.3)"
  glass-border: "rgba(255, 226, 190, 0.28)"
  mission-m2020: "#f2a516"
  mission-msl: "#22b3a4"
  mission-insight: "#a48eff"
  mission-insight-ink: "#c3b2ff"
typography:
  display:
    fontFamily: "Bricolage Grotesque, Archivo, system-ui, sans-serif"
    fontSize: "clamp(4.2rem, 9.35vw, 8.55rem)"
    fontWeight: 800
    lineHeight: "0.84"
    letterSpacing: "-0.035em"
  headline:
    fontFamily: "Bricolage Grotesque, Archivo, system-ui, sans-serif"
    fontSize: "clamp(2.2rem, 4.6vw, 3.9rem)"
    fontWeight: 700
    lineHeight: "0.94"
    letterSpacing: "-0.018em"
  title:
    fontFamily: "Bricolage Grotesque, Archivo, system-ui, sans-serif"
    fontSize: "clamp(1.5rem, 2.2vw, 1.92rem)"
    fontWeight: 600
    lineHeight: "1.08"
    letterSpacing: "-0.012em"
  body:
    fontFamily: "Archivo, system-ui, -apple-system, 'Segoe UI', sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: "1.58"
    letterSpacing: "0em"
  label:
    fontFamily: "DM Mono, ui-monospace, 'Cascadia Mono', Consolas, monospace"
    fontSize: "0.72rem"
    fontWeight: 500
    lineHeight: "1.4"
    letterSpacing: "0.1em"
rounded:
  sm: "12px"
  md: "18px"
  lg: "22px"
  hero: "26px"
  pill: "999px"
spacing:
  xs: "8px"
  sm: "16px"
  md: "24px"
  lg: "36px"
  section: "clamp(72px, 9vw, 128px)"
  gutter: "clamp(20px, 4vw, 56px)"
components:
  button-amber:
    backgroundColor: "{colors.amber}"
    textColor: "{colors.amber-ink}"
    rounded: "{rounded.pill}"
    padding: "12px 22px"
  button-porcelain:
    backgroundColor: "#ffedd4"
    textColor: "#4a1f0c"
    rounded: "{rounded.pill}"
    padding: "10px 20px"
  hero-chip:
    backgroundColor: "rgba(34, 15, 7, 0.44)"
    textColor: "{colors.ink}"
    rounded: "{rounded.pill}"
    padding: "7px 16px"
  panel-glass:
    backgroundColor: "rgba(60, 29, 14, 0.66)"
    textColor: "{colors.ink}"
    rounded: "{rounded.lg}"
    padding: "22px 22px 20px"
  sheet:
    backgroundColor: "rgba(52, 27, 14, 0.6)"
    textColor: "{colors.ink}"
    rounded: "{rounded.lg}"
    padding: "clamp(20px, 2.6vw, 30px)"
  mission-tab:
    backgroundColor: "rgba(20, 9, 5, 0.56)"
    textColor: "{colors.ink-soft}"
    rounded: "14px"
    padding: "10px 16px"
  sol-chip:
    backgroundColor: "rgba(255, 236, 210, 0.07)"
    textColor: "{colors.ink-soft}"
    rounded: "10px 10px 10px 3px"
    padding: "10px 12px 8px"
---

# Design System: ÓXIDO — Puesto de escucha marciano

## Overview

**Creative North Star: "Puesto de escucha marciano"**

ÓXIDO se lee como un puesto de escucha en la superficie de Marte: el parte meteorológico se apoya sobre el paisaje real de Jezero —foto a sangre de la NASA/JPL-Caltech (PIA23727) y, más abajo, el disco real de Marte (PIA00407)— y se instrumenta con paneles de cristal cálido que se encienden con datos del archivo PDS. No es una landing de tarjetas sobre fondo oscuro ni un boletín de papel: es una superficie de observación donde la luz ámbar, el óxido y la noche umber profunda hacen de soporte a cifras trazables.

La tipografía display es Bricolage Grotesque condensada en mayúsculas para titulares de impacto («MARTE, HOY», «CUATRO VARIABLES, UNA HORA CADA VEZ.»), Archivo para la interfaz y la lectura, y DM Mono solo para medición, etiquetas, sensores y archivos. Todo el color de texto deriva de la familia ámbar (`--ink` es crema cálida, nunca gris), y cada misión tiene un único matiz propio (`--mc` y `--mc-ink`) que solo aparece en su identidad y sus gráficas.

El movimiento es escaso y firmado: en la portada derivan muy despacio el paisaje y las motas de polvo, el orbe solar respira y sus 24 marcas se encienden con las horas con dato; en el panel, cambiar de misión abre un iris de apertura del color de la misión entrante. Con `prefers-reduced-motion` todo queda quieto y la página sigue siendo completa. Antirreferencias confirmadas: el look editorial anterior (papel `#f4eee3` y óxido plano `#a93a1e`) y el hero genérico de tarjetas iguales sobre negro.

**Key Characteristics:**
- Noche umber cálida (`#130905`) con luz ámbar (`#ffb23e`) y cristal translúcido sobre fotografía real de Marte.
- Display condensada en mayúsculas (Bricolage Grotesque 84–92% de ancho), UI en Archivo, medición en DM Mono.
- Paneles de instrumento con lecturas interiores (orbe solar, pestañas «Vista», pastillas de misión, carrete perforado de sols).
- Trazabilidad visible en cada superficie: capas TELEMETRY LINK / ORBITAL MODEL / LATEST RELEASE, archivos PDS, DOI y créditos de imagen.
- Movimiento lento y único por superficie (deriva del paisaje, orbe que respira, iris de cambio de misión).

## Colors

Paleta de atardecer marciano: noche umber profunda, luz ámbar incandescente, óxido y arena como materiales, y un matiz propio por misión.

### Primary
- **Ámbar de señal** (`#ffb23e`, `--amber`): luz y acción. Rellena el CTA principal («Abrir el panel completo →»), los estados activos y publicados ([`aria-pressed="true"]`, `[aria-selected="true"]` en pestañas de «Vista»), las cifras clave y los acentos de gráfica.
- **Ámbar suave** (`#ffd28c`, `--amber-soft`): cifras de portada y lecturas sobre cristal; texto de los valores grandes del orbe y los KPI.
- **Ámbar profundo** (`#ef8a24`, `--amber-deep`): base del degradado del botón ámbar y brillos de borde.
- **Tinta ámbar** (`#341505`, `--amber-ink`): texto sobre rellenos ámbar (contraste AA garantizado por el par `#ffb23e` / `#341505`).

### Secondary
- **Óxido** (`#c9642b`, `--rust`) y **óxido profundo** (`#9a4319`, `--rust-deep`): materia del paisaje, degradados de fondo y bordes de cristal; nunca texto de cuerpo.
- **Sangre de buey** (`#3a1709`, `--oxblood`): base de los cristales y sombras cálidas de panel.

### Tertiary
- **Arena** (`#efd2a8`, `--sand`): acento de papel viejo para líneas, marcos y texto secundario sobre fotografía.

### Neutral
- **Noche umber** (`#130905`, `--bg`): campo base de la página; se eleva en `--bg-2 #1b0d07`, `--bg-3 #26130a` y `--bg-4 #34190d` para capas de superficie.
- **Crema de lectura** (`#fff4e2`, `--ink`): texto principal; jerarquía por opacidad cálida: `--ink-soft rgba(255,238,214,.84)`, `--ink-mute rgba(255,232,204,.68)`, `--ink-faint rgba(255,228,198,.5)`.
- **Hilos** (`rgba(255,228,196,.16)` y `.3`): bordes de 1 px de paneles, separadores y tablas.
- **Matiz de misión** (`--mc` / `--mc-ink`): M2020 Perseverance `#f2a516` / `#ffc36b`; MSL Curiosity `#22b3a4` / `#62e3d3`; InSight `#a48eff` / `#c3b2ff`.

### Named Rules
**The Umber Night Rule.** El fondo es siempre umber cálido (`#130905`); nunca negro puro ni pizarra azulada. La profundidad se construye elevando de `--bg` a `--bg-4` o con cristal sobre fotografía, no oscureciendo a gris.

**The Warm Ink Rule.** Ningún texto de cuerpo o etiqueta usa gris neutro: la jerarquía se hace con crema cálida a cuatro opacidades (`--ink`, `--ink-soft`, `--ink-mute`, `--ink-faint`) o con la tinta de misión (`--mc-ink`) sobre su superficie.

**The One Mission Hue Rule.** Cada misión tiene un solo matiz (`--mc`) y su tinta clara (`--mc-ink`), aplicados con `color-mix()` sobre bordes, focos y gráficas. El ámbar de página no se sustituye por el matiz de una misión ni se mezclan dos matices de misión en una misma vista.

## Typography

**Display / Body / Label-Mono Fonts:** Bricolage Grotesque (variable, autoalojada en `static/fonts/bricolage-var-latin.woff2`), Archivo (variable, `archivo-var-latin.woff2`) y DM Mono (`dmmono-400/500-latin.woff2`). La display es ancha y condensable por `font-stretch`, de terminales rectos y peso alto: se usa en mayúsculas para titulares de portada y de sección. Archivo sostiene la lectura con un tono neutro y cálido. DM Mono es una voz de instrumento, no un disfraz técnico: aparece donde hay medida, sensor, archivo o tiempo.

### Hierarchy
- **Display** (Bricolage Grotesque, peso 800, `clamp(4.2rem, 9.35vw, 8.55rem)`, interlineado `.84`, tracking `-.035em`, `font-stretch: 84%`, mayúsculas): solo el titular de portada «MARTE, HOY» y el nombre de la misión en el panel.
- **Headline** (Bricolage Grotesque, peso 700, `clamp(2.2rem, 4.6vw, 3.9rem)`, interlineado `.94`, tracking `-.018em`, `font-stretch: 86%`, mayúsculas, `text-wrap: balance`): titulares de sección («CUATRO VARIABLES, UNA HORA CADA VEZ.», «TRES ROVERS, TRES ATMÓSFERAS.»).
- **Title** (Bricolage Grotesque, peso 600, `1.4–1.5rem`, interlineado `1.08–1.1`, `font-stretch: 92%`): cabeceras de panel («Ciclo diurno», «Vista», «Temperatura hora a hora») y títulos de tarjeta de misión.
- **Body** (Archivo, peso 400, `1rem` / `.96rem`, interlineado `1.58–1.62`, medida máxima `64ch`): prosa explicativa y descripciones de misión.
- **Label** (DM Mono, peso 400–500, `.7–.8rem`, tracking `.08–.15em`, mayúsculas): etiquetas de instrumento, unidades, ejes, sensores, sellos de frescura, chips de metadatos y la línea «Perseverance · Cráter Jezero · Sol 310».

### Named Rules
**The Condensed Display Rule.** Los titulares de portada y sección van en Bricolage Grotesque condensada (84–86% de ancho), mayúsculas, interlineado por debajo de 1 y tracking entre `-.018em` y `-.035em`. No se usa una cara de sistema ni se compone el titular en minúsculas.

**The Measured Mono Rule.** DM Mono solo se usa para lo que se mide o se cita: cifras con unidad, horas LMST, sensores, archivos PDS, sellos de frescura y rótulos de eje. Mínimo `.7rem` con tracking `.1em`; nunca en párrafos ni en botones.

## Layout

Contenedor centrado de `1280px` (`--page`) con margen lateral fluido `clamp(20px, 4vw, 56px)` (`--gutter`). Las secciones respiran `clamp(72px, 9vw, 128px)` arriba y abajo y las cabeceras de sección agrupan título y entradilla en una columna de lectura de ~62ch.

La portada abre con un primer viewport de altura completa (`100svh`) en tres columnas —rail izquierdo `minmax(250px, 300px)`, titular central flexible, rail derecho `minmax(250px, 300px)`— con las tarjetas de cristal arriba a izquierda y derecha, el orbe en el panel «Ciclo diurno» y la minigráfica en «Vista»; la cinta de últimas lecturas cierra el viewport. Bajo el fold las secciones alternan ledger de cuatro variables, tarjetas de misión a ancho completo, banda panorámica, método a dos columnas (texto + gráfica), globo de Marte + tres pasos + tres capas de frescura, fuentes y pie.

El panel usa una cabecera tipo hero con el nombre de la misión, una fila de pestañas de misión, la hoja de sol con carrete de chips, rejilla de KPI, rejilla de gráficas (2 columnas), hoja de tendencias, hoja de tabla horaria con scroll interno, hoja de archivos PDS y hoja comparativa.

Breakpoints descendentes: `1180px`, `980px`, `900px`, `720px`, `560px` y `390px`. A `980px` los raíles del hero pasan a dos columnas y luego a una; a `720px` las gráficas y los pasos se apilan; en móvil la tabla y el carrete de sols se desplazan en horizontal dentro de su propio contenedor, sin scroll lateral de página.

## Elevation & Depth

No hay sombras duras ni biseles: la profundidad es luz cálida sobre cristal. Los paneles de instrumento usan `backdrop-filter: blur(22px) saturate(1.25)` sobre la fotografía, un hilo interior superior (`inset 0 1px 0 rgba(255,240,215,.24)`) y una sombra proyectada amplia y suave (`0 30px 60px -30px rgba(10,4,1,.8)`). El cristal secundario (chips, pestañas, botones de icono) baja el desenfoque a `14px`. Sobre el campo liso, las hojas del panel usan degradado cálido `rgba(52,27,14,.6) → rgba(19,9,5,.68)` con borde `--line` de 1 px.

Los halos son luz del mundo, no adorno: el orbe solar emite un resplandor ámbar radial, las cifras grandes llevan `text-shadow` cálido para separarse de la foto, y el CTA ámbar proyecta `0 14px 30px -12px rgba(255,150,40,.55)`. Un grano fílmico fijo (`body::before`, opacidad `.075`, `mix-blend-mode: overlay`, `z-index: 90`) unifica foto, cristal y campo.

**Shadow Vocabulary**
- `--shadow-glass: 0 30px 60px -30px rgba(10, 4, 1, .8), 0 2px 6px rgba(10, 4, 1, .25), inset 0 1px 0 rgba(255, 240, 215, .24)` — paneles de cristal y hero del panel.
- `--shadow-amber: 0 14px 30px -12px rgba(255, 150, 40, .55)` — botón primario ámbar.
- `0 10px 24px -12px rgba(10, 4, 1, .7), inset 0 1px 0 #fff` — píldora porcelana de la barra superior.
- `0 26px 54px -38px rgba(3, 1, 0, .95), inset 0 1px 0 rgba(255, 236, 206, .09)` — hojas de datos del panel.

### Named Rules
**The Light-Not-Bevel Rule.** La elevación se consigue con desenfoque de fondo, hilo interior superior y sombra proyectada cálida; no se simulan metales, relieves ni biseles.

## Shapes

Radio base `18px` (`--radius`), tarjetas de datos `16px`, paneles de cristal y hojas `22px`, hero del panel `26px`, chips y botones en píldora `999px`, pestañas de misión `14px` y botones de icono circulares de `32px`. El chip de sol activo rompe la simetría con esquinas `10px 10px 10px 3px` y una bandera de cinta en dos piezas (rectángulo mordido con `clip-path` + mástil) del color de la misión.

Los bordes son hilos de 1 px (`--line`, `--line-strong`, `--glass-border`), nunca barras laterales de color. El carrete de sols lleva una banda perforada de puntos como fondo SVG en data-URI. El orbe solar es un círculo con anillo de 24 marcas horarias, arco de datos y etiqueta «24/24 h». Los iconos son SVG dibujados a mano con trazo uniforme, nunca glifos ni emoji.

## Components

**Buttons.** El CTA primario ámbar (`.btn.btn-amber`) es una píldora de `min-height: 46px`, `padding: 12px 22px`, degradado vertical `#ffc35c → #ffb23e → #f79a2a`, texto `--amber-ink`, sombra `--shadow-amber`; en hover se eleva `-1px` y profundiza el halo. La píldora porcelana de la barra superior (`.topbar-cta`) invierte el esquema: `#fff8ec → #ffedd4` con texto `#4a1f0c` y `padding: 10px 20px`; es la acción primaria del primer viewport. Botones secundarios (`.btn.btn-ghost`) usan `rgba(255,236,212,.08)` con borde `--line-strong`. Los botones de icono (`.icon-btn`) son círculos de `32px` con borde `--line-strong`. Todos los controles comparten `:focus-visible { outline: 2px solid var(--amber); outline-offset: 2px }` y `:active { transform: translateY(1px) }`.

**Chips and pills.** Las píldoras de metadatos (`.pill`) usan `padding: 6px 12px`, `font-size: .76rem`, fondo `rgba(255,236,210,.12)` y borde `rgba(255,228,196,.26)`; las etiquetas de misión añaden un punto de `6px` en `--mc`. El chip de estado del hero (`.hero-chip`) es una píldora de cristal (`padding: 7px 16px`, DM Mono `.75rem`, mayúsculas, `letter-spacing: .11em`) que sella la fuente del boletín («Boletín meteorológico · NASA PDS»); no es una etiqueta decorativa: lleva un punto ámbar pulsante y es la primera promesa de trazabilidad del viewport.

**Glass panels and sheets.** Los paneles de instrumento (`.glass.panel`, `.hero-stats`) son cristal cálido con blur `22px`, borde `--glass-border` y `--shadow-glass`; las hojas del panel (`.sheet`) son superficies lisas con degradado cálido, borde `--line` y sombra profunda. Las tarjetas KPI (`.kpi`) viven dentro de la hoja de sol como lecturas de instrumento: borde `--line`, radio `16px`, degradado tenue `rgba(255,236,210,.075) → .02`.

**Mission tabs and sol rail.** Las pestañas de misión (`.mission-tab`) son botones de `padding: 10px 16px`, radio `14px`, cristal oscuro `rgba(20,9,5,.56)` con blur `14px`, punto de color y dos líneas (rover en display, instrumento y misión en mono); la seleccionada (`aria-selected="true"`) toma borde y halo `--mc` y texto `--ink`. Los chips de sol (`.sol-chip`) forman el carrete perforado: `min-width: 74px`, radio asimétrico, número en display y etiqueta de contexto; el activo (`aria-pressed="true"`) se rellena con `color-mix()` de `--mc`, levanta bandera y desplaza el texto a tinta oscura `#1e0d05`.

**Data tables and charts.** Las tablas (`.data-table`) usan Archivo `.82rem` con cabecera DM Mono `.7rem` mayúsculas, `position: sticky`, fondo `rgba(32,16,8,.96)` (opaco para que la tabla se lea al desplazarse sobre el cristal), filas separadas por `--line` y cifras tabulares; la fila del sol actual se marca con tinte ámbar y etiqueta. Las gráficas son SVG generados a mano en `charts.js` (línea/área con bandas de noche, rosa de viento con pétalos enfocables, barras de viento con flechas, tríadas de tendencia, minigráfica de portada) con rejilla `--line`, ejes DM Mono, color de serie `--mc` y tooltip propio.

**Freshness layers.** Las tres capas de frescura (`.fresh-card`) son tarjetas de borde `--line` con una etiqueta DM Mono en píldora (TELEMETRY LINK, ORBITAL MODEL, LATEST RELEASE) y una afirmación breve; viven dentro de la sección de método y nunca se funden en un solo estado.

**Iris de apertura.** Al cambiar de misión en el panel se superpone `.iris` (fijo, `pointer-events: none`, `z-index: 70`): un degradado radial con hueco transparente que se abre de `0%` a `150%` en `.8s` con `cubic-bezier(.22,.8,.2,1)` y borde luminoso en `--iris-ink` (la tinta de la misión entrante). Se omite en la carga inicial y con `prefers-reduced-motion`.

## Do's and Don'ts

### Do:
- **Do** mantener el campo en umber cálido (`#130905`) y construir profundidad con `--bg-2..4`, cristal sobre foto real y grano fílmico.
- **Do** usar Bricolage Grotesque condensada en mayúsculas (84–86% de ancho) para display y titulares de sección, y Archivo para lectura.
- **Do** reservar DM Mono para cifras, unidades, sensores, archivos, horas LMST y etiquetas de instrumento.
- **Do** dar a cada misión solo su par `--mc` / `--mc-ink` y aplicarlo con `color-mix()`.
- **Do** etiquetar las tres capas de frescura por separado y citar NASA PDS / NASA/JPL-Caltech con su producto (PIA23727, PIA00407).
- **Do** acompañar el cristal de `backdrop-filter: blur(22px)` con un fondo fotográfico o degradado cálido real detrás.
- **Do** respetar `prefers-reduced-motion` deteniendo deriva, orbe, motas, iris y transiciones.

### Don't:
- **Don't** volver al papel `#f4eee3` ni al óxido plano `#a93a1e` del sistema editorial anterior.
- **Don't** usar negro puro, pizarra azulada ni grises neutros en texto o fondos.
- **Don't** añadir barras laterales de color a tarjetas o filas redondeadas: la identidad va en tinte, borde, punto o etiqueta.
- **Don't** poner DM Mono en párrafos, botones o titulares.
- **Don't** inventar streaming, pronósticos, modelos orbitales ni cifras; si un dato no está ingerido, se muestra el estado vacío con su aviso (p. ej. viento MEDA fuera de los sols 36–315).
- **Don't** desactivar el foco visible, el skip-link ni los roles ARIA de pestañas, gráficas y regiones desplazables.
