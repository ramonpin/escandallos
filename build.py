#!/usr/bin/env python3
"""
build.py - Compilador de EscandalloPro para producción.
Ensambla la SPA unificada (src/index.html + src/views/* + src/core/* + módulos)
y genera los artefactos de distribución en dist/ para GitHub Pages.
"""

import json
import os
import shutil
import subprocess
import sys
import time

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_DIR = os.path.join(ROOT_DIR, "src")
VIEWS_DIR = os.path.join(SRC_DIR, "views")
CORE_DIR = os.path.join(SRC_DIR, "core")

INDEX_PATH = os.path.join(SRC_DIR, "index.html")
STYLES_PATH = os.path.join(SRC_DIR, "styles.css")
SRC_PANTRY = os.path.join(SRC_DIR, "despensa.json")

VIEW_MARKERS = {
    "<!-- __VIEW_ESCANDALLOS__ -->": os.path.join(VIEWS_DIR, "escandallos.html"),
    "<!-- __VIEW_DESPENSA__ -->": os.path.join(VIEWS_DIR, "despensa.html"),
    "<!-- __VIEW_HORARIOS__ -->": os.path.join(VIEWS_DIR, "horarios.html"),
}

JS_BUNDLE_FILES = [
    os.path.join(CORE_DIR, "utils.js"),
    os.path.join(CORE_DIR, "store.js"),
    os.path.join(CORE_DIR, "ui.js"),
    os.path.join(SRC_DIR, "app.js"),
    os.path.join(SRC_DIR, "despensa.js"),
    os.path.join(SRC_DIR, "horarios.js"),
    os.path.join(SRC_DIR, "main.js"),
]

DIST_DIR = os.path.join(ROOT_DIR, "dist")
COMPILED_CSS = os.path.join(DIST_DIR, "styles.min.css")
DIST_INDEX = os.path.join(DIST_DIR, "index.html")
OUTPUT_HTML = os.path.join(DIST_DIR, "generador_de_escandallos_pro_para_obsidian.html")
DIST_DESPENSA_HTML = os.path.join(DIST_DIR, "editor_despensa.html")
DIST_HORARIOS_HTML = os.path.join(DIST_DIR, "horarios.html")
DIST_PANTRY = os.path.join(DIST_DIR, "despensa.json")
NOJEKYLL_PATH = os.path.join(DIST_DIR, ".nojekyll")


def get_tailwind_cmd():
    """Detecta el binario de Tailwind disponible (local o npx)."""
    local_bin = os.path.join(ROOT_DIR, "node_modules", ".bin", "tailwindcss")
    if os.path.isfile(local_bin) and os.access(local_bin, os.X_OK):
        return [local_bin]

    system_bin = shutil.which("tailwindcss")
    if system_bin:
        return [system_bin]

    npx_bin = shutil.which("npx")
    if npx_bin:
        return [npx_bin, "--yes", "@tailwindcss/cli"]

    sys.exit("Error: No se encontró tailwindcss ni npx en el sistema.")


def compile_css():
    """Compila y optimiza Tailwind CSS v4."""
    os.makedirs(DIST_DIR, exist_ok=True)
    cmd = get_tailwind_cmd() + ["-i", STYLES_PATH, "-o", COMPILED_CSS, "-m"]
    print(f"-> Compilando Tailwind CSS con {' '.join(cmd[:3])}...")
    result = subprocess.run(cmd, cwd=ROOT_DIR, capture_output=True, text=True)
    if result.returncode != 0:
        print("Error en compilación de Tailwind CSS:", file=sys.stderr)
        print(result.stderr, file=sys.stderr)
        sys.exit(result.returncode)

    with open(COMPILED_CSS, "r", encoding="utf-8") as f:
        return f.read().strip()


