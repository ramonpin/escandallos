# EscandalloPro

Suite integrada para gestión culinaria en navegador (GitHub Pages y uso
offline): generador técnico de escandallos con exportación a Obsidian (YAML
Frontmatter + Dataview + Callouts + Wikilinks), catálogo vivo de despensa y
planificador de horarios del equipo.

## Arquitectura e Integración

La aplicación se compila como una **SPA unificada** (`dist/index.html`) que no
requiere servidor ni backend. Toda la información entre sesiones se guarda en el
`localStorage` del navegador y se sincroniza al instante entre módulos:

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

## Estructura del Proyecto

```text
.
├── .github/
│   └── workflows/
│       └── deploy.yml       # Despliegue automático a GitHub Pages desde dist/
├── src/
│   ├── index.html           # Cascarón SPA unificado
│   ├── main.js              # Arranque de la aplicación y router
│   ├── styles.css           # Tailwind CSS v4 y reglas de impresión A4
│   ├── app.js               # Módulo de Escandallos y exportación Obsidian
│   ├── despensa.js          # Módulo de Despensa
│   ├── horarios.js          # Módulo de Horarios del equipo
│   ├── despensa.json        # Catálogo semilla inicial (insumos, mermas, precios)
│   ├── core/
│   │   ├── utils.js         # Utilidades compartidas (formato, unidades, ficheros)
│   │   ├── store.js         # Capa reactiva en localStorage, migración y backup
│   │   └── ui.js            # Router hash, toasts, modales y gestor de backup
│   └── views/
│       ├── escandallos.html # Vista HTML de Escandallos
│       ├── despensa.html    # Vista HTML de Despensa
│       └── horarios.html    # Vista HTML de Horarios
├── dist/                    # Distribución compilada con `just build`
│   ├── index.html           # SPA unificada principal para GitHub Pages
│   ├── generador_de_escandallos_pro_para_obsidian.html # Copia autónoma descargable
│   ├── editor_despensa.html # Redirección a ./index.html#despensa
│   ├── horarios.html        # Redirección a ./index.html#horarios
│   ├── despensa.json        # Catálogo semilla servido desde el origen
│   └── .nojekyll            # Desactiva procesamiento Jekyll en GitHub Pages
├── tests/                   # Tests unitarios y de integración (`node --test`)
├── build.py                 # Script de compilación y ensamblado
├── justfile                 # Tareas y comandos de automatización (just)
└── package.json             # Dependencias de desarrollo (Tailwind CSS CLI)
```

## Despensa (`despensa.json` y `localStorage`)

Al abrir la aplicación por primera vez, el catálogo se inicializa desde
`./despensa.json` (o desde la semilla incrustada si se abre con `file://`) y se
guarda en `localStorage` bajo las claves `escandalloPro.v2.*`:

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
([`.github/workflows/deploy.yml`](.github/workflows/deploy.yml)) ejecuta
`npm test`, compila con `python3 build.py` y publica `dist/` en GitHub Pages en
cada _push_ a `main`.

Las rutas anteriores (`editor_despensa.html` y `horarios.html`) se mantienen
como redirecciones automáticas hacia `#despensa` y `#horarios` dentro de
`index.html`.

## Comandos disponibles (Just)

```bash
just              # Muestra las recetas disponibles
just build        # Compila el CSS y ensambla la SPA en dist/
just check        # Valida la sintaxis de JavaScript de todos los módulos
just test         # Ejecuta la batería de tests unitarios y de integración
just serve        # Inicia servidor local en http://localhost:8080 desde dist/
just install      # Instala dependencias npm (Tailwind CSS v4)
just watch        # Modo desarrollo: reconstruye al modificar archivos en src/
just clean        # Limpia archivos temporales de compilación (dist/)
```
