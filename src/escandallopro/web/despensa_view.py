"""DOM view controller for Despensa (pantry catalog editor)."""

from __future__ import annotations

import json
from typing import Any, cast

import js

from escandallopro.domain.despensa import (
    NUMERIC_FIELDS,
    SUGGESTED_CATEGORIES,
    build_validated_json,
    compute_stats,
    count_invalid_items,
    display_field_value,
    filter_and_sort_entries,
    get_item_errors,
    item_cost,
    serialize_items,
    to_internal_item,
    validate_items,
)
from escandallopro.domain.models import PantryItem
from escandallopro.domain.store import Store, count_pantry_usage
from escandallopro.domain.utils import (
    UNITS,
    es_sort_key,
    escape_html,
    format_currency,
    format_number,
    format_title_case,
    generate_id,
    parse_locale_float,
    round_to,
)

from .bridge import (
    Debouncer,
    EventRegistry,
    by_id,
    closest,
    copy_text_to_clipboard,
    fetch_seed_pantry,
    first_file,
    get_embedded_pantry_seed,
    js_obj,
    open_text_file_picker,
    qs,
    qsa,
    save_text_file,
    schedule_next_frame,
)
from .ui import AppUI


class DespensaView:
    """View controller for #despensa."""

    def __init__(self, store: Store, ui: AppUI) -> None:
        self._store = store
        self._ui = ui
        self._events = EventRegistry()
        self._debouncer = Debouncer()
        self._items: list[PantryItem] = []
        self._visible_entries: list[tuple[int, PantryItem]] = []
        self._current_file_handle: Any = None
        self._source = "local"
        self._source_name = ""
        self._banner_dismissed = False
        self._json_panel_open = False
        self._is_mounted = False
        self._is_saving_own_pantry = False

    def _show_toast(self, message: str, toast_type: str = "success") -> None:
        self._ui.show_toast(message, toast_type)

    def _get_categories(self) -> list[str]:
        cats = {
            str(i.get("categoria") or "").strip()
            for i in self._items
            if str(i.get("categoria") or "").strip()
        }
        return sorted(cats, key=es_sort_key)

    def _get_suggested_categories(self) -> list[str]:
        cats = set(SUGGESTED_CATEGORIES) | set(self._get_categories())
        return sorted(cats, key=es_sort_key)

    @staticmethod
    def _can_reorder_items() -> bool:
        search_el = by_id("searchInput")
        cat_el = by_id("categoryFilter")
        sort_el = by_id("sortSelect")
        search = str(search_el.value).strip() if search_el is not None else ""
        category = str(cat_el.value) if cat_el is not None else ""
        sort_val = str(sort_el.value) if sort_el is not None else "custom"
        return not search and not category and sort_val == "custom"

    def _get_visible_entries(self) -> list[tuple[int, PantryItem]]:
        search_el = by_id("searchInput")
        cat_el = by_id("categoryFilter")
        sort_el = by_id("sortSelect")
        return filter_and_sort_entries(
            self._items,
            search=str(search_el.value) if search_el is not None else "",
            category=str(cat_el.value) if cat_el is not None else "",
            sort=str(sort_el.value) if sort_el is not None else "custom",
        )

    def _refresh_category_filter_options(self) -> None:
        select = by_id("categoryFilter")
        if select is None:
            return
        current = str(select.value)
        categories = self._get_categories()
        opts = ['<option value="">Todas las categorías</option>'] + [
            f'<option value="{escape_html(cat)}">{escape_html(cat)}</option>'
            for cat in categories
        ]
        select.innerHTML = "".join(opts)
        select.value = current if current in categories else ""

    def _refresh_category_datalist(self) -> None:
        datalist = by_id("categoryOptions")
        if datalist is None:
            return
        datalist.innerHTML = "".join(
            f'<option value="{escape_html(cat)}"></option>'
            for cat in self._get_suggested_categories()
        )

    @staticmethod
    def _unit_options(selected: str) -> str:
        return "".join(
            f'<option value="{unit}"{" selected" if unit == selected else ""}>{unit}</option>'
            for unit in UNITS
        )

    @staticmethod
    def _input_classes(extra: str, invalid: bool) -> str:
        border = (
            "border-rose-500/70 ring-1 ring-rose-500/20"
            if invalid
            else "border-[#3e3c46]"
        )
        return (
            "w-full bg-[#141218] border rounded-lg text-[#e6e1e5] "
            "placeholder:text-[#79747e] focus:outline-none focus:border-amber-400 "
            f"transition {border} {extra}"
        )

    @staticmethod
    def _action_buttons(position: int, total: int, reorder_enabled: bool) -> str:
        up_disabled = not reorder_enabled or position == 0
        down_disabled = not reorder_enabled or position == total - 1
        dis_cls = "disabled:opacity-30 disabled:cursor-not-allowed"
        return (
            f'<button type="button" data-action="up" {"disabled" if up_disabled else ""} '
            f'class="p-1.5 rounded-lg text-[#938f99] hover:text-[#e6e1e5] hover:bg-[#36343b] transition {dis_cls}" '
            'title="Mover arriba" aria-label="Mover arriba">'
            '<svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">'
            '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 15l7-7 7 7"/></svg></button>'
            f'<button type="button" data-action="down" {"disabled" if down_disabled else ""} '
            f'class="p-1.5 rounded-lg text-[#938f99] hover:text-[#e6e1e5] hover:bg-[#36343b] transition {dis_cls}" '
            'title="Mover abajo" aria-label="Mover abajo">'
            '<svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">'
            '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7"/></svg></button>'
            '<button type="button" data-action="duplicate" '
            'class="p-1.5 rounded-lg text-[#938f99] hover:text-[#d0bcff] hover:bg-[#4f378b]/30 transition" '
            'title="Duplicar insumo" aria-label="Duplicar insumo">'
            '<svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">'
            '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" '
            'd="M8 7V5a2 2 0 012-2h8a2 2 0 012 2v8a2 2 0 01-2 2h-2M6 9h8a2 2 0 012 2v8a2 2 0 01-2 2H6a2 2 0 01-2-2v-8a2 2 0 012-2z"/></svg></button>'
            '<button type="button" data-action="delete" '
            'class="p-1.5 rounded-lg text-[#938f99] hover:text-rose-300 hover:bg-rose-950/50 transition" '
            'title="Eliminar insumo" aria-label="Eliminar insumo">'
            '<svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">'
            '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" '
            'd="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/></svg></button>'
        )

    def _render_table_row(
        self,
        index: int,
        item: PantryItem,
        position: int,
        total: int,
        reorder_enabled: bool,
        recipes_list: list[Any],
    ) -> str:
        errors = get_item_errors(dict(item))
        cost = item_cost(dict(item))
        usage_count = count_pantry_usage(dict(item), recipes_list)
        usage_badge = (
            f'<span class="mt-1 inline-block text-[10px] font-mono text-[#d0bcff] bg-[#4f378b]/30 border border-[#7c3aed]/40 px-1.5 py-0.5 rounded-md" '
            f'title="Usado en {usage_count} escandallo(s)">{usage_count} rec.</span>'
            if usage_count > 0
            else ""
        )
        return (
            f'<tr data-index="{index}" class="hover:bg-[#24222a]/60 transition">'
            f'<td class="py-2.5 pl-4 pr-2 text-center text-[#938f99] font-mono text-xs">{position + 1}</td>'
            '<td class="py-2.5 px-2">'
            f'<input type="text" list="categoryOptions" data-field="categoria" value="{escape_html(item["categoria"])}" '
            f'placeholder="Categoría" class="{self._input_classes("px-2.5 py-2 text-xs", "categoria" in errors)}" '
            f'aria-label="Categoría del insumo {position + 1}">'
            "</td>"
            '<td class="py-2.5 px-2">'
            f'<input type="text" data-field="name" value="{escape_html(item["name"])}" '
            f'placeholder="Nombre del insumo" class="{self._input_classes("px-2.5 py-2 text-sm font-medium", "name" in errors)}" '
            f'aria-label="Nombre del insumo {position + 1}">'
            f"{usage_badge}"
            "</td>"
            '<td class="py-2.5 px-2">'
            f'<select data-field="unit" class="{self._input_classes("px-2 py-2 text-xs text-center font-mono font-semibold", "unit" in errors)}" '
            f'aria-label="Unidad del insumo {position + 1}">{self._unit_options(item["unit"])}</select>'
            "</td>"
            '<td class="py-2.5 px-2">'
            f'<input type="text" inputmode="decimal" data-field="grossQty" value="{escape_html(display_field_value("grossQty", item["grossQty"]))}" '
            f'class="{self._input_classes("px-2.5 py-2 text-xs text-right font-mono", "grossQty" in errors)}" '
            f'aria-label="Cantidad bruta del insumo {position + 1}">'
            "</td>"
            '<td class="py-2.5 px-2">'
            f'<input type="text" inputmode="decimal" data-field="wastePct" value="{escape_html(display_field_value("wastePct", item["wastePct"]))}" '
            f'class="{self._input_classes("px-2.5 py-2 text-xs text-right font-mono", "wastePct" in errors)}" '
            f'aria-label="Merma del insumo {position + 1}">'
            "</td>"
            '<td class="py-2.5 px-2">'
            f'<input type="text" inputmode="decimal" data-field="unitPrice" value="{escape_html(display_field_value("unitPrice", item["unitPrice"]))}" '
            f'class="{self._input_classes("px-2.5 py-2 text-xs text-right font-mono", "unitPrice" in errors)}" '
            f'aria-label="Precio por unidad del insumo {position + 1}">'
            "</td>"
            '<td class="py-2.5 px-3 text-right">'
            f'<span data-cost class="font-mono text-xs font-semibold text-amber-300">{format_currency(cost)}</span>'
            "</td>"
            '<td class="py-2.5 pl-1 pr-3">'
            f'<div class="flex items-center justify-center gap-0.5">{self._action_buttons(position, total, reorder_enabled)}</div>'
            "</td>"
            "</tr>"
        )

    def _render_mobile_card(
        self,
        index: int,
        item: PantryItem,
        position: int,
        total: int,
        reorder_enabled: bool,
        recipes_list: list[Any],
    ) -> str:
        errors = get_item_errors(dict(item))
        cost = item_cost(dict(item))
        usage_count = count_pantry_usage(dict(item), recipes_list)
        usage_badge = (
            f'<span class="text-[10px] font-mono text-[#d0bcff] bg-[#4f378b]/30 border border-[#7c3aed]/40 px-1.5 py-0.5 rounded-md">{usage_count} rec.</span>'
            if usage_count > 0
            else ""
        )
        return (
            f'<article data-index="{index}" class="p-4 space-y-3">'
            '<div class="flex items-center justify-between gap-2">'
            '<div class="flex items-center gap-2">'
            f'<span class="text-[10px] font-mono uppercase tracking-wider text-[#938f99]">Insumo {position + 1}</span>'
            f"{usage_badge}"
            "</div>"
            f'<div class="flex items-center gap-0.5">{self._action_buttons(position, total, reorder_enabled)}</div>'
            "</div>"
            '<div class="grid grid-cols-1 gap-2.5">'
            "<div>"
            '<label class="block text-[10px] font-bold text-[#938f99] uppercase tracking-wider mb-1">Categoría</label>'
            f'<input type="text" list="categoryOptions" data-field="categoria" value="{escape_html(item["categoria"])}" '
            f'placeholder="Categoría" class="{self._input_classes("px-3 py-2.5 text-sm", "categoria" in errors)}">'
            "</div>"
            "<div>"
            '<label class="block text-[10px] font-bold text-[#938f99] uppercase tracking-wider mb-1">Insumo / Producto</label>'
            f'<input type="text" data-field="name" value="{escape_html(item["name"])}" '
            f'placeholder="Nombre del insumo" class="{self._input_classes("px-3 py-2.5 text-sm font-semibold", "name" in errors)}">'
            "</div>"
            "</div>"
            '<div class="grid grid-cols-2 gap-2.5">'
            "<div>"
            '<label class="block text-[10px] font-bold text-[#938f99] uppercase tracking-wider mb-1">Unidad</label>'
            f'<select data-field="unit" class="{self._input_classes("px-3 py-2.5 text-sm text-center font-mono font-semibold", "unit" in errors)}">'
            f"{self._unit_options(item['unit'])}</select>"
            "</div>"
            "<div>"
            '<label class="block text-[10px] font-bold text-[#938f99] uppercase tracking-wider mb-1">Cant. Bruta</label>'
            f'<input type="text" inputmode="decimal" data-field="grossQty" value="{escape_html(display_field_value("grossQty", item["grossQty"]))}" '
            f'class="{self._input_classes("px-3 py-2.5 text-sm text-right font-mono", "grossQty" in errors)}">'
            "</div>"
            "<div>"
            '<label class="block text-[10px] font-bold text-[#938f99] uppercase tracking-wider mb-1">Merma %</label>'
            f'<input type="text" inputmode="decimal" data-field="wastePct" value="{escape_html(display_field_value("wastePct", item["wastePct"]))}" '
            f'class="{self._input_classes("px-3 py-2.5 text-sm text-right font-mono", "wastePct" in errors)}">'
            "</div>"
            "<div>"
            '<label class="block text-[10px] font-bold text-[#938f99] uppercase tracking-wider mb-1">Precio / Ud</label>'
            f'<input type="text" inputmode="decimal" data-field="unitPrice" value="{escape_html(display_field_value("unitPrice", item["unitPrice"]))}" '
            f'class="{self._input_classes("px-3 py-2.5 text-sm text-right font-mono", "unitPrice" in errors)}">'
            "</div>"
            "</div>"
            '<div class="flex items-center justify-between pt-2 border-t border-[#2d2b35]">'
            '<span class="text-[10px] font-bold text-[#938f99] uppercase tracking-wider">Coste de referencia</span>'
            f'<span data-cost class="font-mono text-sm font-bold text-amber-300">{format_currency(cost)}</span>'
            "</div>"
            "</article>"
        )

    @staticmethod
    def _empty_state_inner() -> str:
        return (
            '<div class="flex flex-col items-center gap-3 text-[#938f99]">'
            '<svg class="w-10 h-10 text-[#49454f]" fill="none" stroke="currentColor" viewBox="0 0 24 24">'
            '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" '
            'd="M20 13V6a2 2 0 00-2-2H6a2 2 0 00-2 2v7m16 0v5a2 2 0 01-2 2H6a2 2 0 01-2-2v-5m16 0h-2.586a1 1 0 00-.707.293l-2.414 2.414a1 1 0 01-.707.293h-3.172a1 1 0 01-.707-.293l-2.414-2.414A1 1 0 006.586 13H4"/></svg>'
            '<p class="text-sm font-medium text-[#cac4d0]">No hay insumos que coincidan</p>'
            '<p class="text-xs">Ajusta la búsqueda o los filtros, o crea un insumo nuevo.</p>'
            '<button type="button" data-action="add" class="mt-1 bg-amber-500 hover:bg-amber-400 text-[#2a1700] text-xs font-bold px-4 py-2.5 rounded-xl transition">Nuevo insumo</button>'
            "</div>"
        )

    def _render_grid(self) -> None:
        self._visible_entries = self._get_visible_entries()
        reorder_enabled = self._can_reorder_items()
        table_body = by_id("pantryTableBody")
        mobile_list = by_id("pantryMobileList")
        recipes_list = self._store.list_recipes()
        total = len(self._visible_entries)

        if table_body is not None:
            table_body.innerHTML = (
                "".join(
                    self._render_table_row(
                        idx, item, pos, total, reorder_enabled, recipes_list
                    )
                    for pos, (idx, item) in enumerate(self._visible_entries)
                )
                if total > 0
                else f'<tr><td colspan="9" class="px-6 py-12 text-center">{self._empty_state_inner()}</td></tr>'
            )

        if mobile_list is not None:
            mobile_list.innerHTML = (
                "".join(
                    self._render_mobile_card(
                        idx, item, pos, total, reorder_enabled, recipes_list
                    )
                    for pos, (idx, item) in enumerate(self._visible_entries)
                )
                if total > 0
                else f'<div class="px-6 py-12 text-center">{self._empty_state_inner()}</div>'
            )

    def _update_source_badge(self) -> None:
        badge = by_id("sourceBadge")
        if badge is None:
            return
        label = "Local"
        title = "Despensa guardada en localStorage del navegador."
        if self._source == "server":
            label = "Catálogo base"
            title = "Sincronizada desde ./despensa.json y guardada en este dispositivo."
        elif self._source == "embedded":
            label = "Incluida"
            title = "Cargada desde la semilla incluida y guardada en este dispositivo."
        elif self._source == "file":
            label = "Archivo"
            title = (
                f"Importada desde {self._source_name} y guardada en este dispositivo."
                if self._source_name
                else "Importada desde archivo local."
            )
        badge.textContent = label
        badge.title = title

    def _update_source_banner(self) -> None:
        banner = by_id("sourceBanner")
        if banner is None:
            return
        if (
            self._banner_dismissed
            or str(js.window.location.protocol) != "file:"
            or self._source != "embedded"
        ):
            banner.classList.add("hidden")
            return
        banner.classList.remove("hidden")
        text_el = by_id("sourceBannerText")
        if text_el is not None:
            text_el.textContent = (
                "Modo sin servidor (file://): tus cambios se guardan automáticamente en este navegador. "
                "Si deseas actualizar el repositorio, exporta despensa.json."
            )

    def _update_derived(self) -> None:
        if by_id("kpiTotalItems") is None:
            return

        dict_items = [dict(i) for i in self._items]
        stats = compute_stats(dict_items)
        validation = validate_items(dict_items)
        raw_json = serialize_items(dict_items)

        search_el = by_id("searchInput")
        cat_el = by_id("categoryFilter")
        sort_el = by_id("sortSelect")
        search = str(search_el.value).strip() if search_el is not None else ""
        category = str(cat_el.value) if cat_el is not None else ""
        sort_val = str(sort_el.value) if sort_el is not None else "custom"

        by_id("kpiTotalItems").textContent = str(stats["total"])
        by_id("kpiCategories").textContent = str(stats["categories"])
        by_id("kpiAvgWaste").textContent = f"{format_number(stats['avgWaste'], 1)}%"
        by_id(
            "kpiWasteHint"
        ).textContent = f"{stats['withWaste']} insumo{'' if stats['withWaste'] == 1 else 's'} con merma"
        by_id("kpiAvgPrice").textContent = format_currency(stats["avgPrice"])

        by_id(
            "footerVisibleCount"
        ).textContent = f"{len(self._visible_entries)} / {len(self._items)}"
        by_id("footerTotalCost").textContent = format_currency(stats["totalCost"])

        err_count = validation["count"]
        error_el = by_id("footerErrorCount")
        error_el.textContent = (
            "0 errores"
            if err_count == 0
            else f"{err_count} error{'' if err_count == 1 else 'es'}"
        )
        error_el.classList.toggle("text-emerald-400", err_count == 0)
        error_el.classList.toggle("bg-emerald-950/50", err_count == 0)
        error_el.classList.toggle("border-emerald-700/30", err_count == 0)
        error_el.classList.toggle("text-rose-300", err_count > 0)
        error_el.classList.toggle("bg-rose-950/50", err_count > 0)
        error_el.classList.toggle("border-rose-700/30", err_count > 0)

        dirty_badge = by_id("dirtyBadge")
        if dirty_badge is not None:
            dirty_badge.textContent = "Guardado local"

        clear_btn = by_id("btnClearFilters")
        if clear_btn is not None:
            clear_btn.classList.toggle(
                "hidden", not (search or category or sort_val != "custom")
            )

        by_id("jsonPreview").textContent = raw_json
        bytes_len = len(raw_json.encode("utf-8"))
        n = len(self._items)
        by_id(
            "jsonMeta"
        ).textContent = (
            f"{n} insumo{'' if n == 1 else 's'} · {bytes_len / 1024.0:.1f} KB"
        )

        self._update_source_badge()
        self._update_source_banner()

    @staticmethod
    def _set_field_validity(el: Any, invalid: bool, message: str) -> None:
        if el is None:
            return
        el.classList.toggle("border-rose-500/70", invalid)
        el.classList.toggle("ring-1", invalid)
        el.classList.toggle("ring-rose-500/20", invalid)
        el.classList.toggle("border-[#3e3c46]", not invalid)
        el.setAttribute("aria-invalid", "true" if invalid else "false")
        if invalid and message:
            el.title = message
        else:
            el.removeAttribute("title")

    def _refresh_row_validity(self, index: int) -> None:
        if not (0 <= index < len(self._items)):
            return
        errors = get_item_errors(dict(self._items[index]))
        for row in qsa(f'#view-despensa [data-index="{index}"]'):
            for el in qsa("[data-field]", row):
                field = str(el.dataset.field)
                self._set_field_validity(el, field in errors, errors.get(field, ""))

    def _refresh_row_cost(self, index: int) -> None:
        if not (0 <= index < len(self._items)):
            return
        cost = format_currency(item_cost(dict(self._items[index])))
        for el in qsa(f'#view-despensa [data-index="{index}"] [data-cost]'):
            el.textContent = cost

    def _persist_pantry(
        self, *, immediate: bool = False, meta: dict[str, Any] | None = None
    ) -> None:
        meta_dict = meta or {}

        def _write() -> None:
            self._is_saving_own_pantry = True
            try:
                self._items = self._store.set_pantry(
                    [dict(i) for i in self._items],
                    {
                        "source": meta_dict.get("source") or self._source or "local",
                        "sourceName": (
                            meta_dict["sourceName"]
                            if "sourceName" in meta_dict
                            else self._source_name
                        ),
                    },
                )
            finally:
                self._is_saving_own_pantry = False

        if immediate:
            self._debouncer.cancel()
            _write()
            return
        self._debouncer.schedule(0.16, _write)

    def _render_all(self) -> None:
        self._refresh_category_filter_options()
        self._refresh_category_datalist()
        self._render_grid()
        self._update_derived()

    async def _reload_from_seed_catalog(self, _event: Any = None) -> None:
        seed_data: list[dict[str, Any]] | None = None
        from_server = False

        try:
            seed_data = await fetch_seed_pantry()
            from_server = True
        except Exception:  # noqa: BLE001
            seed_data = None

        if seed_data is None:
            seed_data = get_embedded_pantry_seed()

        def _apply_reload(mode: str) -> None:
            self._is_saving_own_pantry = True
            try:
                result = self._store.merge_seed_pantry(
                    seed_data or [],
                    mode,
                    "server" if from_server else "embedded",
                )
            finally:
                self._is_saving_own_pantry = False

            self._items = self._store.get_pantry()
            self._source = "server" if from_server else "embedded"
            self._source_name = ""
            self._current_file_handle = None
            self._banner_dismissed = False
            if by_id("searchInput") is not None:
                by_id("searchInput").value = ""
            if by_id("categoryFilter") is not None:
                by_id("categoryFilter").value = ""
            if by_id("sortSelect") is not None:
                by_id("sortSelect").value = "custom"
            self._render_all()

            if mode == "merge":
                added = result["added"]
                self._show_toast(
                    f"Se añadieron {added} insumos nuevos del catálogo base."
                    if added > 0
                    else "Tu despensa ya incluye todos los insumos del catálogo base."
                )
            else:
                self._show_toast(
                    f"Catálogo restablecido ({result['total']} insumos).",
                    "success" if from_server else "warning",
                )

        self._ui.ask_choice(
            title="Recargar catálogo base (despensa.json)",
            message=(
                "Puedes añadir solo los insumos nuevos conservando tus precios editados, "
                "o reemplazar toda la despensa por el catálogo base."
            ),
            primary_label="Combinar novedades",
            secondary_label="Reemplazar todo",
            secondary_danger=True,
            on_choice=lambda choice: _apply_reload(
                "merge" if choice == "primary" else "replace"
            ),
        )

    def _import_json_text(self, text: str, filename: str) -> bool:
        try:
            parsed = json.loads(text)
        except Exception:  # noqa: BLE001
            self._show_toast("El archivo no contiene un JSON válido.", "warning")
            return False

        if not isinstance(parsed, list):
            self._show_toast("El JSON debe ser un array de insumos.", "warning")
            return False

        self._items = [to_internal_item(item) for item in parsed]
        self._source = "file"
        self._source_name = filename or ""
        self._banner_dismissed = True

        if by_id("searchInput") is not None:
            by_id("searchInput").value = ""
        if by_id("categoryFilter") is not None:
            by_id("categoryFilter").value = ""
        if by_id("sortSelect") is not None:
            by_id("sortSelect").value = "custom"

        self._persist_pantry(
            immediate=True,
            meta={"source": "file", "sourceName": filename or ""},
        )
        self._render_all()

        n = len(self._items)
        invalid_count = count_invalid_items([dict(i) for i in self._items])
        if invalid_count > 0:
            self._show_toast(
                f"Se importaron {n} insumo{'' if n == 1 else 's'} ({invalid_count} con campos por revisar).",
                "warning",
            )
        else:
            self._show_toast(
                f'Se importaron {n} insumo{"" if n == 1 else "s"} desde "{filename or "el archivo"}".',
                "success",
            )
        return True

    async def _open_json_file(self, _event: Any = None) -> None:
        status, text, name, handle = await open_text_file_picker(
            description="Despensa EscandalloPro (*.json)",
            mime="application/json",
            extensions=[".json"],
        )
        if status == "cancelled":
            return
        if status == "ok":
            if self._import_json_text(text, name):
                self._current_file_handle = handle
            return
        file_input = by_id("jsonFileInput")
        if file_input is not None:
            file_input.click()

    async def _on_file_input_change(self, event: Any) -> None:
        file_obj = first_file(event.target.files)
        event.target.value = ""
        if file_obj is None:
            return
        try:
            text = str(await file_obj.text())
            if self._import_json_text(text, str(file_obj.name)):
                self._current_file_handle = None
        except Exception:  # noqa: BLE001
            self._show_toast("No se pudo leer el archivo seleccionado.", "warning")

    def _clear_filters(self, _event: Any = None) -> None:
        if by_id("searchInput") is not None:
            by_id("searchInput").value = ""
        if by_id("categoryFilter") is not None:
            by_id("categoryFilter").value = ""
        if by_id("sortSelect") is not None:
            by_id("sortSelect").value = "custom"
        self._render_grid()
        self._update_derived()

    def _focus_first_error(self, first: dict[str, Any] | None) -> None:
        if not first:
            return
        is_desktop = int(js.window.innerWidth) >= 768
        root_selector = "#pantryTableBody" if is_desktop else "#pantryMobileList"
        selector = f'{root_selector} [data-index="{first["index"]}"] [data-field="{first["field"]}"]'
        el = qs(selector)
        if el is None:
            self._clear_filters()
            el = qs(selector)
        if el is not None:
            el.focus()
            el.scrollIntoView(js_obj({"behavior": "smooth", "block": "center"}))

    async def _save_json_file(self, _event: Any = None) -> None:
        result = build_validated_json([dict(i) for i in self._items])
        if not result["valid"]:
            cnt = result["count"]
            self._show_toast(
                f"Hay {cnt} campo{'' if cnt == 1 else 's'} por corregir antes de exportar.",
                "warning",
            )
            self._focus_first_error(result["first"])
            return

        res = await save_text_file(
            content=str(result["content"]),
            filename="despensa.json",
            mime="application/json",
            description="Despensa EscandalloPro (*.json)",
            extensions=[".json"],
            existing_handle=self._current_file_handle,
        )
        if not res.get("saved"):
            return
        if res.get("handle") is not None:
            self._current_file_handle = res["handle"]

        if res.get("method") in ("overwrite", "picker"):
            self._source = "file"
            self._source_name = str(res["name"])
            self._update_derived()
            self._show_toast(f'"{res["name"]}" guardado correctamente.', "success")
        else:
            self._update_derived()
            self._show_toast(
                "despensa.json descargado. Sustitúyelo en src/ si quieres publicarlo en GitHub Pages.",
                "success",
            )

    async def _copy_json(self, _event: Any = None) -> None:
        result = build_validated_json([dict(i) for i in self._items])
        if not result["valid"]:
            cnt = result["count"]
            self._show_toast(
                f"Hay {cnt} campo{'' if cnt == 1 else 's'} por corregir antes de copiar.",
                "warning",
            )
            self._focus_first_error(result["first"])
            return

        ok = await copy_text_to_clipboard(str(result["content"]))
        if ok:
            self._show_toast("JSON copiado al portapapeles.", "success")
        else:
            self._show_toast(
                "No se pudo copiar automáticamente. Usa la vista previa para copiarlo manualmente.",
                "warning",
            )

    @staticmethod
    def _focus_item(index: int, field: str = "name") -> None:
        def _do_focus() -> None:
            is_desktop = int(js.window.innerWidth) >= 768
            root_selector = "#pantryTableBody" if is_desktop else "#pantryMobileList"
            el = qs(f'{root_selector} [data-index="{index}"] [data-field="{field}"]')
            if el is not None:
                el.focus()
                el.scrollIntoView(js_obj({"behavior": "smooth", "block": "center"}))

        schedule_next_frame(_do_focus)

    def _add_item(self, _event: Any = None) -> None:
        self._items.append(
            {
                "id": generate_id(),
                "categoria": "",
                "name": "",
                "unit": "kg",
                "grossQty": 0.1,
                "wastePct": 0.0,
                "unitPrice": 0.0,
            }
        )
        self._source = "local"

        if by_id("searchInput") is not None:
            by_id("searchInput").value = ""
        if by_id("categoryFilter") is not None:
            by_id("categoryFilter").value = ""
        if by_id("sortSelect") is not None:
            by_id("sortSelect").value = "custom"

        self._persist_pantry(immediate=True, meta={"source": "local"})
        self._render_all()
        self._focus_item(len(self._items) - 1, "categoria")
        self._show_toast(
            "Nuevo insumo añadido. Indica su categoría, nombre y datos.",
            "success",
        )

    def _duplicate_item(self, index: int) -> None:
        if not (0 <= index < len(self._items)):
            return
        original = self._items[index]
        self._items.insert(
            index + 1,
            {
                "id": generate_id(),
                "categoria": original["categoria"],
                "name": f"{original['name']} (copia)" if original["name"] else "",
                "unit": original["unit"],
                "grossQty": original["grossQty"],
                "wastePct": original["wastePct"],
                "unitPrice": original["unitPrice"],
            },
        )
        self._source = "local"
        self._persist_pantry(immediate=True, meta={"source": "local"})
        self._render_all()
        self._focus_item(index + 1, "name")
        self._show_toast("Insumo duplicado.", "success")

    def _delete_item(self, index: int) -> None:
        if not (0 <= index < len(self._items)):
            return
        item = self._items.pop(index)
        self._source = "local"
        self._persist_pantry(immediate=True, meta={"source": "local"})
        self._render_all()
        self._show_toast(
            f'Insumo "{item["name"] or "sin nombre"}" eliminado.', "success"
        )

    def _move_item(self, index: int, direction: int) -> None:
        target = index + direction
        if not (0 <= target < len(self._items)):
            return
        self._items[index], self._items[target] = (
            self._items[target],
            self._items[index],
        )
        self._source = "local"
        self._persist_pantry(immediate=True, meta={"source": "local"})
        self._render_all()

    def _update_item_from_element(self, el: Any, *, immediate: bool = False) -> None:
        row = closest(el, "[data-index]")
        if row is None:
            return
        index = int(row.dataset.index)
        if not (0 <= index < len(self._items)):
            return
        field = str(el.dataset.field or "")
        if not field:
            return
        item = cast(dict[str, Any], self._items[index])
        item[field] = (
            parse_locale_float(el.value) if field in NUMERIC_FIELDS else str(el.value)
        )
        self._source = "local"
        self._refresh_row_validity(index)
        self._refresh_row_cost(index)
        self._update_derived()
        self._persist_pantry(immediate=immediate, meta={"source": "local"})

    def _on_grid_input(self, event: Any) -> None:
        el = closest(event.target, "[data-field]")
        if el is not None:
            self._update_item_from_element(el, immediate=False)

    def _on_grid_change(self, event: Any) -> None:
        el = closest(event.target, "[data-field]")
        if el is None:
            return
        field = str(el.dataset.field or "")
        if field in ("name", "categoria"):
            el.value = format_title_case(str(el.value))
        self._update_item_from_element(el, immediate=True)
        if field == "categoria":
            self._refresh_category_datalist()
            self._refresh_category_filter_options()
        elif field in NUMERIC_FIELDS:
            row = closest(el, "[data-index]")
            idx = int(row.dataset.index) if row is not None else -1
            if 0 <= idx < len(self._items):
                el.value = display_field_value(
                    field,
                    cast(dict[str, Any], self._items[idx])[field],
                )

    def _on_grid_focus_out(self, event: Any) -> None:
        el = closest(event.target, "[data-field]")
        if el is None:
            return
        row = closest(el, "[data-index]")
        if row is None:
            return
        index = int(row.dataset.index)
        if not (0 <= index < len(self._items)):
            return
        item = cast(dict[str, Any], self._items[index])
        field = str(el.dataset.field or "")

        if field in NUMERIC_FIELDS:
            value = round_to(parse_locale_float(el.value), NUMERIC_FIELDS[field])
            item[field] = value
            el.value = display_field_value(field, value)
        elif field in ("name", "categoria"):
            value_str = format_title_case(str(el.value))
            item[field] = value_str
            el.value = value_str
            if field == "categoria":
                self._refresh_category_datalist()
                self._refresh_category_filter_options()

        self._refresh_row_validity(index)
        self._refresh_row_cost(index)
        self._update_derived()
        self._persist_pantry(immediate=True, meta={"source": "local"})

    def _on_grid_click(self, event: Any) -> None:
        button = closest(event.target, "button[data-action]")
        if button is None:
            return
        action = str(button.dataset.action or "")
        row = closest(button, "[data-index]")
        index = int(row.dataset.index) if row is not None else -1

        if action == "add":
            self._add_item()
            return
        if action == "clear-filters":
            self._clear_filters()
            return
        if not (0 <= index < len(self._items)):
            return

        if action == "up":
            self._move_item(index, -1)
        elif action == "down":
            self._move_item(index, 1)
        elif action == "duplicate":
            self._duplicate_item(index)
        elif action == "delete":
            self._delete_item(index)

    def _toggle_json_panel(self, _event: Any = None) -> None:
        self._json_panel_open = not self._json_panel_open
        panel = by_id("jsonPanel")
        chevron = by_id("jsonChevron")
        button = by_id("btnToggleJson")
        label = by_id("jsonToggleLabel")
        if self._json_panel_open:
            if panel is not None:
                panel.classList.remove("hidden")
            if chevron is not None:
                chevron.classList.add("rotate-180")
            if label is not None:
                label.textContent = "Ocultar"
            if button is not None:
                button.setAttribute("aria-expanded", "true")
        else:
            if panel is not None:
                panel.classList.add("hidden")
            if chevron is not None:
                chevron.classList.remove("rotate-180")
            if label is not None:
                label.textContent = "Mostrar"
            if button is not None:
                button.setAttribute("aria-expanded", "false")

    def _bind_grid_events(self, container: Any) -> None:
        if container is None:
            return
        self._events.add(container, "input", self._on_grid_input)
        self._events.add(container, "change", self._on_grid_change)
        self._events.add(container, "focusout", self._on_grid_focus_out)
        self._events.add(container, "click", self._on_grid_click)

    def mount(self) -> None:
        if self._is_mounted:
            return
        self._is_mounted = True

        self._bind_grid_events(by_id("pantryTableBody"))
        self._bind_grid_events(by_id("pantryMobileList"))

        for btn_id in ("btnAddItem", "btnMobileAdd"):
            self._events.add(by_id(btn_id), "click", self._add_item)
        for btn_id in ("btnOpenJsonHeader", "btnMobileOpen"):
            self._events.add(by_id(btn_id), "click", self._open_json_file)
        for btn_id in ("btnSaveJsonHeader", "btnMobileSave"):
            self._events.add(by_id(btn_id), "click", self._save_json_file)
        for btn_id in ("btnCopyJsonHeader", "btnCopyJsonPanel", "btnMobileCopy"):
            self._events.add(by_id(btn_id), "click", self._copy_json)

        self._events.add(
            by_id("btnReloadSourceHeader"), "click", self._reload_from_seed_catalog
        )

        def _on_filter_change(_e: Any) -> None:
            self._render_grid()
            self._update_derived()

        self._events.add(by_id("searchInput"), "input", _on_filter_change)
        self._events.add(by_id("categoryFilter"), "change", _on_filter_change)
        self._events.add(by_id("sortSelect"), "change", _on_filter_change)
        self._events.add(by_id("btnClearFilters"), "click", self._clear_filters)
        self._events.add(by_id("btnToggleJson"), "click", self._toggle_json_panel)

        def _on_dismiss_banner(_e: Any) -> None:
            self._banner_dismissed = True
            self._update_source_banner()

        self._events.add(by_id("btnDismissBanner"), "click", _on_dismiss_banner)
        self._events.add(by_id("jsonFileInput"), "change", self._on_file_input_change)

        async def _on_keydown(event: Any) -> None:
            if self._ui.get_active_view() != "despensa":
                return
            if not (event.metaKey or event.ctrlKey):
                return
            key = str(event.key).lower()
            if key == "s":
                event.preventDefault()
                await self._save_json_file()
            elif key == "k":
                event.preventDefault()
                search_el = by_id("searchInput")
                if search_el is not None:
                    search_el.focus()

        self._events.add(js.document, "keydown", _on_keydown)

        meta = self._store.get_pantry_meta()
        self._source = str(meta.get("source") or "local")
        self._source_name = str(meta.get("sourceName") or "")
        self._items = self._store.get_pantry()

        def _on_pantry_store(next_items: list[PantryItem], _domain: str) -> None:
            if self._is_saving_own_pantry:
                return
            p_meta = self._store.get_pantry_meta()
            self._source = str(p_meta.get("source") or "local")
            self._source_name = str(p_meta.get("sourceName") or "")
            self._items = next_items
            self._render_all()

        def _on_recipes_store(_payload: Any, _domain: str) -> None:
            if self._ui.get_active_view() == "despensa":
                self._render_grid()

        self._store.subscribe("pantry", _on_pantry_store)
        self._store.subscribe("recipes", _on_recipes_store)

        self._render_all()

    def on_activate(self) -> None:
        self._items = self._store.get_pantry()
        meta = self._store.get_pantry_meta()
        self._source = str(meta.get("source") or "local")
        self._source_name = str(meta.get("sourceName") or "")
        self._render_all()

    def on_deactivate(self) -> None:
        if self._debouncer.is_pending:
            self._debouncer.flush()
