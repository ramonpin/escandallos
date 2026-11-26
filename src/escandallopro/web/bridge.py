"""Pyodide DOM, Storage, File System Access, Clipboard, and Event helpers."""

from __future__ import annotations

import asyncio
import inspect
import json
from collections.abc import Callable
from typing import Any

import js
from pyodide.ffi import (
    JsException,
    JsNull,
    create_once_callable,
    create_proxy,
    jsnull,
    to_js,
)

from escandallopro.domain.models import StorageQuotaError


def is_nullish(val: Any) -> bool:
    """Return True if val is None or JS null (JsNull in Pyodide)."""
    return val is None or val is jsnull or isinstance(val, JsNull)


def unwrap_js(val: Any) -> Any:
    """Normalize JS null (JsNull) to Python None."""
    return None if is_nullish(val) else val


def closest(el: Any, selector: str) -> Any:
    """Safe Element.closest() that returns Python None instead of JsNull."""
    if is_nullish(el) or not hasattr(el, "closest"):
        return None
    return unwrap_js(el.closest(selector))


def first_file(files: Any) -> Any:
    """Safely extract the first File from a FileList, returning Python None if empty."""
    if is_nullish(files) or getattr(files, "length", 0) <= 0:
        return None
    return unwrap_js(files.item(0))


def js_obj(data: Any) -> Any:
    """Convert Python dicts/lists to plain JS objects/arrays (never JS Maps)."""
    return to_js(data, dict_converter=js.Object.fromEntries)


def is_abort_error(err: BaseException) -> bool:
    """Return True if a JS exception corresponds to user cancellation (AbortError)."""
    if not isinstance(err, JsException):
        return False
    name = getattr(err, "name", "")
    return name == "AbortError" or "AbortError" in str(err)


class EventRegistry:
    """Manage PyProxy event listeners safely across the application lifecycle."""

    def __init__(self) -> None:
        self._entries: list[tuple[Any, str, Any]] = []

    def add(
        self,
        target: Any,
        event_name: str,
        handler: Callable[[Any], Any],
    ) -> None:
        if is_nullish(target):
            return

        def _wrapped(*args: Any) -> Any:
            result = handler(*args)
            if inspect.isawaitable(result):
                return asyncio.ensure_future(result)
            return result

        proxy = create_proxy(_wrapped)
        target.addEventListener(event_name, proxy)
        self._entries.append((target, event_name, proxy))

    def clear(self) -> None:
        for target, event_name, proxy in self._entries:
            try:
                target.removeEventListener(event_name, proxy)
            except Exception:  # noqa: BLE001
                pass
            try:
                proxy.destroy()
            except Exception:  # noqa: BLE001
                pass
        self._entries.clear()


def by_id(element_id: str) -> Any:
    """Lookup an element by ID in document."""
    return unwrap_js(js.document.getElementById(element_id))


def qs(selector: str, root: Any = None) -> Any:
    """Run querySelector on root or document."""
    target = root if not is_nullish(root) else js.document
    return unwrap_js(target.querySelector(selector))


def qsa(selector: str, root: Any = None) -> list[Any]:
    """Run querySelectorAll on root or document and return a Python list."""
    target = root if not is_nullish(root) else js.document
    node_list = target.querySelectorAll(selector)
    return list(node_list)


def schedule_next_frame(fn: Callable[[], Any]) -> None:
    """Invoke fn on the next animation frame without leaking proxies."""

    def _run(_ts: Any) -> None:
        result = fn()
        if inspect.isawaitable(result):
            asyncio.ensure_future(result)

    js.requestAnimationFrame(create_once_callable(_run))


