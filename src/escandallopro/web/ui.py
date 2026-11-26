"""Shared SPA UI shell: toasts, modals, hash router, nav badges, and global backup."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, Protocol

import js

from escandallopro.domain.store import Store
from escandallopro.domain.utils import (
    escape_html,
    format_number,
    normalize_unit,
    round_to,
)

from .bridge import (
    EventRegistry,
    by_id,
    first_file,
    js_obj,
    qsa,
    save_text_file,
    schedule_next_frame,
)

VALID_VIEWS: tuple[str, ...] = ("escandallos", "despensa", "horarios")

VIEW_TITLES: dict[str, str] = {
    "escandallos": "EscandalloPro | Gestión Culinaria & Obsidian",
    "despensa": "EscandalloPro | Catálogo de Despensa",
    "horarios": "EscandalloPro | Horarios Semanales del Equipo",
}


class ViewProtocol(Protocol):
    def mount(self) -> None: ...
    def on_activate(self) -> None: ...
    def on_deactivate(self) -> None: ...


class AppUI:
    """Shared shell controller for EscandalloPro."""

    def __init__(self) -> None:
        self._active_view = "escandallos"
        self._pending_primary: Callable[[], None] | None = None
        self._pending_secondary: Callable[[], None] | None = None
        self._store: Store | None = None
        self._views: dict[str, ViewProtocol] = {}
        self._pending_backup_mode = "merge"
        self._events = EventRegistry()

    def get_active_view(self) -> str:
        return self._active_view

    def show_toast(self, message: str, toast_type: str = "success") -> None:
        container = by_id("toastContainer")
        if container is None:
            return

        toast = js.document.createElement("div")
        bg_class = (
            "bg-[#2b2930] text-[#f3eff4] border-[#d0bcff]"
            if toast_type == "success"
            else "bg-[#382210] text-amber-100 border-amber-400"
        )
        toast.className = (
            f"pointer-events-auto flex items-center gap-2.5 px-4 py-3 rounded-xl "
            f"shadow-2xl border-l-4 text-xs sm:text-sm font-medium transition-all "
            f"duration-300 {bg_class}"
        )
        icon = "✨" if toast_type == "success" else "⚠️"
        toast.innerHTML = (
            f'<span class="text-base">{icon}</span><span>{escape_html(message)}</span>'
        )
        container.appendChild(toast)

        async def _dismiss() -> None:
            await asyncio.sleep(3.4)
            toast.style.opacity = "0"
            toast.style.transform = "translateY(8px)"
            await asyncio.sleep(0.3)
            toast.remove()

        asyncio.create_task(_dismiss())

    def close_confirm(self) -> None:
        modal = by_id("confirmModal")
        if modal is None:
            return
        modal.classList.add("hidden")
        modal.classList.remove("flex")
        self._pending_primary = None
        self._pending_secondary = None

    def open_modal(
        self,
        *,
        title: str,
        message: str,
        confirm_label: str = "Continuar",
        secondary_label: str = "",
        cancel_label: str = "Cancelar",
        danger: bool = False,
        secondary_danger: bool = False,
        on_primary: Callable[[], None] | None = None,
        on_secondary: Callable[[], None] | None = None,
    ) -> None:
        modal = by_id("confirmModal")
        if modal is None:
            if on_primary is not None:
                on_primary()
            return

        self._pending_primary = on_primary
        self._pending_secondary = on_secondary

        by_id("confirmTitle").textContent = title
        by_id("confirmMessage").textContent = message

        icon = by_id("confirmIcon")
        if icon is not None:
            icon.className = (
                "w-10 h-10 rounded-xl bg-rose-950/70 text-rose-400 flex items-center justify-center shrink-0 border border-rose-800/40"
                if danger
                else "w-10 h-10 rounded-xl bg-amber-950/70 text-amber-400 flex items-center justify-center shrink-0 border border-amber-800/40"
            )

        cancel_btn = by_id("btnConfirmCancel")
        if cancel_btn is not None:
            cancel_btn.textContent = cancel_label

        ok_btn = by_id("btnConfirmOk")
        if ok_btn is not None:
            ok_btn.textContent = confirm_label
            ok_btn.className = (
                "px-4 py-2 rounded-xl text-xs font-bold bg-rose-600 hover:bg-rose-500 text-white shadow-sm transition"
                if danger
                else "px-4 py-2 rounded-xl text-xs font-bold bg-amber-500 hover:bg-amber-400 text-[#2a1700] shadow-sm transition"
            )

        sec_btn = by_id("btnConfirmSecondary")
        if sec_btn is not None:
            if secondary_label and on_secondary is not None:
                sec_btn.textContent = secondary_label
                sec_btn.classList.remove("hidden")
                sec_btn.className = (
                    "px-4 py-2 rounded-xl text-xs font-bold bg-rose-950/80 hover:bg-rose-900 text-rose-200 border border-rose-700/60 transition"
                    if secondary_danger
                    else "px-4 py-2 rounded-xl text-xs font-semibold bg-[#2b2930] hover:bg-[#36343b] text-[#e6e1e5] border border-[#3e3c46] transition"
                )
            else:
                sec_btn.classList.add("hidden")

        modal.classList.remove("hidden")
        modal.classList.add("flex")
        if ok_btn is not None:
            schedule_next_frame(lambda: ok_btn.focus())

    def ask_confirm(
        self,
        *,
        title: str,
        message: str,
        confirm_label: str = "Continuar",
        cancel_label: str = "Cancelar",
        danger: bool = False,
        on_confirm: Callable[[], None],
    ) -> None:
        self.open_modal(
            title=title,
            message=message,
            confirm_label=confirm_label,
            cancel_label=cancel_label,
            danger=danger,
            on_primary=on_confirm,
        )

    def ask_choice(
        self,
        *,
        title: str,
        message: str,
        primary_label: str = "Combinar",
        secondary_label: str = "Reemplazar",
        cancel_label: str = "Cancelar",
        primary_danger: bool = False,
        secondary_danger: bool = False,
        on_choice: Callable[[str], None],
    ) -> None:
        self.open_modal(
            title=title,
            message=message,
            confirm_label=primary_label,
            secondary_label=secondary_label,
            cancel_label=cancel_label,
            danger=primary_danger,
            secondary_danger=secondary_danger,
            on_primary=lambda: on_choice("primary"),
            on_secondary=lambda: on_choice("secondary"),
        )

    def update_nav_badges(self) -> None:
        if self._store is None:
            return
        counts = {
            "navBadgeEscandallos": len(self._store.list_recipes()),
            "navBadgeDespensa": len(self._store.get_pantry()),
            "navBadgeHorarios": len(self._store.list_schedules()),
        }
        for el_id, count in counts.items():
            el = by_id(el_id)
            if el is not None:
                el.textContent = str(count)

    def update_backup_modal_stats(self) -> None:
        if self._store is None:
            return
        recipes = self._store.list_recipes()
        pantry = self._store.get_pantry()
        schedules = self._store.list_schedules()
        total_bytes = self._store.estimate_storage_bytes()

        el_recipes = by_id("backupStatRecipes")
        el_pantry = by_id("backupStatPantry")
        el_schedules = by_id("backupStatSchedules")
        el_size = by_id("backupStatStorage")

        if el_recipes is not None:
            el_recipes.textContent = str(len(recipes))
        if el_pantry is not None:
            el_pantry.textContent = str(len(pantry))
        if el_schedules is not None:
            el_schedules.textContent = str(len(schedules))
        if el_size is not None:
            el_size.textContent = f"{format_number(total_bytes / 1024.0, 1)} KB"

    def open_backup_modal(self) -> None:
        modal = by_id("backupModal")
        if modal is None:
            return
        self.update_backup_modal_stats()
        modal.classList.remove("hidden")
        modal.classList.add("flex")

    def close_backup_modal(self) -> None:
        modal = by_id("backupModal")
        if modal is None:
            return
        modal.classList.add("hidden")
        modal.classList.remove("flex")

    async def handle_export_backup(self, _event: Any = None) -> None:
        if self._store is None:
            return
        backup = self._store.export_workspace_backup()
        content = f"{json.dumps(backup, ensure_ascii=False, indent=2)}\n"
        today = datetime.now(UTC).date().isoformat()
        filename = f"escandallopro_backup_{today}.json"

        res = await save_text_file(
            content=content,
            filename=filename,
            mime="application/json",
            description="Copia de seguridad EscandalloPro (*.json)",
            extensions=[".json"],
        )
        if res.get("saved"):
            self.show_toast(f"Copia de seguridad «{res['name']}» guardada.")

    def trigger_backup_import(self, mode: str) -> None:
        self._pending_backup_mode = mode
        input_el = by_id("backupFileInput")
        if input_el is not None:
            input_el.click()

    async def on_backup_file_selected(self, event: Any) -> None:
        file_obj = first_file(event.target.files)
        event.target.value = ""
        if file_obj is None or self._store is None:
            return

        store = self._store
        mode = self._pending_backup_mode

        try:
            text = str(await file_obj.text())

            def apply_import() -> None:
                try:
                    summary = store.import_workspace_backup(text, mode)
                    self.update_backup_modal_stats()
                    self.show_toast(
                        f"Copia restaurada: {summary['recipesCount']} escandallos, "
                        f"{summary['pantryCount']} insumos y "
                        f"{summary['schedulesCount']} horarios."
                    )
                except Exception as err:  # noqa: BLE001
                    self.show_toast(
                        f"No se pudo importar la copia: {err}",
                        "warning",
                    )

            if mode == "replace":
                self.ask_confirm(
                    title="¿Reemplazar todos los datos locales?",
                    message=(
                        "Se sustituirán la despensa, los escandallos y los horarios "
                        "actuales por los de la copia seleccionada."
                    ),
                    confirm_label="Sí, reemplazar todo",
                    danger=True,
                    on_confirm=apply_import,
                )
            else:
                apply_import()
        except Exception:  # noqa: BLE001
            self.show_toast("No se pudo leer el archivo seleccionado.", "warning")

    async def handle_export_pantry_from_modal(self, _event: Any = None) -> None:
        if self._store is None:
            return
        pantry = [
            {
                "categoria": str(item.get("categoria") or "").strip(),
                "name": str(item.get("name") or "").strip(),
                "unit": normalize_unit(item.get("unit")),
                "grossQty": round_to(item.get("grossQty"), 3),
                "wastePct": round_to(item.get("wastePct"), 2),
                "unitPrice": round_to(item.get("unitPrice"), 4),
            }
            for item in self._store.get_pantry()
        ]
        content = json.dumps(pantry, ensure_ascii=False, indent=2)
        res = await save_text_file(
            content=content,
            filename="despensa.json",
            mime="application/json",
            description="Despensa EscandalloPro (*.json)",
            extensions=[".json"],
        )
        if res.get("saved"):
            self.show_toast(f"«{res['name']}» guardado.")

    @staticmethod
    def parse_hash_view(hash_str: str) -> str | None:
        clean = str(hash_str or "").lstrip("#/").strip().lower()
        return clean if clean in VALID_VIEWS else None

    def apply_view_state(self, view_name: str) -> None:
        self._active_view = view_name if view_name in VALID_VIEWS else "escandallos"
        js.document.body.dataset.activeView = self._active_view
        js.document.title = VIEW_TITLES.get(self._active_view, "EscandalloPro")

        for el in qsa("[data-view]"):
            is_current = el.dataset.view == self._active_view
            if is_current:
                el.removeAttribute("hidden")
            else:
                el.setAttribute("hidden", "")

        for el in qsa("[data-nav-view]"):
            is_current = el.dataset.navView == self._active_view
            variant = getattr(el.dataset, "navVariant", "desktop") or "desktop"
            el.setAttribute("aria-current", "page" if is_current else "false")

            if variant == "desktop":
                el.classList.toggle("bg-[#4f378b]", is_current)
                el.classList.toggle("text-[#eaddff]", is_current)
                el.classList.toggle("border-[#7c3aed]/60", is_current)
                el.classList.toggle("shadow-sm", is_current)
                el.classList.toggle("bg-[#2b2930]", not is_current)
                el.classList.toggle("text-[#cac4d0]", not is_current)
                el.classList.toggle("border-[#3e3c46]", not is_current)
                el.classList.toggle("hover:bg-[#36343b]", not is_current)
            else:
                el.classList.toggle("bg-[#4f378b]", is_current)
                el.classList.toggle("text-[#eaddff]", is_current)
                el.classList.toggle("font-bold", is_current)
                el.classList.toggle("text-[#938f99]", not is_current)
                el.classList.toggle("hover:text-[#e6e1e5]", not is_current)

    def navigate_to(self, view_name: str, *, update_hash: bool = True) -> None:
        next_view = view_name if view_name in VALID_VIEWS else "escandallos"
        prev_view = self._active_view

        if prev_view != next_view and prev_view in self._views:
            self._views[prev_view].on_deactivate()

        self.apply_view_state(next_view)

        if update_hash:
            target_hash = f"#{next_view}"
            if str(js.window.location.hash) != target_hash:
                try:
                    js.window.history.replaceState(None, "", target_hash)
                except Exception:  # noqa: BLE001
                    js.window.location.hash = target_hash

        if self._store is not None:
            self._store.set_active_view(next_view)

        if next_view in self._views:
            self._views[next_view].on_activate()

    def init_shell(self, store: Store) -> None:
        self._store = store

        self._events.add(
            by_id("btnConfirmCancel"), "click", lambda _e: self.close_confirm()
        )

        def _on_ok(_e: Any) -> None:
            action = self._pending_primary
            self.close_confirm()
            if action is not None:
                action()

        def _on_sec(_e: Any) -> None:
            action = self._pending_secondary
            self.close_confirm()
            if action is not None:
                action()

        self._events.add(by_id("btnConfirmOk"), "click", _on_ok)
        self._events.add(by_id("btnConfirmSecondary"), "click", _on_sec)

        confirm_modal = by_id("confirmModal")
        self._events.add(
            confirm_modal,
            "click",
            lambda e: self.close_confirm() if e.target == confirm_modal else None,
        )

        self._events.add(
            by_id("btnOpenDataModal"), "click", lambda _e: self.open_backup_modal()
        )
        self._events.add(
            by_id("btnCloseBackupModal"), "click", lambda _e: self.close_backup_modal()
        )
        backup_modal = by_id("backupModal")
        self._events.add(
            backup_modal,
            "click",
            lambda e: self.close_backup_modal() if e.target == backup_modal else None,
        )

        self._events.add(by_id("btnExportBackup"), "click", self.handle_export_backup)
        self._events.add(
            by_id("btnImportBackupMerge"),
            "click",
            lambda _e: self.trigger_backup_import("merge"),
        )
        self._events.add(
            by_id("btnImportBackupReplace"),
            "click",
            lambda _e: self.trigger_backup_import("replace"),
        )
        self._events.add(
            by_id("btnExportPantryBackup"),
            "click",
            self.handle_export_pantry_from_modal,
        )
        self._events.add(
            by_id("backupFileInput"), "change", self.on_backup_file_selected
        )

        def _on_keydown(event: Any) -> None:
            if event.key != "Escape":
                return
            cm = by_id("confirmModal")
            if cm is not None and not cm.classList.contains("hidden"):
                self.close_confirm()
                return
            bm = by_id("backupModal")
            if bm is not None and not bm.classList.contains("hidden"):
                self.close_backup_modal()

        self._events.add(js.document, "keydown", _on_keydown)

        self.update_nav_badges()

        def _on_store_change(_payload: Any, _domain: str) -> None:
            self.update_nav_badges()
            bm = by_id("backupModal")
            if bm is not None and not bm.classList.contains("hidden"):
                self.update_backup_modal_stats()

        def _on_store_error(err: Any, _domain: str) -> None:
            if isinstance(err, dict) and err.get("message"):
                self.show_toast(str(err["message"]), "warning")

        store.subscribe("*", _on_store_change)
        store.subscribe("error", _on_store_error)

    def init_router(self, views: dict[str, ViewProtocol], store: Store) -> None:
        self._views = views
        self._store = store

        for el in qsa("[data-nav-view]"):

            def _make_nav_handler(nav_el: Any) -> Callable[[Any], None]:
                def _handler(event: Any) -> None:
                    event.preventDefault()
                    target = str(nav_el.dataset.navView)
                    self.navigate_to(target, update_hash=True)
                    js.window.scrollTo(js_obj({"top": 0, "behavior": "smooth"}))

                return _handler

            self._events.add(el, "click", _make_nav_handler(el))

        def _on_hashchange(_event: Any) -> None:
            parsed = self.parse_hash_view(str(js.window.location.hash))
            if parsed is not None:
                self.navigate_to(parsed, update_hash=False)

        self._events.add(js.window, "hashchange", _on_hashchange)

        from_hash = self.parse_hash_view(str(js.window.location.hash))
        from_meta = store.get_meta()["activeView"]
        initial = from_hash or (
            from_meta if from_meta in VALID_VIEWS else "escandallos"
        )
        self.navigate_to(initial, update_hash=True)
