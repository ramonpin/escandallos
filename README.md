# EscandalloPro

Generador y gestor técnico de escandallos gastronómicos con exportación directa
y compatibilidad para Obsidian (YAML Frontmatter + Dataview + Callouts +
Wikilinks).

## Estructura del Proyecto

```text
.
├── .github/
│   └── workflows/
│       └── deploy.yml   # Despliegue automático a GitHub Pages desde dist/
├── src/
│   ├── index.html       # Plantilla HTML base del generador de escandallos
│   ├── app.js           # Lógica JavaScript cliente (cálculos, estado, exportación)
│   ├── despensa.html    # Plantilla HTML de la SPA editora de despensa.json
│   ├── despensa.js      # Lógica JavaScript del editor de despensa
│   ├── horarios.html    # Plantilla HTML del planificador de horarios semanales
│   ├── horarios.js      # Lógica JavaScript del planificador de horarios
│   ├── styles.css       # Configuración Tailwind CSS v4 y estilos específicos
│   └── despensa.json    # Despensa externa editable (insumos frecuentes, mermas, precios)
├── editor-menu/         # Editor autónomo de menús semanales (HTML + CSS + JS vanilla)
├── dist/                # Directorio único de distribución (generado con `just build`)
│   ├── index.html       # Aplicación autónoma principal para GitHub Pages
│   ├── generador_de_escandallos_pro_para_obsidian.html # Archivo descargable
│   ├── editor_despensa.html # SPA autónoma para editar despensa.json
│   ├── horarios.html    # Planificador autónomo de horarios semanales
│   ├── editor-menu.html # Editor autónomo de menús semanales
│   ├── despensa.json    # Despensa servida desde el origen para la app
│   └── .nojekyll        # Desactiva procesamiento Jekyll en GitHub Pages
├── build.py             # Script de compilación y ensamblado
├── justfile             # Tareas y comandos de automatización (just)
├── package.json         # Dependencias de desarrollo (Tailwind CSS CLI)
└── README.md            # Documentación del proyecto
```

## Despensa Externa (`despensa.json`)

La aplicación carga los insumos frecuentes dinámicamente desde `despensa.json`
en el mismo origen. No se almacena en `localStorage`, lo que te permite mantener
y versionar en Git tu catálogo de ingredientes, precios de compra y porcentajes
de merma habituales con categorías opcionales:

```json
[
  {
    "categoria": "Grasas y Aceites",
    "name": "Aceite de Oliva Virgen Extra",
    "unit": "L",
    "grossQty": 0.08,
    "wastePct": 0,
    "unitPrice": 9.20
  }
]
```

## Editor de Despensa (`editor_despensa.html`)

La aplicación incluye una segunda SPA, accesible desde el botón **Despensa** de
la cabecera principal o directamente en `dist/editor_despensa.html`. Reutiliza
el mismo tema visual y está pensada para editar el catálogo sin tocar el JSON a
mano:

- Carga `despensa.json` desde el mismo origen al arrancar (con los datos
  incluidos en el HTML como respaldo si se abre con `file://`).
- Edición en línea de categoría, nombre, unidad, cantidad bruta, merma y precio,
  con validación inmediata de los campos obligatorios y rangos.
- Búsqueda, filtro por categoría, ordenación por distintos criterios y acciones
  de duplicar, eliminar y reordenar insumos.
- KPIs de número de insumos, categorías, merma media y precio medio, además de
  una vista previa del JSON resultante.
- **Abrir JSON** y **Guardar JSON** con selector nativo de archivos (File System
  Access API en HTTPS/localhost) o descarga estándar como fallback.
- Copia del JSON al portapapeles y atajo `Ctrl/Cmd + S` para guardar.

Al guardar desde el navegador, recuerda sustituir el archivo `src/despensa.json`
del proyecto por el JSON descargado y volver a compilar con `just build` para
publicarlo.

## Horarios Semanales (`horarios.html`)

Página accesible desde el botón **reloj** de la cabecera principal o
directamente en `dist/horarios.html`, pensada para planificar el horario semanal
de un empleado:

- Tabla con una fila por día de la semana y dos turnos por día: **mañana**
  (10:00–17:00) y **tarde** (17:00–24:00), con intervalos de 15 minutos.
- Las horas de inicio y fin de cada turno se eligen con comboboxes. Al fijar una
  de ellas, el otro combobox solo ofrece horas compatibles (el fin siempre es
  posterior al inicio).
- Columna con el total diario (suma de ambos turnos) y pie de tabla con el total
  de horas semanales, además de KPIs de días trabajados y media diaria.
- Los turnos incompletos (con una sola hora fijada) se señalan y no computan.
- Campo **Empleado** con el nombre de la persona. El horario y el nombre se
  guardan automáticamente en `localStorage` del navegador.
- **Guardar** (o `Ctrl/Cmd + S`) graba el horario como `horario_<empleado>.json`
  (los espacios pasan a `_` y se eliminan los caracteres no válidos en nombres
  de archivo). Exige haber indicado el nombre. **Abrir** carga de nuevo un
  horario guardado.
- **Imprimir** genera una hoja A4 vertical de una sola página, en blanco y
  negro, con el nombre del empleado, la tabla de turnos y el total semanal. Si
  no hay nombre, se deja una línea para escribirlo a mano.
- Se pueden vaciar los turnos de un día o de toda la semana.

Formato del archivo JSON:

```json
{
  "empleado": "Ana García",
  "horario": [
    {
      "day": "Lunes",
      "morning": { "start": "10:00", "end": "14:30" },
      "evening": { "start": "20:00", "end": "24:00" }
    }
  ],
  "totalSemanal": "8 h 30 min"
}
```

## Editor de Menús Semanales (`editor-menu.html`)

La suite incluye también el editor de cartas y menús semanales ubicado en
`editor-menu/`. Durante la compilación (`just build`), se ensambla como un
archivo único autónomo con CSS y JS incrustados en `dist/editor-menu.html`,
accesible desde el botón de hoja de papel en la cabecera principal o
directamente por URL (`/editor-menu.html` en GitHub Pages).

## Despliegue en GitHub Pages

El proyecto incluye un flujo de trabajo de GitHub Actions
([`.github/workflows/deploy.yml`](.github/workflows/deploy.yml)) que compila la
aplicación en cada _push_ a la rama `main` y sirve los archivos exclusivamente
desde la carpeta `dist/`.

### Configuración en GitHub:

1. Ve a tu repositorio en GitHub: **Settings** > **Pages**.
2. En **Build and deployment** > **Source**, selecciona **GitHub Actions**.
3. Al hacer push a `main`, el workflow compilará y publicará la aplicación
   automáticamente bajo HTTPS.

## Guardado y Selector de Carpetas del Sistema

Por políticas de seguridad de los navegadores (W3C File System Access API), la
función `showSaveFilePicker()` que permite elegir la carpeta de destino en el
diálogo del sistema solo está permitida en orígenes seguros (`http://localhost`
o `https://`), y está bloqueada en URLs con protocolo `file:///`.

- **En GitHub Pages (HTTPS) o localhost:** Al pulsar "Guardar .md en
  Carpeta...", el navegador abre el diálogo nativo del sistema para elegir la
  carpeta de destino (ej. tu bóveda de Obsidian).
- **En `file:///`:** El archivo se descarga automáticamente en tu carpeta de
  Descargas habitual mediante el mecanismo estándar, sin mostrar errores de
  permisos.

Para utilizar el selector de carpetas en desarrollo local:

```bash
just serve
```

Y abre en tu navegador: [http://localhost:8080](http://localhost:8080).

## Comandos disponibles (Just)

```bash
just              # Muestra las recetas disponibles
just build        # Compila el CSS y genera los archivos en dist/
just check        # Valida la sintaxis de JavaScript (src/ y editor-menu/js/)
just test         # Ejecuta la batería de tests unitarios y de integración
just serve        # Inicia servidor local en http://localhost:8080 desde dist/
just install      # Instala dependencias npm (Tailwind CSS v4)
just watch        # Modo desarrollo: reconstruye al modificar archivos en src/
just clean        # Limpia archivos temporales de compilación (dist/)
```