class Debouncer:
    """Asyncio-backed debouncer replacing setTimeout/clearTimeout."""

    def __init__(self) -> None:
        self._task: asyncio.Task[None] | None = None
        self._callback: Callable[[], None] | None = None

    @property
    def is_pending(self) -> bool:
        return self._task is not None and not self._task.done()

    def schedule(self, delay_s: float, callback: Callable[[], None]) -> None:
        self.cancel()
        self._callback = callback

        async def _runner() -> None:
            try:
                await asyncio.sleep(delay_s)
                cb = self._callback
                self._task = None
                self._callback = None
                if cb is not None:
                    cb()
            except asyncio.CancelledError:
                return

        self._task = asyncio.create_task(_runner())

    def flush(self) -> None:
        cb = self._callback
        self.cancel()
        if cb is not None:
            cb()

    def cancel(self) -> None:
        if self._task is not None and not self._task.done():
            self._task.cancel()
        self._task = None
        self._callback = None


class BrowserStorage:
    """StorageProtocol adapter backed by window.localStorage."""

    def get_item(self, key: str) -> str | None:
        try:
            val = unwrap_js(js.window.localStorage.getItem(key))
            return None if val is None else str(val)
        except Exception:  # noqa: BLE001
            return None

    def set_item(self, key: str, value: str) -> None:
        try:
            js.window.localStorage.setItem(key, value)
        except JsException as err:
            err_str = str(err)
            err_name = str(getattr(err, "name", ""))
            err_code = getattr(err, "code", None)
            if (
                err_name == "QuotaExceededError"
                or "QuotaExceededError" in err_str
                or err_code in (22, 1014)
            ):
                raise StorageQuotaError(err_str) from err
            raise

    def remove_item(self, key: str) -> None:
        try:
            js.window.localStorage.removeItem(key)
        except Exception:  # noqa: BLE001
            pass


def get_embedded_pantry_seed() -> list[dict[str, Any]]:
    """Read window.__PANTRY_SEED__ embedded during build."""
    raw = unwrap_js(getattr(js.window, "__PANTRY_SEED__", None))
    if raw is None:
        return []
    py_val = raw.to_py() if hasattr(raw, "to_py") else raw
    return py_val if isinstance(py_val, list) else []


async def fetch_seed_pantry() -> list[dict[str, Any]]:
    """Fetch ./despensa.json from the server."""
    response = await js.fetch("./despensa.json", js_obj({"cache": "no-cache"}))
    if not response.ok:
        raise RuntimeError(f"HTTP {response.status}")
    text = await response.text()
    parsed = json.loads(str(text))
    if not isinstance(parsed, list):
        raise ValueError("Formato de despensa.json inválido")
    return parsed


def download_text_file(
    content: str, filename: str, mime: str = "application/json"
) -> None:
    """Trigger browser file download using Blob + Object URL."""
    blob = js.Blob.new(
        js_obj([content]),
        js_obj({"type": f"{mime};charset=utf-8"}),
    )
    url = js.URL.createObjectURL(blob)
    a = js.document.createElement("a")
    a.href = url
    a.download = filename
    js.document.body.appendChild(a)
    a.click()
    a.remove()

    async def _revoke() -> None:
        await asyncio.sleep(1.0)
        js.URL.revokeObjectURL(url)

    asyncio.create_task(_revoke())


