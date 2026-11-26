#!/usr/bin/env python3
"""
build.py - Compilador de EscandalloPro para producción (Pyodide).
Compila Tailwind CSS v4, empaqueta src/escandallopro/ en dist/escandallopro.zip
y ensambla la SPA unificada en dist/ para GitHub Pages.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
SRC_DIR = ROOT_DIR / "src"
VIEWS_DIR = SRC_DIR / "views"
PY_PKG_DIR = SRC_DIR / "escandallopro"

INDEX_PATH = SRC_DIR / "index.html"
STYLES_PATH = SRC_DIR / "styles.css"
SRC_PANTRY = SRC_DIR / "despensa.json"

VIEW_MARKERS: dict[str, Path] = {
    "<!-- __VIEW_ESCANDALLOS__ -->": VIEWS_DIR / "escandallos.html",
    "<!-- __VIEW_DESPENSA__ -->": VIEWS_DIR / "despensa.html",
    "<!-- __VIEW_HORARIOS__ -->": VIEWS_DIR / "horarios.html",
}

DIST_DIR = ROOT_DIR / "dist"
DIST_INDEX = DIST_DIR / "index.html"
DIST_ZIP = DIST_DIR / "escandallopro.zip"
DIST_PANTRY = DIST_DIR / "despensa.json"
NOJEKYLL_PATH = DIST_DIR / ".nojekyll"


def get_tailwind_cmd() -> list[str]:
    """Detecta el binario de Tailwind disponible (local o npx)."""
    local_bin = ROOT_DIR / "node_modules" / ".bin" / "tailwindcss"
    if local_bin.is_file() and os.access(local_bin, os.X_OK):
        return [str(local_bin)]

    system_bin = shutil.which("tailwindcss")
    if system_bin:
        return [system_bin]

    npx_bin = shutil.which("npx")
    if npx_bin:
        return [npx_bin, "--yes", "@tailwindcss/cli"]

    sys.exit("Error: No se encontró tailwindcss ni npx en el sistema.")


def compile_css() -> str:
    """Compila y optimiza Tailwind CSS v4 en un directorio temporal."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_css = Path(tmp_dir) / "styles.min.css"
        cmd = [*get_tailwind_cmd(), "-i", str(STYLES_PATH), "-o", str(tmp_css), "-m"]
        print(f"-> Compilando Tailwind CSS con {' '.join(cmd[:3])}...")
        result = subprocess.run(cmd, cwd=ROOT_DIR, capture_output=True, text=True)
        if result.returncode != 0:
            print("Error en compilación de Tailwind CSS:", file=sys.stderr)
            print(result.stderr, file=sys.stderr)
            sys.exit(result.returncode)

        return tmp_css.read_text(encoding="utf-8").strip()


def read_pantry_raw() -> str:
    """Devuelve el JSON de la despensa validado como texto compacto para incrustarlo."""
    if not SRC_PANTRY.is_file():
        return "[]"
    raw = SRC_PANTRY.read_text(encoding="utf-8")
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as err:
        sys.exit(f"Error: src/despensa.json no es un JSON válido: {err}")
    if not isinstance(parsed, list):
        sys.exit("Error: src/despensa.json debe contener un array de insumos.")
    return json.dumps(parsed, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )


def build_python_archive() -> tuple[bytes, str]:
    """Empaqueta src/escandallopro/ de forma determinista en un ZIP y devuelve (bytes, hash8)."""
    if not PY_PKG_DIR.is_dir():
        sys.exit(f"Error: No se encontró el paquete Python {PY_PKG_DIR}")

    files = sorted(
        path
        for path in PY_PKG_DIR.rglob("*")
        if path.is_file()
        and "__pycache__" not in path.parts
        and not path.name.endswith((".pyc", ".pyo"))
    )
    if not files:
        sys.exit("Error: No hay archivos Python en src/escandallopro/")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in files:
            arcname = file_path.relative_to(SRC_DIR).as_posix()
            info = zipfile.ZipInfo(arcname, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, file_path.read_bytes())

    zip_bytes = buf.getvalue()
    hash8 = hashlib.sha256(zip_bytes).hexdigest()[:8]
    return zip_bytes, hash8


def assemble_spa(css_content: str) -> None:
    """Limpia dist/ y ensambla la SPA unificada con los artefactos necesarios."""
    print("-> Ensamblando SPA Pyodide en dist/...")
    html = INDEX_PATH.read_text(encoding="utf-8")

    if "/* __COMPILED_CSS__ */" not in html:
        sys.exit("Error: No se encontró /* __COMPILED_CSS__ */ en src/index.html")
    if "/* __PANTRY_SEED__ */ []" not in html:
        sys.exit("Error: No se encontró /* __PANTRY_SEED__ */ [] en src/index.html")
    if "__APP_ZIP_URL__" not in html:
        sys.exit("Error: No se encontró __APP_ZIP_URL__ en src/index.html")

    html = html.replace("/* __COMPILED_CSS__ */", css_content)

    for marker, view_path in VIEW_MARKERS.items():
        if marker not in html:
            sys.exit(f"Error: No se encontró el marcador {marker} en src/index.html")
        if not view_path.is_file():
            sys.exit(f"Error: No se encontró la vista {view_path}")
        html = html.replace(marker, view_path.read_text(encoding="utf-8").strip())

    zip_bytes, hash8 = build_python_archive()
    html = html.replace("/* __PANTRY_SEED__ */ []", read_pantry_raw())
    html = html.replace("__APP_ZIP_URL__", f"./escandallopro.zip?v={hash8}")

    if DIST_DIR.is_dir():
        shutil.rmtree(DIST_DIR)
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    DIST_INDEX.write_text(html, encoding="utf-8")
    DIST_ZIP.write_bytes(zip_bytes)
    NOJEKYLL_PATH.write_text("", encoding="utf-8")

    if SRC_PANTRY.is_file():
        shutil.copy2(SRC_PANTRY, DIST_PANTRY)

    html_kb = len(html.encode("utf-8")) / 1024.0
    zip_kb = len(zip_bytes) / 1024.0
    print("✓ Construcción exitosa en dist/:")
    print(f"  - dist/index.html ({html_kb:.1f} KB)")
    print(f"  - dist/escandallopro.zip ({zip_kb:.1f} KB, hash={hash8})")
    print("  - dist/despensa.json")
    print("  - dist/.nojekyll")


def main() -> None:
    start = time.time()
    css_content = compile_css()
    assemble_spa(css_content)
    elapsed = time.time() - start
    print(f"✓ Proceso completado en {elapsed:.2f}s")


if __name__ == "__main__":
    main()
