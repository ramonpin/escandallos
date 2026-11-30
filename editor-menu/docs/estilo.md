# Guía de Estilo y Sistema de Diseño

Documento de referencia visual y de componentes para la miniaplicación, basado
en la identidad de **EscandalloPro** (`https://ramonpin.github.io/escandallos`).

---

## 1. Identidad y principios

- **Estética**: oscura, técnica y de alto contraste, inspirada en **Material 3**
  (superficies tonales oscuras + acento lavanda) y **Obsidian** (enfoque en
  datos, fichas y exportación Markdown).
- **Modos de color**:
  - **En pantalla**: exclusivamente modo oscuro. No hay selector de tema
    claro/oscuro en la interfaz.
  - **En impresión (`@media print`)**: conversión automática a modo claro limpio
    (fondo `#ffffff`, texto `#000000`, bordes `#cbd5e1` y ocultación de
    controles de navegación/edición con `.no-print`).
- **Offline-first**: las tipografías de Google Fonts (`Inter` y
  `JetBrains Mono`) deben ir acompañadas siempre de pilas de fuentes del sistema
  para funcionar sin conexión.
- **Densidad y legibilidad**: espacio amplio para edición en escritorio
  (`max-w-7xl`), cifras siempre tabulares/monoespaciadas y jerarquía clara entre
  datos editables, métricas calculadas y acciones.

---

## 2. Paleta de colores y tokens

### 2.1 Superficies y profundidad

| Rol                                | Hex / Clase Tailwind | Uso principal                                                                                     |
| ---------------------------------- | -------------------- | ------------------------------------------------------------------------------------------------- |
| Canvas principal                   | `#121214`            | Fondo de `<body>`                                                                                 |
| Superficie hundida                 | `#141218`            | Inputs estándar, selects, textareas, bloques de parámetros, chips inactivos y pista del scrollbar |
| Superficie foco input              | `#191720`            | Fondo de input/select/textarea al recibir `:focus`                                                |
| Tarjeta / Barra superior           | `#1e1b24`            | Secciones principales, tarjetas KPI, barra superior _sticky_ y barra móvil (`/95` + blur)         |
| Superficie modal / control interno | `#211f26`            | Contenedor de modales e inputs dentro de bloques hundidos `#141218`                               |
| Cabecera de sección / tabla        | `#24222a`            | Franja superior de tarjetas (`border-b`) y `<thead>` de tablas; hover en chips inactivos          |
| Hover de fila                      | `#25222c/60`         | Estado `hover:` en filas `<tr>` de tabla                                                          |
| Botón secundario / Toast éxito     | `#2b2930`            | Botones secundarios, hover de botón cancelar y fondo de toast de éxito                            |
| Hover botón secundario             | `#36343b`            | Estado `hover:` / `active:` de botones secundarios y hover del pulgar del scrollbar               |
| Badge neutro                       | `#282630`            | Fondos sutiles de iconos/etiquetas en tarjetas KPI                                                |
| Columna destacada de cálculo       | `#1a1820`            | Columna intermedia destacada en tabla                                                             |

### 2.2 Bordes

| Rol                          | Hex / Clase Tailwind | Uso principal                                                                                |
| ---------------------------- | -------------------- | -------------------------------------------------------------------------------------------- |
| Borde estructural            | `#2d2b35`            | Contenedores, tarjetas KPI, header, cabeceras de sección y filas de tabla                    |
| Borde de sub-bloque          | `#33303a`            | Cajas de parámetros internas y chips/toggles en reposo                                       |
| Borde de control interactivo | `#3e3c46`            | Inputs, selects, textareas, botones secundarios, barra móvil, modales y separadores (`w-px`) |
| Borde de checkbox            | `#49454f`            | Checkboxes nativos y hover del pulgar del scrollbar                                          |

### 2.3 Texto

| Rol                      | Hex       | Uso principal                                                                |
| ------------------------ | --------- | ---------------------------------------------------------------------------- |
| Texto máximo contraste   | `#ffffff` | Título principal en cabecera y texto sobre botones destructivos              |
| Texto de valor / entrada | `#f3eff4` | Valores de inputs, cifras KPI principales, títulos de modal y texto de toast |
| Texto primario           | `#e6e1e5` | Cuerpo general (`<body>`), botones secundarios y opciones de cabecera        |
| Texto secundario         | `#cac4d0` | Etiquetas de formulario, descripciones secundarias y chips inactivos         |
| Metadatos / encabezados  | `#938f99` | Subtítulos, ayudas, cabeceras en mayúsculas (`uppercase tracking-wider`)     |
| Placeholder / índice     | `#79747e` | `placeholder` de inputs y numeración de filas                                |

