# EscandalloPro

Suite integrada para gestión culinaria en el navegador impulsada por **Python +
Pyodide (WebAssembly)**: generador técnico de escandallos con exportación a
Obsidian (YAML Frontmatter + Dataview + Callouts + Wikilinks), catálogo vivo de
despensa y planificador de horarios del equipo.

## Arquitectura e Integración

La aplicación se compila como una **SPA estática** (`dist/index.html` +
`dist/escandallopro.zip`) que se ejecuta íntegramente en el navegador con
**Pyodide v314.0.8** (CPython 3.14), sin servidor ni backend. Toda la
información entre sesiones se guarda en el `localStorage` del navegador y se
sincroniza al instante entre módulos:

- **Navegación por hash sin recargas:**
  - `#escandallos`: biblioteca de escandallos y generador Markdown para
    Obsidian.
  - `#despensa`: catálogo editable de insumos, mermas y precios.
  - `#horarios`: cuadrante semanal para múltiples empleados e impresión A4.
- **Despensa viva ↔ Escandallos:**
  - Los cambios realizados en Despensa se guardan en `localStorage` y quedan
    disponibles inmediatamente en el buscador de Escandallos.
  - Si un insumo cambia de precio o merma en Despensa, los escandallos afectados
    muestran un aviso con actualización asistida (individual o en bloque).
  - Los ingredientes libres añadidos en un escandallo pueden guardarse en la
    Despensa con un clic (`+ Despensa`).
- **Horarios → Escandallos:** los nombres de empleados dados de alta en Horarios
  se sugieren automáticamente en el campo **Chef / Responsable**.
- **Copia de seguridad global (`Datos`):** permite exportar todo el espacio de
  trabajo (despensa, escandallos y horarios) en un único archivo `.json` e
  importarlo en otro navegador en modo _Combinar_ o _Reemplazar todo_.

> [!NOTE] Pyodide descarga su runtime desde jsDelivr y carga
> `./escandallopro.zip` por `fetch`, por lo que requiere abrir la app a través
> de HTTP/HTTPS (en local, usa `just run`) y no directamente mediante `file://`.

## Estructura del Proyecto

```text
.
├── .github/
│   └── workflows/
│       └── deploy.yml              # CI (ruff, ty, build, pytest) y GitHub Pages
├── src/
│   ├── index.html                  # Cascarón SPA y cargador mínimo de Pyodide
│   ├── styles.css                  # Tailwind CSS v4 y reglas de impresión A4
│   ├── despensa.json               # Catálogo semilla inicial (insumos, mermas, precios)
│   ├── views/
│   │   ├── escandallos.html        # Vista HTML de Escandallos
│   │   ├── despensa.html           # Vista HTML de Despensa
│   │   └── horarios.html           # Vista HTML de Horarios
│   └── escandallopro/
│       ├── domain/                 # Lógica pura CPython/Pyodide (sin js/DOM)
│       │   ├── models.py           # TypedDicts y StorageProtocol
│       │   ├── utils.py            # Formato es-ES, redondeo Decimal, unidades
│       │   ├── store.py            # Capa reactiva en localStorage, migración y backup
│       │   ├── escandallos.py      # Cálculos, Markdown Obsidian, búsqueda despensa
│       │   ├── despensa.py         # Normalización, validación y estadísticas
│       │   └── horarios.py         # Turnos, duraciones y serialización JSON
│       └── web/                    # Adaptadores navegador sobre Pyodide
│           ├── bridge.py           # Helpers DOM, proxies, File System Access, clipboard
│           ├── ui.py               # Router hash, toasts, modales y gestor de backup
│           ├── escandallos_view.py # Controlador DOM de Escandallos
│           ├── despensa_view.py    # Controlador DOM de Despensa
│           ├── horarios_view.py    # Controlador DOM de Horarios
│           └── main.py             # Arranque async boot() en Pyodide
├── typings/                        # Stubs .pyi para `js` y `pyodide` (ty check)
├── tests/                          # Tests unitarios y de integración (pytest)
├── dist/                           # Distribución compilada con `just build`
├── build.py                        # Script de compilación CSS, ZIP Python y SPA
├── justfile                        # Tareas y comandos de automatización (just)
├── pyproject.toml                  # Dependencias Python (uv), ruff, ty y pytest
└── package.json                    # Tailwind CSS v4 CLI
```

## Despensa (`despensa.json` y `localStorage`)

Al abrir la aplicación por primera vez, el catálogo se inicializa desde
`./despensa.json` (o desde la semilla incrustada) y se guarda en `localStorage`
bajo las claves `escandalloPro.v2.*`:

```json
[
  {
    "categoria": "Grasas y Aceites",
    "name": "Aceite de Oliva Virgen Extra",
    "unit": "L",
    "grossQty": 1,
    "wastePct": 0,
    "unitPrice": 5
  }
]
```

- Tus ediciones locales tienen prioridad entre sesiones.
- Desde **Catálogo base** en la pestaña Despensa puedes combinar novedades o
  restablecer los datos desde `./despensa.json`.
- Si deseas versionar en Git tus cambios de catálogo, usa **Exportar JSON** para
  descargar `despensa.json`, sustituye `src/despensa.json` y recompila con
  `just build`.

## Horarios Semanales

- Soporta múltiples empleados con selector de pestañas, duplicado, eliminación y
  un panel de **Resumen Semanal del Equipo**.
- Cada empleado tiene turnos de **mañana** (`10:00–17:00`) y **tarde**
  (`17:00–24:00`) en intervalos de 15 minutos.
- **Imprimir A4** imprime el horario individual en una hoja A4 vertical en
  blanco y negro; **Imprimir equipo** genera el cuadrante conjunto del equipo.
- **Abrir .json** / **Exportar .json** mantiene compatibilidad con archivos
  `horario_<empleado>.json`.

## Despliegue en GitHub Pages

El flujo de GitHub Actions
([`.github/workflows/deploy.yml`](.github/workflows/deploy.yml)) valida formato
(`ruff format --check`), linting (`ruff check`), tipos (`ty check`), compila
`dist/` con `uv run python build.py`, ejecuta `uv run pytest` y publica `dist/`
en GitHub Pages en cada _push_ a `main`.

## Comandos disponibles (Just)

```bash
just              # Muestra las recetas disponibles
just install      # Instala dependencias Python (uv) y npm (Tailwind CSS v4)
just fmt          # Formatea el código Python con ruff
just lint         # Ejecuta ruff check sobre el proyecto
just typecheck    # Ejecuta ty check (verificación de tipos)
just test         # Ejecuta la batería de tests con pytest
just check        # Ejecuta lint, typecheck y test
just build        # Compila CSS, empaqueta escandallopro.zip y ensambla dist/
just run          # Inicia servidor local en http://localhost:8080 desde dist/
just watch        # Modo desarrollo: reconstruye al modificar archivos en src/
just clean        # Limpia archivos temporales de compilación (dist/)
```
