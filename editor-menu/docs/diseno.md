# Diseño de la SPA — Editor de Menús Semanales

Documento de arquitectura y diseño funcional para la miniaplicación **Editor de
Menús Semanales**, alineado con el sistema visual de [estilo.md](estilo.md) y
preparado para su futura integración dentro de la suite de **Escandallos**.

---

## 1. Objetivos y alcance

- Permitir al responsable del restaurante redactar y mantener el menú semanal de
  **lunes a domingo**.
- Cada día puede encontrarse en uno de tres estados: **Con menú** (`menu`),
  **Sin menú** (`no_menu`, abierto sin servicio de menú del día) o **Cerrado**
  (`closed`, descanso semanal), conservando en cualquier caso los platos ya
  introducidos por si vuelve a activarse.
- Cada día con menú contempla:
  - **3 primeros platos**.
  - **3 segundos platos**.
  - **3 platos combinados** (con acompañamiento del día).
  - **Acompañamientos por día** (lista reutilizable y editable que aplica
    exclusivamente a los platos combinados de ese día).
- Incluir metadatos semanales: fecha de inicio (normalizada a lunes), título del
  menú, precio de menú completo, precio de solo primero, precio de plato
  combinado, moneda y nota general (pan, bebida, postre o café).
- Permitir la edición cómoda por pestañas (`Lun`–`Dom`) y una **vista resumen
  semanal** pensada también para impresión limpia.
- La generación del menú en **PDF** y la selección desde el catálogo de
  **Escandallos** quedan fuera de esta fase y se definen los puntos de extensión
  para incorporarlas más adelante.

---

## 2. Arquitectura sin build step

Se utiliza **HTML5 + CSS + JavaScript vanilla** con scripts clásicos (`defer`)
bajo un espacio de nombres global `window.MenuSuite`, evitando ES Modules en
navegador para garantizar compatibilidad total tanto en servidor estático como
abriendo `index.html` directamente desde disco (`file://`).

```text
/
├── index.html          # Estructura semántica SPA y carga offline-first de fuentes
├── styles.css          # Tokens :root de docs/estilo.md, componentes y @media print
├── js/
│   ├── model.js        # Esquema versionado, fechas L–D, métricas, validación y demo (sin DOM)
│   ├── storage.js      # Autoguardado localStorage + importar/exportar JSON
│   └── app.js          # Controlador UI: pestañas L–D, vista resumen, modal y toasts
├── tests/
│   └── model.test.js   # Pruebas unitarias de la lógica de dominio (node --test)
└── docs/
    ├── estilo.md       # Sistema de diseño visual
    └── diseno.md       # Este documento
```

---

## 3. Esquema de datos (`schemaVersion: 1`)

```json
{
  "schemaVersion": 1,
  "meta": {
    "weekStart": "2026-12-07",
    "title": "Menú Semanal",
    "menuPrice": "14,50",
    "firstOnlyPrice": "8,50",
    "comboPrice": "11,50",
    "currency": "€",
    "includesNote": "Incluye pan, bebida y postre o café"
  },
  "days": {
    "lunes": {
      "mode": "menu",
      "primeros": ["", "", ""],
      "segundos": ["", "", ""],
      "combinados": ["", "", ""],
      "acompanamientos": ["Patatas fritas caseras", "Ensalada mixta"]
    }
  }
}
```

### Reglas del dominio (`js/model.js`)

- **Fechas locales sin desfase UTC**: `YYYY-MM-DD` se parsea manualmente en hora
  local (`new Date(y, m - 1, d)`), validando desbordamientos de calendario.
  `weekStart` se normaliza siempre al lunes de la semana elegida y a partir de
  él se derivan las fechas de lunes a domingo.
- **Completitud de un día**:
  - `closed`: el día figura como cerrado/descanso.
  - `no_menu`: día abierto sin servicio de menú del día.
  - `complete`: día con menú y los 9 platos rellenos
    (`3 primeros + 3 segundos + 3 combinados`) y al menos 1 acompañamiento
    (`acompanamientos.length > 0`).
  - `partial`: día con menú y algún campo relleno, pero sin alcanzar el estado
    `complete`.
  - `empty`: día con menú sin platos ni acompañamientos.
- **Validación en importación (`normalizeWeek`)**: comprueba estructura mínima
  (`raw` objeto con `days` objeto), normaliza `mode` a `"menu"`, `"no_menu"` o
  `"closed"` (migrando automáticamente `closed: true/false` de versiones
  previas), garantiza arrays `primeros`, `segundos` y `combinados` de longitud
  exacta 3 (migrando automáticamente `combinado` único si proviene de un archivo
  anterior), `acompanamientos` normalizados y sin duplicados (insensible a
  mayúsculas/minúsculas).

---

## 4. Flujo de interfaz

1. **Cabecera _sticky_**: marca **Menú** `Semanal` (`Suite Escandallos`) y
   acciones globales: **Demo**, **Importar JSON**, **Limpiar** (con modal de
   confirmación propio, sin `window.confirm`) y CTA primario **Exportar JSON**.
2. **Resumen KPI superior (5 tarjetas)**: días completos sobre días con menú,
   platos cubiertos, precio de menú completo, precio de solo primero y precio de
   plato combinado (tarjeta destacada lavanda-violeta).
3. **Datos generales de la semana**: selector de semana con rango calculado
   (`Lun DD/MM – Dom DD/MM`), título, nota general y caja hundida de precios.
4. **Editor semanal conmutador (`Editar por día` | `Resumen semanal`)**:
   - **Editar por día**: barra de 7 pestañas (`Lun`–`Dom`) con indicador de
     estado, selector de estado del día (`Con menú` / `Sin menú` / `Cerrado`),
     copiar desde otro día, entradas numeradas de primeros (3), segundos (3),
     platos combinados (3) y gestor de acompañamientos con sugerencias rápidas y
     acción _Aplicar a toda la semana_.
   - **Resumen semanal**: vista panorámica de los 7 días ordenados; al pulsar
     cualquier día se abre en el editor. En `@media print` se muestra
     automáticamente en modo claro.
5. **Barra móvil inferior (`< md`)**: accesos rápidos para alternar vista,
   importar y exportar JSON.

---

## 5. Puntos de extensión futuros

- **Generación de PDF**: podrá consumir directamente el objeto validado por
  `MenuSuite.Model.normalizeWeek()` (que incluye `meta`, `days` y las fechas
  calculadas por `getWeekDateRange(meta.weekStart)`), añadiendo un botón en la
  cabecera conectado al futuro módulo `js/pdf.js`.
- **Integración con la suite Escandallos**: los platos se almacenan por ahora
  como cadenas simples; en una versión futura (`schemaVersion: 2` o propiedades
  adicionales compatibles) cada entrada podrá enlazar un `recipeId` / ficha de
  escandallo manteniendo la compatibilidad hacia atrás desde `normalizeWeek`.