async def save_text_file(
    *,
    content: str,
    filename: str,
    mime: str = "application/json",
    description: str = "Archivo",
    extensions: list[str] | tuple[str, ...] = (".json",),
    existing_handle: Any = None,
) -> dict[str, Any]:
    """Save text via File System Access API when available, else standard download."""
    is_file_origin = str(js.window.location.protocol) == "file:" or not bool(
        js.window.isSecureContext
    )

    if not is_nullish(existing_handle):
        try:
            if hasattr(existing_handle, "queryPermission"):
                permission = await existing_handle.queryPermission(
                    js_obj({"mode": "readwrite"})
                )
                if permission != "granted" and hasattr(
                    existing_handle, "requestPermission"
                ):
                    permission = await existing_handle.requestPermission(
                        js_obj({"mode": "readwrite"})
                    )
                if permission != "granted":
                    raise PermissionError("Permiso de escritura denegado")
            writable = await existing_handle.createWritable()
            await writable.write(content)
            await writable.close()
            return {
                "saved": True,
                "method": "overwrite",
                "name": str(existing_handle.name),
                "handle": existing_handle,
            }
        except Exception as err:  # noqa: BLE001
            if is_abort_error(err):
                return {"saved": False, "cancelled": True, "handle": existing_handle}
            js.console.warn(
                "No se pudo sobrescribir el archivo abierto, se solicitará destino:",
                str(err),
            )

    if not is_file_origin and hasattr(js.window, "showSaveFilePicker"):
        try:
            handle = await js.window.showSaveFilePicker(
                js_obj(
                    {
                        "suggestedName": filename,
                        "types": [
                            {
                                "description": description,
                                "accept": {mime: list(extensions)},
                            }
                        ],
                    }
                )
            )
            writable = await handle.createWritable()
            await writable.write(content)
            await writable.close()
            return {
                "saved": True,
                "method": "picker",
                "name": str(handle.name),
                "handle": handle,
            }
        except Exception as err:  # noqa: BLE001
            if is_abort_error(err):
                return {"saved": False, "cancelled": True, "handle": existing_handle}
            js.console.warn(
                "showSaveFilePicker no disponible o denegado, usando descarga estándar:",
                str(err),
            )

    download_text_file(content, filename, mime)
    return {
        "saved": True,
        "method": "download",
        "name": filename,
        "handle": existing_handle,
        "isFileOrigin": is_file_origin,
    }


async def open_text_file_picker(
    *,
    description: str,
    mime: str,
    extensions: list[str] | tuple[str, ...],
) -> tuple[str, str, str, Any]:
    """Open file via showOpenFilePicker if available.

    Returns (status, content, filename, handle) where status in
    {"ok", "cancelled", "fallback"}.
    """
    is_file_origin = str(js.window.location.protocol) == "file:" or not bool(
        js.window.isSecureContext
    )
    if not is_file_origin and hasattr(js.window, "showOpenFilePicker"):
        try:
            handles = await js.window.showOpenFilePicker(
                js_obj(
                    {
                        "multiple": False,
                        "types": [
                            {
                                "description": description,
                                "accept": {mime: list(extensions)},
                            }
                        ],
                    }
                )
            )
            handle_list = list(handles)
            if not handle_list:
                return ("cancelled", "", "", None)
            handle = handle_list[0]
            file_obj = await handle.getFile()
            text = str(await file_obj.text())
            return ("ok", text, str(file_obj.name), handle)
        except Exception as err:  # noqa: BLE001
            if is_abort_error(err):
                return ("cancelled", "", "", None)
    return ("fallback", "", "", None)


async def copy_text_to_clipboard(text: str) -> bool:
    """Copy text using navigator.clipboard with textarea execCommand fallback."""
    nav = unwrap_js(getattr(js, "navigator", None))
    clipboard = unwrap_js(getattr(nav, "clipboard", None)) if nav is not None else None
    if clipboard is not None and hasattr(clipboard, "writeText"):
        try:
            await clipboard.writeText(text)
            return True
        except Exception:  # noqa: BLE001
            pass

    textarea = js.document.createElement("textarea")
    textarea.value = text
    textarea.setAttribute("readonly", "")
    textarea.style.position = "fixed"
    textarea.style.left = "-9999px"
    textarea.style.top = "-9999px"
    js.document.body.appendChild(textarea)
    textarea.select()
    try:
        return bool(js.document.execCommand("copy"))
    except Exception:  # noqa: BLE001
        return False
    finally:
        js.document.body.removeChild(textarea)


def hide_loading_overlay() -> None:
    """Hide the Pyodide boot splash overlay once the app is ready."""
    loader = by_id("pyodideLoader")
    if loader is not None:
        loader.classList.add("hidden")
        loader.setAttribute("aria-hidden", "true")