### 2.4 Acento primario (Material 3 / Obsidian lavanda-violeta)

| Rol                        | Valor / Clases                                                       | Uso principal                                                                  |
| -------------------------- | -------------------------------------------------------------------- | ------------------------------------------------------------------------------ |
| CTA primario               | `bg-[#d0bcff] hover:bg-[#e0d0ff] text-[#381e72]`                     | Acción principal (ej. Guardar/Exportar), con `shadow-lg shadow-purple-950/40`  |
| Contenedor acento          | `bg-[#4f378b] text-[#eaddff]`                                        | Selección de texto (`selection:`), badges de impuesto/estado                   |
| Pill de marca / etiqueta   | `bg-[#4f378b]/40 text-[#d0bcff] border border-[#7c3aed]/50`          | Badge junto al título en cabecera                                              |
| Tarjeta KPI destacada      | `bg-gradient-to-br from-[#29223a] to-[#1c1828] border-violet-500/40` | KPI principal recomendado; título `text-[#d0bcff]`, subtítulo `text-[#c3b0eb]` |
| Input destacado            | `bg-[#2d1b46] border-[#7c3aed]/50 text-[#eaddff]`                    | Campo editable clave (p. ej. precio final); foco `focus:border-[#d0bcff]`      |
| Checkbox / punto indicador | `accent-[#d0bcff]`                                                   | Checkboxes y puntos indicadores lavanda (`ring-4 ring-[#d0bcff]/20`)           |

### 2.5 Acento secundario (Ámbar / Naranja)

| Rol                           | Valor / Clases                                                      | Uso principal                                                              |
| ----------------------------- | ------------------------------------------------------------------- | -------------------------------------------------------------------------- |
| Icono de marca                | `bg-gradient-to-br from-amber-500 to-orange-600 text-white`         | Logotipo en barra superior                                                 |
| Botón de acción positiva/alta | `bg-amber-500 hover:bg-amber-400 text-[#2a1700]`                    | Botón añadir ítem/línea (escritorio y barra móvil)                         |
| Acento tipográfico y foco     | `text-amber-400` / `focus:ring-amber-500/30 focus:border-amber-400` | Sufijo del nombre de app, KPI coste/ración y anillo de foco en formularios |
| Badge / cabecera resaltada    | `bg-amber-950/60 text-amber-300` / `bg-[#2a1d12]/60 text-amber-300` | Badges de ración y columna de coste total en tabla                         |
| Chip / toggle activo          | `bg-[#3d2410] border-amber-400 text-amber-200`                      | Elemento seleccionado en rejilla de opciones                               |
| Toast de advertencia          | `bg-[#382210] text-amber-100 border-amber-400`                      | Notificación de aviso (`border-l-4`)                                       |

### 2.6 Colores semánticos

| Semántica              | Clases / Valores                                                           | Uso                                                           |
| ---------------------- | -------------------------------------------------------------------------- | ------------------------------------------------------------- |
| Positivo / margen / OK | `text-emerald-400`, `bg-emerald-950/60 text-emerald-300`, `bg-emerald-400` | Métricas saludables, márgenes, indicadores de estado correcto |
| Informativo / base     | `bg-indigo-950/60 text-indigo-300`                                         | Badges técnicos informativos (p. ej. base neta)               |
| Destructivo / alerta   | `bg-rose-600 hover:bg-rose-500 text-white`                                 | Confirmación destructiva en modal                             |
| Destructivo suave      | `hover:bg-rose-950/60 hover:text-rose-200 hover:border-rose-700/60`        | Botón limpiar/vaciar en barra superior                        |
| Icono alerta modal     | `bg-rose-950/70 text-rose-400 border-rose-800/40`                          | Contenedor del icono de advertencia en modales                |

### 2.7 Variables CSS sugeridas (`:root`)

