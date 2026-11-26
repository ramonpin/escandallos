---
name: pyodide-browser-apps
description: >-
  Guides designing, building, migrating, and debugging browser applications
  powered by Python and Pyodide (WebAssembly). Use when writing or maintaining
  Pyodide frontends, JS/DOM bridges, localStorage adapters, or static builds.
---

# Pyodide Browser Applications

## 1. Runtime Selection

- Before pinning a jsDelivr Pyodide CDN URL, check the latest stable release tag
  via GitHub API (`pyodide/pyodide/releases/latest`) and verify the CDN URL
  (`https://cdn.jsdelivr.net/pyodide/v<tag>/full/pyodide.js`).
- Align `requires-python`, `ruff` `target-version`, and CI Python version with
  the Pyodide release's CPython version (e.g., Pyodide `314.0.8` -> CPython
  `3.14`).
- Remember Pyodide requires HTTP/HTTPS (`fetch` + WebAssembly) and fails under
  `file://`; show a clear message in the boot loader if opened via `file://`.

## 2. Architecture: Pure `domain/` vs. `web/`

- Keep business logic, validation, serialization, formatting, and reactive state
  in a pure Python `domain/` package with **zero** imports from `js` or
  `pyodide`, backed by a `Protocol` for persistence (`StorageProtocol`) so the
  entire suite runs under `uv run pytest`.
- Isolate all browser interaction inside `web/bridge.py`.

## 3. Mandatory Pyodide FFI Guardrails

- **`JsNull` is not `None`**: In Pyodide 0.28+/314+, JS `null` arrives as
  `pyodide.ffi.jsnull` (`JsNull`), so `x is None` evaluates to `False`. Never
  call DOM methods or attribute checks directly on raw `getElementById`,
  `querySelector`, `closest`, `localStorage.getItem`, or `FileList.item(0)`
  results. Normalize every boundary through helpers:
  - `is_nullish(val)`: `val is None or val is jsnull or isinstance(val, JsNull)`
  - `unwrap_js(val)`: `None if is_nullish(val) else val`
  - `closest(el, selector)` and `first_file(files)`
- **JS option objects**: Always convert Python dicts passed to Web APIs
  (`showSaveFilePicker`, `showOpenFilePicker`, `fetch`, `scrollTo`, `focus`,
  `Blob`) via `to_js(data, dict_converter=js.Object.fromEntries)` so JS receives
  plain objects instead of `Map`.
- **Event proxies & timers**: Use event delegation on static containers and a
  centralized `EventRegistry` (`create_proxy`) instead of attaching per-row
  listeners on re-render. Prefer `asyncio.create_task` + `asyncio.sleep` for
  debouncing and toasts, and `create_once_callable` for `requestAnimationFrame`.
- **Storage quota**: Catch `JsException` in `localStorage.setItem` and map
  `QuotaExceededError` / codes `22`, `1014` to a domain `StorageQuotaError`.

## 4. Typing, Packaging & CSS

- Provide minimal `.pyi` stubs (`typings/js.pyi`, `typings/pyodide/ffi.pyi`)
  including `JsNull` / `jsnull`, and add `typings` to `ty`'s `extra-paths` so
  `uv run ty check` validates both `domain/` and `web/`.
- Bundle Python sources deterministically into a `.zip` (excluding `__pycache__`
  / `*.pyc`), append a SHA-256 query hash (`?v=<hash8>`), and mount in the
  browser with `pyodide.unpackArchive(buffer, "zip")`.
- If using Tailwind CSS v4, include `@source "./<pkg>/**/*.py";` in CSS and
  verify dynamically toggled classes appear (escaped) in compiled output.
- If the browser logs
  `The WebAssembly exception handling 'try' instruction is deprecated...` on
  `pyodide.asm.wasm`, note it originates in upstream Emscripten/Pyodide builds
  and is non-fatal unless an updated Pyodide build resolves it.