def read_pantry_raw():
    """Devuelve el JSON de la despensa validado como texto compacto para incrustarlo."""
    if not os.path.isfile(SRC_PANTRY):
        return "[]"
    with open(SRC_PANTRY, "r", encoding="utf-8") as f:
        raw = f.read()
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as err:
        sys.exit(f"Error: src/despensa.json no es un JSON válido: {err}")
    if not isinstance(parsed, list):
        sys.exit("Error: src/despensa.json debe contener un array de insumos.")
    return json.dumps(parsed, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def build_js_bundle():
    """Construye los bloques <script> en orden de dependencia."""
    blocks = []
    for path in JS_BUNDLE_FILES:
        if not os.path.isfile(path):
            sys.exit(f"Error: No se encontró el módulo JS {path}")
        with open(path, "r", encoding="utf-8") as f:
            code = f.read().replace("</script", "<\\/script")
        rel = os.path.relpath(path, ROOT_DIR)
        blocks.append(f"<!-- {rel} -->\n<script>\n{code}\n</script>")
    return "\n\n".join(blocks)


def assemble_spa(css_content):
    """Ensambla la SPA unificada en dist/index.html y la copia autónoma."""
    print("-> Ensamblando SPA unificada en dist/...")
    with open(INDEX_PATH, "r", encoding="utf-8") as f:
        html = f.read()

    if "/* __COMPILED_CSS__ */" not in html:
        sys.exit("Error: No se encontró /* __COMPILED_CSS__ */ en src/index.html")
    if "/* __PANTRY_SEED__ */ []" not in html:
        sys.exit("Error: No se encontró /* __PANTRY_SEED__ */ [] en src/index.html")
    if "<!-- __BUNDLE_JS__ -->" not in html:
        sys.exit("Error: No se encontró <!-- __BUNDLE_JS__ --> en src/index.html")

    html = html.replace("/* __COMPILED_CSS__ */", css_content)

    for marker, view_path in VIEW_MARKERS.items():
        if marker not in html:
            sys.exit(f"Error: No se encontró el marcador {marker} en src/index.html")
        if not os.path.isfile(view_path):
            sys.exit(f"Error: No se encontró la vista {view_path}")
        with open(view_path, "r", encoding="utf-8") as vf:
            html = html.replace(marker, vf.read().strip())

    html = html.replace("/* __PANTRY_SEED__ */ []", read_pantry_raw())
    html = html.replace("<!-- __BUNDLE_JS__ -->", build_js_bundle())

    os.makedirs(DIST_DIR, exist_ok=True)

    with open(DIST_INDEX, "w", encoding="utf-8") as f:
        f.write(html)

    with open(OUTPUT_HTML, "w", encoding="utf-8") as f:
        f.write(html)

    with open(NOJEKYLL_PATH, "w", encoding="utf-8") as f:
        f.write("")

    if os.path.isfile(SRC_PANTRY):
        shutil.copy2(SRC_PANTRY, DIST_PANTRY)

    size_kb = len(html.encode("utf-8")) / 1024
    print("✓ Construcción exitosa en dist/:")
    print(f"  - dist/index.html ({size_kb:.1f} KB)")
    print(f"  - dist/generador_de_escandallos_pro_para_obsidian.html ({size_kb:.1f} KB)")
    print("  - dist/despensa.json")
    print("  - dist/.nojekyll")


def write_redirect_stub(output_path, target_hash, title):
    """Genera una redirección ligera desde URLs legacy a la SPA unificada."""
    target = f"./index.html#{target_hash}"
    stub = f"""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta http-equiv="refresh" content="0; url={target}">
    <title>{title} — Redirigiendo…</title>
    <script>window.location.replace("{target}");</script>
</head>
<body style="background:#121214;color:#e6e1e5;font-family:system-ui,sans-serif;padding:2rem;">
    <p>Redirigiendo a <a href="{target}" style="color:#d0bcff;">EscandalloPro ({target_hash})</a>…</p>
</body>
</html>
"""
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(stub)
    print(f"  - {os.path.relpath(output_path, ROOT_DIR)} -> {target}")


def main():
    start = time.time()
    css_content = compile_css()
    assemble_spa(css_content)
    write_redirect_stub(DIST_DESPENSA_HTML, "despensa", "DespensaPro")
    write_redirect_stub(DIST_HORARIOS_HTML, "horarios", "HorarioPro")
    elapsed = time.time() - start
    print(f"✓ Proceso completado en {elapsed:.2f}s")


if __name__ == "__main__":
    main()