```css
:root {
  --font-sans: "Inter", system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  --font-mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;

  --bg-canvas: #121214;
  --bg-sunken: #141218;
  --bg-input-focus: #191720;
  --bg-surface: #1e1b24;
  --bg-elevated: #211f26;
  --bg-header: #24222a;
  --bg-row-hover: rgba(37, 34, 44, 0.6);
  --bg-control: #2b2930;
  --bg-control-hover: #36343b;

  --border-subtle: #2d2b35;
  --border-muted: #33303a;
  --border-control: #3e3c46;
  --border-strong: #49454f;

  --text-strong: #f3eff4;
  --text-primary: #e6e1e5;
  --text-secondary: #cac4d0;
  --text-muted: #938f99;
  --text-placeholder: #79747e;

  --accent-primary: #d0bcff;
  --accent-primary-hover: #e0d0ff;
  --accent-primary-ink: #381e72;
  --accent-container: #4f378b;
  --accent-container-ink: #eaddff;

  --accent-secondary: #f59e0b; /* amber-500 */
  --accent-secondary-ink: #2a1700;
}
```

---

## 3. Tipografía

- **Interfaz (`--font-sans`)**:
  `"Inter", system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`
  (pesos `300`, `400`, `500`, `600`, `700`).
- **Monoespaciada (`--font-mono`)**:
  `"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace`
  (pesos `400`, `500`, `600`).
- **Reglas de aplicación**:
  - Usar `font-mono` en importes, cantidades, porcentajes, códigos de ficha,
    campos numéricos, contadores de fila y badges técnicos.
  - Usar `text-xl sm:text-2xl font-bold font-mono` en valores principales de
    tarjetas KPI.
  - Usar
    `text-[11px] sm:text-xs font-semibold uppercase tracking-wider text-[#938f99]`
    en etiquetas de KPI y cabeceras de tabla.
  - Usar `leading-relaxed` en bloques de texto largo (`textarea`).

---

## 4. Layout, geometría y responsive

- **Contenedor principal**:
  `max-w-7xl w-full mx-auto px-3 sm:px-6 lg:px-8 py-5 sm:py-7 pb-36 md:pb-12 space-y-6 sm:space-y-8`.
  - El `pb-36` inferior en móvil reserva espacio para la barra flotante fija sin
    tapar contenido.
- **Rejilla de KPIs**:
  `grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-6 gap-3 sm:gap-4`.
- **Radios de borde**:
  - `rounded-2xl`: tarjetas de sección, tarjetas KPI, modales, barra flotante
    móvil y cajas internas de parámetros.
  - `rounded-xl`: botones, inputs, selects, textareas, chips/toggles, contenedor
    del icono de marca y toasts.
  - `rounded-lg` / `rounded-md` / `rounded-full`: badges pequeños y pills de
    cabecera.
- **Prevención de desbordamiento y zoom móvil**:
  - `html, body { max-width: 100%; overflow-x: hidden; }`
  - En `@media (max-width: 767px)`:
    `input, select, textarea { font-size: 16px !important; }` para evitar zoom
    automático en iOS/Android.
  - Botones de barra superior con `shrink-0 whitespace-nowrap` para evitar
    roturas de línea incómodas.

---

## 5. Catálogo de componentes

### 5.1 Barra superior _sticky_

- Contenedor:
  `bg-[#1e1b24] text-[#e6e1e5] sticky top-0 z-30 border-b border-[#2d2b35] shadow-md shadow-black/25 no-print w-full`
- Interior:
  `max-w-7xl mx-auto px-3 sm:px-6 lg:px-8 h-14 sm:h-16 flex items-center justify-between gap-2`
- Bloque de marca:
  - Icono:
    `bg-gradient-to-br from-amber-500 to-orange-600 p-1.5 sm:p-2 rounded-xl shadow-inner flex items-center justify-center shrink-0`
  - Título:
    `font-bold text-sm sm:text-lg tracking-tight leading-none truncate text-white`
    con segunda parte en `text-amber-400`
  - Pill opcional:
    `text-[9px] sm:text-[11px] font-mono uppercase tracking-wider bg-[#4f378b]/40 text-[#d0bcff] border border-[#7c3aed]/50 px-1.5 sm:px-2 py-0.5 rounded-full shrink-0`
  - Subtítulo (solo escritorio):
    `text-xs text-[#938f99] hidden md:block mt-0.5 truncate`
