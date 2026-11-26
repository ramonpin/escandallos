set shell := ["bash", "-uc"]

# Muestra la lista de recetas disponibles
default:
    @just --list

# Instala las dependencias de desarrollo (Python con uv y Tailwind CSS v4)
install:
    uv sync
    npm install

# Formatea el código Python con ruff
fmt:
    uv run ruff format .

# Ejecuta el linter ruff sobre el proyecto
lint:
    uv run ruff check .

# Verifica los tipos estáticos con ty
typecheck:
    uv run ty check

# Ejecuta la batería de tests unitarios y de integración
test:
    uv run pytest

# Ejecuta lint, typecheck y tests
check: lint typecheck test

# Compila el CSS, empaqueta Python y ensambla la SPA unificada en dist/
build:
    uv run python build.py

# Inicia un servidor web local sirviendo la carpeta dist/
run port="8080":
    @if [ ! -d "dist" ] || [ ! -f "dist/index.html" ] || [ ! -f "dist/escandallopro.zip" ]; then \
        echo "Carpeta dist/ incompleta. Compilando primero..."; \
        just build; \
    fi
    @echo "Iniciando servidor local en http://localhost:{{port}} desde dist/..."
    @echo "Abre http://localhost:{{port}} en el navegador para usar la aplicación."
    uv run python -m http.server {{port}} --directory dist

# Alias de run para compatibilidad
serve port="8080": (run port)

# Modo desarrollo: reconstruye automáticamente al modificar archivos en src/
watch:
    @echo "Observando cambios en src/ (pulsa Ctrl+C para detener)..."
    npx --yes chokidar-cli "src/**/*" -c "just build"

# Limpia el directorio de distribución temporal
clean:
    rm -rf dist
    @echo "✓ Directorio dist/ limpiado."