- Separador entre grupos de botones: `h-6 w-px bg-[#3e3c46] shrink-0 mx-0.5`

### 5.2 Tarjetas KPI

- **Estándar**:
  `bg-[#1e1b24] p-3.5 sm:p-4 rounded-2xl shadow-sm border border-[#2d2b35] flex flex-col justify-between`
- **Destacada (CTA / PVP sugerido)**:
  `bg-gradient-to-br from-[#29223a] to-[#1c1828] p-3.5 sm:p-4 rounded-2xl shadow-sm border border-violet-500/40 flex flex-col justify-between`

### 5.3 Secciones / paneles de contenido

- Contenedor:
  `bg-[#1e1b24] rounded-2xl shadow-sm border border-[#2d2b35] overflow-hidden print-shadow-none`
- Cabecera de sección:
  `px-5 sm:px-6 py-4 border-b border-[#2d2b35] bg-[#24222a] flex flex-wrap items-center justify-between gap-2`

### 5.4 Variantes de botón

Todos los botones interactivos incluyen `active:scale-95 transition` y
`type="button"` (salvo submits explícitos):

- **Primario (lavanda)**:
  `flex shrink-0 items-center gap-1.5 whitespace-nowrap text-xs sm:text-sm bg-[#d0bcff] hover:bg-[#e0d0ff] active:scale-95 text-[#381e72] px-3 sm:px-4 py-2 rounded-xl shadow-lg shadow-purple-950/40 transition font-bold`
- **Acción / Alta (ámbar)**:
  `bg-amber-500 hover:bg-amber-400 active:scale-95 text-[#2a1700] text-xs sm:text-sm font-bold px-4 py-2.5 rounded-xl shadow-sm transition flex items-center justify-center gap-1.5 shrink-0`
- **Secundario (oscuro)**:
  `flex shrink-0 items-center gap-1.5 whitespace-nowrap text-xs sm:text-sm bg-[#2b2930] hover:bg-[#36343b] active:scale-95 text-[#e6e1e5] border border-[#3e3c46] px-3 py-2 rounded-xl transition font-medium`
- **Secundario destructivo suave (cabecera)**:
  `flex shrink-0 items-center gap-1.5 whitespace-nowrap text-xs sm:text-sm bg-[#2b2930] hover:bg-rose-950/60 hover:text-rose-200 hover:border-rose-700/60 active:scale-95 text-[#cac4d0] border border-[#3e3c46] px-3 py-2 rounded-xl transition font-medium`
- **Confirmación destructiva (modal)**:
  `px-4 py-2 rounded-xl text-xs font-bold bg-rose-600 hover:bg-rose-500 text-white shadow-sm transition`
- **Cancelar / ghost (modal)**:
  `px-4 py-2 rounded-xl text-xs font-semibold text-[#cac4d0] hover:bg-[#2b2930] transition`

### 5.5 Controles de formulario

- **Input / Select estándar**:
  `w-full px-4 py-3 sm:py-3.5 bg-[#141218] border border-[#3e3c46] rounded-xl text-sm sm:text-base text-[#f3eff4] placeholder:text-[#79747e] focus:bg-[#191720] focus:outline-none focus:ring-2 focus:ring-amber-500/30 focus:border-amber-400 transition`
- **Input / Select dentro de panel hundido (`#141218`)**:
  `w-full px-3.5 py-2.5 sm:py-3 bg-[#211f26] border border-[#3e3c46] rounded-xl text-sm sm:text-base font-mono font-semibold text-[#e6e1e5] focus:outline-none focus:border-amber-400`
- **Input destacado (p. ej. precio final)**:
  `w-full px-3.5 py-2.5 sm:py-3 bg-[#2d1b46] border border-[#7c3aed]/50 rounded-xl text-base sm:text-lg font-mono text-[#eaddff] font-bold focus:outline-none focus:border-[#d0bcff]`
- **Textarea**:
  `w-full p-4 sm:p-5 bg-[#141218] border border-[#3e3c46] rounded-xl text-sm sm:text-base focus:bg-[#191720] focus:outline-none focus:ring-2 focus:ring-amber-500/30 focus:border-amber-400 transition leading-relaxed font-normal text-[#f3eff4] placeholder-[#79747e]`
- **Checkbox**:
  `w-4 h-4 rounded text-purple-500 focus:ring-0 bg-[#141218] border-[#49454f] accent-[#d0bcff]`
- **Chips / toggles seleccionables**:
  - Inactivo:
    `bg-[#141218] border-[#33303a] text-[#cac4d0] hover:bg-[#24222a] hover:text-[#e6e1e5]`
  - Activo: `bg-[#3d2410] border-amber-400 text-amber-200 shadow-sm`

### 5.6 Tablas y vista móvil

- Tabla escritorio: `w-full text-left border-collapse`
- Cabecera `<tr>`:
  `border-b border-[#2d2b35] bg-[#24222a] text-xs font-bold text-[#938f99] uppercase tracking-wider`
- Fila `<tr>`: `hover:bg-[#25222c]/60 transition group`
- En pantallas pequeñas (`< md`), sustituir la tabla ancha por una lista
  vertical de tarjetas independientes para evitar scroll horizontal forzado.

### 5.7 Barra flotante móvil, modales y toasts

- **Barra rápida móvil (`md:hidden`)**:
  `fixed bottom-14 inset-x-3 z-40 bg-[#1e1b24]/95 backdrop-blur-md border border-[#3e3c46] rounded-2xl p-2 flex items-center justify-between gap-1.5 no-print shadow-2xl shadow-black/60`
- **Modal de confirmación** (evitar `window.confirm` / `window.alert`):
  - Backdrop:
    `fixed inset-0 z-50 bg-black/75 backdrop-blur-xs items-center justify-center p-4 no-print`
  - Caja:
    `bg-[#211f26] rounded-2xl max-w-md w-full p-6 shadow-2xl border border-[#3e3c46] space-y-4`
- **Contenedor de toasts**:
  `fixed bottom-32 md:bottom-5 right-3 sm:right-5 left-3 sm:left-auto z-50 flex flex-col gap-2 pointer-events-none`
  - Toast individual:
    `pointer-events-auto flex items-center gap-2.5 px-4 py-3 rounded-xl shadow-2xl border-l-4 text-xs sm:text-sm font-medium transition-all duration-300`
  - Éxito: `bg-[#2b2930] text-[#f3eff4] border-[#d0bcff]`
  - Aviso: `bg-[#382210] text-amber-100 border-amber-400`

---

## 6. CSS base, scrollbar, impresión y accesibilidad

```css
/* Scrollbar oscuro */
::-webkit-scrollbar {
  width: 8px;
  height: 8px;
}
::-webkit-scrollbar-track {
  background: #141218;
  border-radius: 4px;
}
::-webkit-scrollbar-thumb {
  background: #36343b;
  border: 2px solid #141218;
  border-radius: 4px;
}
::-webkit-scrollbar-thumb:hover {
  background: #49454f;
}

/* Ocultar flechas nativas en inputs numéricos */
input[type="number"]::-webkit-inner-spin-button,
input[type="number"]::-webkit-outer-spin-button {
  -webkit-appearance: none;
  margin: 0;
}
input[type="number"] {
  -moz-appearance: textfield;
}

/* Evitar zoom automático en móvil y desbordamiento horizontal */
@media (max-width: 767px) {
  input,
  select,
  textarea {
    font-size: 16px !important;
  }
}
html,
body {
  max-width: 100%;
  overflow-x: hidden;
}

/* Modo claro automático al imprimir */
@media print {
  .no-print {
    display: none !important;
  }
  body {
    color: #000 !important;
    background: #fff !important;
  }
  .print-shadow-none {
    box-shadow: none !important;
    border: 1px solid #cbd5e1 !important;
  }
  main {
    max-width: 100% !important;
    padding: 0 !important;
  }
  input,
  select,
  textarea {
    background: transparent !important;
    border-color: #cbd5e1 !important;
  }
}
```

### Pautas de accesibilidad

- Añadir `aria-label` descriptivo en todos los botones de icono, acciones
  repetidas en filas y controles de la barra móvil.
- Usar `sr-only` en checkboxes ocultos dentro de chips seleccionables para
  mantener navegación por teclado y lectores de pantalla.
- Mantener la selección de texto accesible con
  `selection:bg-[#4f378b] selection:text-[#eaddff]`.
- Respetar el alto contraste en botones primarios (`#381e72` sobre `#d0bcff` y
  `#2a1700` sobre `amber-500`).
