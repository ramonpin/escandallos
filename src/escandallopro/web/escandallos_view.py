"""DOM view controller for Escandallos (recipe costing and Obsidian export)."""

from __future__ import annotations

import asyncio
from typing import Any, cast

import js

from escandallopro.domain.escandallos import (
    EU_ALLERGENS,
    INGREDIENT_FIELD_DECIMALS,
    compute_ingredient_metrics,
    compute_recipe_totals,
    filter_pantry_items,
    generate_obsidian_markdown,
    get_demo_state,
    normalize_pantry_item,
    parse_markdown_escandallo,
)
from escandallopro.domain.models import Ingredient, PantryItem, Recipe
from escandallopro.domain.store import (
    Store,
    apply_pantry_updates_to_recipe,
    find_outdated_ingredients,
    match_pantry_item,
)
from escandallopro.domain.utils import (
    UNITS,
    compact_number_str,
    escape_html,
    fold_text,
    format_currency,
    format_number,
    format_title_case,
    generate_id,
    normalize_unit,
    parse_locale_float,
    slugify_filename,
)

from .bridge import (
    Debouncer,
    EventRegistry,
    by_id,
    closest,
    copy_text_to_clipboard,
    first_file,
    js_obj,
    open_text_file_picker,
    qs,
    qsa,
    save_text_file,
    schedule_next_frame,
)
from .ui import AppUI


class EscandallosView:
    """View controller for #escandallos."""

    def __init__(self, store: Store, ui: AppUI) -> None:
        self._store = store
        self._ui = ui
        self._events = EventRegistry()
        self._debouncer = Debouncer()
        self._state: Recipe = get_demo_state()
        self._is_mounted = False
        self._is_saving_own_recipe = False
        self._cached_pantry: list[PantryItem] = []
        self._pantry_visible_results: list[dict[str, Any]] = []
        self._active_pantry_index = -1
        self._pantry_results_open = False
        self._suppress_pantry_focus_open = False

    def _show_toast(self, message: str, toast_type: str = "success") -> None:
        self._ui.show_toast(message, toast_type)

    def _format_curr(self, num: float, symbol: str | None = None) -> str:
        return format_currency(num, symbol or self._state.get("currencySymbol") or "€")

    @staticmethod
    def _unit_select_options(selected: str) -> str:
        normalized = normalize_unit(selected)
        return "".join(
            f'<option value="{unit}"{" selected" if unit == normalized else ""}>{unit}</option>'
            for unit in UNITS
        )

    def _render_allergens(self) -> None:
        container = by_id("allergensContainer")
        if container is None:
            return
        selected = self._state.get("allergens") or []
        cards: list[str] = []
        for allergen in EU_ALLERGENS:
            checked = allergen["id"] in selected
            cls = (
                "bg-[#3d2410] border-amber-400 text-amber-200 shadow-sm"
                if checked
                else "bg-[#141218] border-[#33303a] text-[#cac4d0] hover:bg-[#24222a] hover:text-[#e6e1e5]"
            )
            cards.append(
                f'<label class="flex items-center gap-2 p-2 rounded-xl border text-xs font-medium cursor-pointer transition select-none {cls}">'
                f'<input type="checkbox" data-allergen="{allergen["id"]}" {"checked" if checked else ""} '
                f'class="sr-only" aria-label="Alérgeno {allergen["name"]}">'
                f'<span class="text-base leading-none">{allergen["icon"]}</span>'
                f'<span class="truncate">{allergen["name"]}</span>'
                "</label>"
            )
        container.innerHTML = "".join(cards)

    def _render_pantry_sync_banner(self) -> None:
        banner = by_id("pantrySyncBanner")
        if banner is None:
            return
        pantry = [dict(p) for p in self._store.get_pantry()]
        outdated = find_outdated_ingredients(dict(self._state), pantry)
        if not outdated:
            banner.classList.add("hidden")
            return

        summary_el = by_id("pantrySyncSummary")
        list_el = by_id("pantrySyncDetails")
        if summary_el is not None:
            summary_el.textContent = (
                "1 ingrediente tiene precio o merma distintos en la Despensa actual:"
                if len(outdated) == 1
                else f"{len(outdated)} ingredientes tienen precios o mermas distintos en la Despensa actual:"
            )
        if list_el is not None:
            sym = self._state.get("currencySymbol") or "€"
            badges: list[str] = []
            for entry in outdated[:6]:
                parts: list[str] = []
                changes = entry["changes"]
                if "unitPrice" in changes:
                    parts.append(
                        f"{format_number(changes['unitPrice']['from'], 4)} → "
                        f"{format_number(changes['unitPrice']['to'], 4)} {sym}/{escape_html(entry['unit'])}"
                    )
                if "wastePct" in changes:
                    parts.append(
                        f"Merma {format_number(changes['wastePct']['from'], 1)}% → "
                        f"{format_number(changes['wastePct']['to'], 1)}%"
                    )
                badges.append(
                    '<span class="inline-flex items-center gap-1.5 bg-[#191720] border border-amber-500/30 rounded-lg px-2.5 py-1 text-xs">'
                    f'<strong class="text-[#f3eff4]">{escape_html(entry["ingredientName"])}</strong>'
                    f'<span class="font-mono text-amber-300">{escape_html(" · ".join(parts))}</span>'
                    "</span>"
                )
            extra = (
                f'<span class="text-xs text-amber-200/80">+{len(outdated) - 6} más</span>'
                if len(outdated) > 6
                else ""
            )
            list_el.innerHTML = "".join(badges) + extra
        banner.classList.remove("hidden")

    def _pantry_badge_html(
        self, ing: Ingredient, pantry: list[dict[str, Any]], outdated_ids: set[str]
    ) -> str:
        ing_id = ing["id"]
        if ing_id in outdated_ids:
            return (
                '<button type="button" data-action="sync-pantry" '
                'class="mt-1 inline-flex items-center gap-1 text-[11px] font-medium text-amber-300 hover:text-amber-200 '
                'bg-amber-950/50 hover:bg-amber-900/60 border border-amber-500/40 px-2 py-0.5 rounded-lg transition" '
                'title="Actualizar precio y merma desde la Despensa">↻ Sincronizar despensa</button>'
            )
        matched = match_pantry_item(dict(ing), pantry)
        if bool(ing.get("name") and str(ing["name"]).strip()) and matched is None:
            return (
                '<button type="button" data-action="save-to-pantry" '
                'class="mt-1 inline-flex items-center gap-1 text-[11px] font-medium text-[#d0bcff] hover:text-[#eaddff] '
                'bg-[#4f378b]/30 hover:bg-[#4f378b]/50 border border-[#7c3aed]/40 px-2 py-0.5 rounded-lg transition" '
                'title="Guardar este ingrediente en la Despensa">+ Despensa</button>'
            )
        return ""

    def _update_ingredient_pantry_badges(self, ing: Ingredient) -> None:
        pantry = [dict(p) for p in self._store.get_pantry()]
        outdated_ids = {
            d["ingredientId"]
            for d in find_outdated_ingredients(dict(self._state), pantry)
        }
        badge_html = self._pantry_badge_html(ing, pantry, outdated_ids)
        for slot in qsa(f'[data-id="{ing["id"]}"] [data-slot="pantry-badge"]'):
            slot.innerHTML = badge_html

    def _render_ingredients_table(self) -> None:
        tbody = by_id("ingredientsTableBody")
        mobile_list = by_id("ingredientsMobileList")
        if tbody is None or mobile_list is None:
            return

        pantry = [dict(p) for p in self._store.get_pantry()]
        outdated_ids = {
            d["ingredientId"]
            for d in find_outdated_ingredients(dict(self._state), pantry)
        }

        tr_parts: list[str] = []
        card_parts: list[str] = []

        for index, ing in enumerate(self._state["ingredients"]):
            ing["unit"] = normalize_unit(ing["unit"])
            metrics = compute_ingredient_metrics(dict(ing))
            safe_name = escape_html(ing["name"])
            label_name = safe_name if ing["name"] else f"Ingrediente {index + 1}"
            badge_html = self._pantry_badge_html(ing, pantry, outdated_ids)
            unit_opts = self._unit_select_options(ing["unit"])

            tr_parts.append(
                f'<tr data-id="{escape_html(ing["id"])}" class="hover:bg-[#25222c]/60 transition group">'
                f'<td class="py-3 pl-4 pr-2 font-mono text-xs sm:text-sm text-[#79747e] text-center">{index + 1}</td>'
                '<td class="py-3 px-3">'
                f'<input type="text" data-field="name" value="{safe_name}" placeholder="Nombre del ingrediente..." '
                f'aria-label="Nombre del ingrediente {index + 1}" '
                'class="w-full px-3.5 py-2.5 sm:py-3 bg-transparent hover:bg-[#141218] focus:bg-[#141218] '
                "border border-transparent hover:border-[#3e3c46] focus:border-amber-400 rounded-xl "
                'text-sm sm:text-base font-semibold text-[#f3eff4] placeholder-[#79747e] focus:outline-none transition">'
                f'<div data-slot="pantry-badge" class="px-1">{badge_html}</div>'
                "</td>"
                '<td class="py-3 px-3">'
                f'<input type="text" inputmode="decimal" data-field="grossQty" value="{format_number(ing["grossQty"], INGREDIENT_FIELD_DECIMALS["grossQty"])}" '
                f'aria-label="Cantidad bruta de {label_name}" '
                'class="w-full px-3 py-2.5 sm:py-3 bg-[#141218] focus:bg-[#191720] border border-[#33303a] '
                'focus:border-amber-400 rounded-xl text-right font-mono text-sm sm:text-base font-medium text-[#f3eff4] focus:outline-none">'
                "</td>"
                '<td class="py-3 px-2">'
                f'<select data-field="unit" aria-label="Unidad de medida de {label_name}" '
                'class="w-full px-2 py-2.5 sm:py-3 bg-[#141218] focus:bg-[#191720] border border-[#33303a] '
                f'focus:border-amber-400 rounded-xl text-center font-mono text-sm sm:text-base font-medium text-[#f3eff4] focus:outline-none">{unit_opts}</select>'
                "</td>"
                '<td class="py-3 px-3">'
                f'<input type="text" inputmode="decimal" data-field="wastePct" value="{format_number(ing["wastePct"], INGREDIENT_FIELD_DECIMALS["wastePct"])}" '
                f'aria-label="Porcentaje de merma de {label_name}" '
                'class="w-full px-3 py-2.5 sm:py-3 bg-[#141218] focus:bg-[#191720] border border-[#33303a] '
                'focus:border-amber-400 rounded-xl text-right font-mono text-sm sm:text-base text-amber-300 font-medium focus:outline-none">'
                "</td>"
                f'<td class="py-3 px-3 text-right font-mono text-sm sm:text-base text-[#cac4d0] bg-[#17151c] font-medium" data-cell="netQty">'
                f"{format_number(metrics['netQty'], 3)} {ing['unit']}</td>"
                '<td class="py-3 px-3">'
                f'<input type="text" inputmode="decimal" data-field="unitPrice" value="{format_number(ing["unitPrice"], INGREDIENT_FIELD_DECIMALS["unitPrice"])}" '
                f'aria-label="Precio unitario de {label_name}" '
                'class="w-full px-3 py-2.5 sm:py-3 bg-[#141218] focus:bg-[#191720] border border-[#33303a] '
                'focus:border-amber-400 rounded-xl text-right font-mono text-sm sm:text-base font-medium text-[#f3eff4] focus:outline-none">'
                "</td>"
                f'<td class="py-3 px-3 text-right font-mono text-sm sm:text-base text-[#938f99] font-medium" data-cell="effectiveUnitPrice">'
                f"{self._format_curr(metrics['effectiveUnitPrice'])}</td>"
                f'<td class="py-3 px-4 text-right font-mono text-sm sm:text-base font-bold text-amber-300 bg-[#2a1d12]/40" data-cell="totalCost">'
                f"{self._format_curr(metrics['totalCost'])}</td>"
                '<td class="py-3 pl-1 pr-4 text-center no-print">'
                f'<button type="button" data-action="remove" aria-label="Eliminar {label_name}" '
                'class="p-2 text-[#79747e] hover:text-rose-400 hover:bg-rose-950/40 rounded-xl transition" title="Eliminar ingrediente">'
                '<svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">'
                '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"/></svg></button>'
                "</td>"
                "</tr>"
            )

            card_parts.append(
                f'<div data-id="{escape_html(ing["id"])}" class="p-3.5 bg-[#1e1b24] space-y-3">'
                '<div class="space-y-1.5">'
                '<div class="flex items-center justify-between gap-2">'
                f'<span class="px-2 py-0.5 rounded-md bg-[#282630] text-[#cac4d0] font-mono text-xs font-semibold">Ingrediente #{index + 1}</span>'
                f'<button type="button" data-action="remove" aria-label="Eliminar {label_name}" '
                'class="px-2 py-1 text-xs font-medium text-rose-400 hover:bg-rose-950/40 active:bg-rose-900/60 rounded-lg transition flex items-center gap-1" title="Eliminar ingrediente">'
                '<svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">'
                '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" '
                'd="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/></svg>'
                "<span>Quitar</span></button>"
                "</div>"
                f'<input type="text" data-field="name" value="{safe_name}" placeholder="Nombre del ingrediente..." '
                f'aria-label="Nombre del ingrediente {index + 1}" '
                'class="w-full min-w-0 px-3 py-2 bg-[#141218] focus:bg-[#191720] border border-[#33303a] focus:border-amber-400 rounded-xl text-sm font-semibold text-[#f3eff4] focus:outline-none">'
                f'<div data-slot="pantry-badge">{badge_html}</div>'
                "</div>"
                '<div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5">'
                "<div>"
                '<label class="block text-[11px] font-semibold uppercase text-[#938f99] mb-1">Cant. Bruta</label>'
                f'<input type="text" inputmode="decimal" data-field="grossQty" value="{format_number(ing["grossQty"], INGREDIENT_FIELD_DECIMALS["grossQty"])}" '
                'aria-label="Cantidad bruta" class="w-full min-w-0 px-2.5 py-2 bg-[#141218] focus:bg-[#191720] border border-[#33303a] focus:border-amber-400 rounded-lg font-mono text-sm text-[#f3eff4] text-right focus:outline-none">'
                "</div>"
                "<div>"
                '<label class="block text-[11px] font-semibold uppercase text-[#938f99] mb-1">Unidad</label>'
                f'<select data-field="unit" aria-label="Unidad" class="w-full min-w-0 px-2.5 py-2 bg-[#141218] focus:bg-[#191720] border border-[#33303a] focus:border-amber-400 rounded-lg font-mono text-sm text-[#f3eff4] text-center focus:outline-none">{unit_opts}</select>'
                "</div>"
                "<div>"
                '<label class="block text-[11px] font-semibold uppercase text-amber-400 mb-1">Merma %</label>'
                f'<input type="text" inputmode="decimal" data-field="wastePct" value="{format_number(ing["wastePct"], INGREDIENT_FIELD_DECIMALS["wastePct"])}" '
                'aria-label="Porcentaje de merma" class="w-full min-w-0 px-2.5 py-2 bg-[#141218] focus:bg-[#191720] border border-[#33303a] focus:border-amber-400 rounded-lg font-mono text-sm text-amber-300 text-right focus:outline-none">'
                "</div>"
                "<div>"
                '<label class="block text-[11px] font-semibold uppercase text-[#938f99] mb-1">Precio / Ud</label>'
                f'<input type="text" inputmode="decimal" data-field="unitPrice" value="{format_number(ing["unitPrice"], INGREDIENT_FIELD_DECIMALS["unitPrice"])}" '
                'aria-label="Precio unitario" class="w-full min-w-0 px-2.5 py-2 bg-[#141218] focus:bg-[#191720] border border-[#33303a] focus:border-amber-400 rounded-lg font-mono text-sm text-[#f3eff4] text-right focus:outline-none">'
                "</div>"
                "</div>"
                '<div class="flex flex-wrap items-center justify-between gap-2 pt-2.5 border-t border-[#2d2b35] text-xs">'
                '<div class="text-[#938f99]">'
                f'Neto: <span class="font-mono font-semibold text-[#e6e1e5]" data-cell="netQty">{format_number(metrics["netQty"], 3)} {ing["unit"]}</span>'
                '<span class="mx-1 text-[#49454f]">|</span>'
                f'Real/Ud: <span class="font-mono text-[#cac4d0]" data-cell="effectiveUnitPrice">{self._format_curr(metrics["effectiveUnitPrice"])}</span>'
                "</div>"
                f'<div class="font-mono font-bold text-sm text-amber-300 bg-[#3a2210] border border-amber-500/40 px-2.5 py-1 rounded-lg ml-auto" data-cell="totalCost">'
                f"{self._format_curr(metrics['totalCost'])}</div>"
                "</div>"
                "</div>"
            )

        tbody.innerHTML = "".join(tr_parts)
        mobile_list.innerHTML = "".join(card_parts)
        self._render_pantry_sync_banner()

    def _render_recipe_library(self) -> None:
        select = by_id("recipeLibrarySelect")
        count_badge = by_id("recipeLibraryCount")
        delete_btn = by_id("btnDeleteRecipe")
        if select is None:
            return

        recipes = self._store.list_recipes()
        pantry = [dict(p) for p in self._store.get_pantry()]
        active_id = self._state["id"]

        options: list[str] = []
        for rec in recipes:
            totals = compute_recipe_totals(dict(rec))
            title = (rec["recipeName"] or "Escandallo sin título").strip()
            code = f"[{rec['recipeCode']}] " if rec["recipeCode"] else ""
            outdated_count = len(find_outdated_ingredients(dict(rec), pantry))
            sync_mark = " ⚠" if outdated_count > 0 else ""
            cost_label = format_currency(
                totals["costPerPortion"], rec.get("currencySymbol") or "€"
            )
            sel_attr = " selected" if rec["id"] == active_id else ""
            options.append(
                f'<option value="{escape_html(rec["id"])}"{sel_attr}>'
                f"{escape_html(code + title)} — {escape_html(cost_label)}/rac.{sync_mark}</option>"
            )
        select.innerHTML = "".join(options)

        if count_badge is not None:
            n = len(recipes)
            count_badge.textContent = f"{n} ficha{'' if n == 1 else 's'}"
        if delete_btn is not None:
            delete_btn.disabled = len(recipes) <= 1

    def _render_team_datalist(self) -> None:
        datalist = by_id("teamMembersList")
        if datalist is None:
            return
        datalist.innerHTML = "".join(
            f'<option value="{escape_html(name)}"></option>'
            for name in self._store.get_employee_names()
        )

    def _persist_current_recipe(self, *, immediate: bool = False) -> None:
        if not self._state.get("id"):
            return

        def _write() -> None:
            self._is_saving_own_recipe = True
            try:
                self._store.save_recipe(dict(self._state))
            finally:
                self._is_saving_own_recipe = False
            self._render_recipe_library()

        if immediate:
            self._debouncer.cancel()
            _write()
            return
        self._debouncer.schedule(0.16, _write)

    def _recalculate_and_sync(self, *, immediate: bool = False) -> None:
        totals = compute_recipe_totals(dict(self._state))
        sym = self._state["currencySymbol"]

        el_total_cost = by_id("kpiTotalCost")
        if el_total_cost is None:
            return
        el_total_cost.textContent = self._format_curr(totals["totalCost"], sym)

        weight_kg = totals["totalNetGrams"] / 1000.0
        weight_text = format_number(weight_kg, 3)
        has_non_ponderable = totals["ponderableCount"] < len(self._state["ingredients"])
        if totals["ponderableCount"] == 0:
            weight_label = "Peso neto: N/D (insumos en ud/mjo)"
        elif has_non_ponderable:
            weight_label = f"Peso neto est.: {weight_text} kg*"
        else:
            weight_label = f"Peso neto est.: {weight_text} kg"

        kpi_weight_el = by_id("kpiTotalWeight")
        kpi_weight_el.textContent = weight_label
        kpi_weight_el.title = (
            "Los ingredientes en unidades o manojos no se suman al peso en kilogramos."
            if has_non_ponderable
            else ""
        )

        by_id("kpiPortionCost").textContent = self._format_curr(
            totals["costPerPortion"], sym
        )
        portions_str = compact_number_str(totals["portions"])
        by_id(
            "kpiPortionsLabel"
        ).textContent = (
            f"Para {portions_str} {'ración' if totals['portions'] == 1 else 'raciones'}"
        )

        by_id("kpiSuggestedNet").textContent = self._format_curr(
            totals["suggestedNetPrice"], sym
        )
        by_id(
            "kpiTargetFcLabel"
        ).textContent = f"Según Food Cost {compact_number_str(totals['targetFc'])}%"

        by_id(
            "kpiTaxBadge"
        ).textContent = f"+{compact_number_str(totals['taxPct'])}% IVA"
        by_id("kpiSuggestedGross").textContent = self._format_curr(
            totals["suggestedGrossPrice"], sym
        )

        fc_el = by_id("kpiRealFoodCost")
        fc_dot = by_id("kpiFcStatusDot")
        fc_hint = by_id("kpiRealFcHint")
        fc_el.textContent = f"{format_number(totals['realFoodCostPct'], 1)}%"

        if totals["realFoodCostPct"] <= totals["targetFc"]:
            fc_el.className = "text-xl sm:text-2xl font-bold font-mono text-emerald-400"
            fc_dot.className = "w-2.5 h-2.5 rounded-full bg-emerald-400"
            fc_hint.textContent = "Óptimo (Dentro de objetivo)"
        elif totals["realFoodCostPct"] <= totals["targetFc"] + 5:
            fc_el.className = "text-xl sm:text-2xl font-bold font-mono text-amber-400"
            fc_dot.className = "w-2.5 h-2.5 rounded-full bg-amber-400"
            fc_hint.textContent = "Atención (Ligeramente alto)"
        else:
            fc_el.className = "text-xl sm:text-2xl font-bold font-mono text-rose-400"
            fc_dot.className = "w-2.5 h-2.5 rounded-full bg-rose-400"
            fc_hint.textContent = "Alerta (Desviación crítica)"

        by_id("kpiGrossMargin").textContent = self._format_curr(
            totals["grossMarginPerPortion"], sym
        )
        by_id(
            "kpiTotalBatchMargin"
        ).textContent = (
            f"Lote total: {self._format_curr(totals['totalBatchMargin'], sym)}"
        )

        by_id("tableTotalNetWeight").textContent = (
            "N/D"
            if totals["ponderableCount"] == 0
            else f"{weight_text} kg{'*' if has_non_ponderable else ''}"
        )
        by_id("tableTotalCost").textContent = self._format_curr(
            totals["totalCost"], sym
        )

        self._persist_current_recipe(immediate=immediate)
        self._render_pantry_sync_banner()

    def _populate_form_inputs(self) -> None:
        if by_id("recipeName") is None:
            return
        by_id("recipeName").value = self._state.get("recipeName") or ""
        by_id("recipeCode").value = self._state.get("recipeCode") or ""
        by_id("recipeCategory").value = (
            self._state.get("recipeCategory") or "Plato Principal - Carnes"
        )
        by_id("recipeChef").value = self._state.get("recipeChef") or ""
        by_id("recipeTime").value = str(self._state.get("recipeTime") or 0)
        by_id("recipeTags").value = self._state.get("recipeTags") or ""
        by_id("recipePortions").value = compact_number_str(
            float(self._state.get("recipePortions") or 1)
        )
        by_id("targetFoodCost").value = format_number(
            self._state.get("targetFoodCost") or 30, 1
        )
        by_id("taxRate").value = compact_number_str(
            float(self._state.get("taxRate", 10))
        )
        by_id("realMenuPrice").value = format_number(
            self._state.get("realMenuPrice") or 0, 2
        )
        by_id("currencySymbol").value = self._state.get("currencySymbol") or "€"

        by_id("optIncludeYaml").checked = self._state.get("optIncludeYaml") is not False
        by_id("optIncludeCallouts").checked = (
            self._state.get("optIncludeCallouts") is not False
        )
        by_id("optWikiLinks").checked = self._state.get("optWikiLinks") is not False

        by_id("recipeSteps").value = self._state.get("recipeSteps") or ""
        by_id("recipePlating").value = self._state.get("recipePlating") or ""
        by_id("recipeConservation").value = self._state.get("recipeConservation") or ""

        self._render_allergens()
        self._render_ingredients_table()
        self._render_recipe_library()
        self._recalculate_and_sync(immediate=True)

    async def _download_markdown_file(self, _event: Any = None) -> None:
        totals = compute_recipe_totals(dict(self._state))
        md_content = generate_obsidian_markdown(totals, dict(self._state))
        filename = (
            f"{slugify_filename(self._state.get('recipeName') or 'escandallo')}.md"
        )

        res = await save_text_file(
            content=md_content,
            filename=filename,
            mime="text/markdown",
            description="Documento Markdown de Obsidian (*.md)",
            extensions=[".md"],
        )
        if not res.get("saved"):
            return
        if res.get("method") in ("picker", "overwrite"):
            self._show_toast(
                f'Ficha guardada con éxito como "{res["name"]}".', "success"
            )
        elif res.get("isFileOrigin"):
            self._show_toast(
                f'Archivo "{filename}" descargado. (Bajo HTTPS o en Chromium podrás elegir carpeta con el selector del sistema).',
                "success",
            )
        else:
            self._show_toast(f'Archivo "{filename}" descargado.', "success")

    async def _copy_markdown_to_clipboard(self, _event: Any = None) -> None:
        totals = compute_recipe_totals(dict(self._state))
        md_content = generate_obsidian_markdown(totals, dict(self._state))
        ok = await copy_text_to_clipboard(md_content)
        if ok:
            self._show_toast(
                "Markdown copiado al portapapeles. Pégalo directamente en Obsidian.",
                "success",
            )
        else:
            self._show_toast("No se pudo copiar automáticamente.", "warning")

    def _apply_parsed_markdown(self, content: str, file_name: str = "") -> None:
        try:
            parsed = parse_markdown_escandallo(content)
            if not parsed or (
                not parsed.get("recipeName")
                and len(parsed.get("ingredients") or []) == 0
            ):
                self._show_toast(
                    "No se reconoció un formato de escandallo válido en el archivo.",
                    "warning",
                )
                return

            current_has_content = bool(
                str(self._state.get("recipeName") or "").strip()
            ) and any(
                bool(str(i.get("name") or "").strip())
                for i in self._state["ingredients"]
            )

            if current_has_content:
                self._state = self._store.create_recipe(parsed)
            else:
                self._state = {**self._state, **parsed}  # type: ignore[typeddict-item]

            self._populate_form_inputs()
            display_name = parsed.get("recipeName") or file_name or "Escandallo"
            self._show_toast(f"«{display_name}» cargado en la biblioteca.", "success")
        except Exception as err:  # noqa: BLE001
            js.console.error("Error al procesar el archivo Markdown:", str(err))
            self._show_toast(
                "Ocurrió un error al procesar el archivo Markdown.", "warning"
            )

    async def _load_markdown_file(self, _event: Any = None) -> None:
        status, content, name, _handle = await open_text_file_picker(
            description="Documento Markdown de Obsidian (*.md)",
            mime="text/markdown",
            extensions=[".md", ".markdown"],
        )
        if status == "cancelled":
            return
        if status == "ok":
            self._apply_parsed_markdown(content, name)
            return
        file_input = by_id("fileImportInput")
        if file_input is not None:
            file_input.click()

    @staticmethod
    def _build_free_ingredient_button(query: str) -> str:
        clean_query = str(query or "").strip()
        if not clean_query:
            return ""
        display_name = format_title_case(clean_query)
        return (
            f'<button type="button" data-pantry-action="create" data-pantry-query="{escape_html(clean_query)}" '
            'class="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-amber-500 hover:bg-amber-400 active:scale-95 text-[#2a1700] text-xs font-bold transition">'
            '<svg class="w-3.5 h-3.5 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">'
            '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/></svg>'
            f"<span>Crear ingrediente libre «{escape_html(display_name)}»</span>"
            "</button>"
        )

    def _set_pantry_active_index(self, index: int, *, scroll: bool = True) -> None:
        inp = by_id("pantrySearchInput")
        results = by_id("pantrySearchResults")
        if inp is None or results is None:
            return

        options = qsa('[role="option"]', results)
        if not options:
            self._active_pantry_index = -1
            inp.removeAttribute("aria-activedescendant")
            return

        if index < 0:
            index = len(options) - 1
        if index >= len(options):
            index = 0
        self._active_pantry_index = index

        for option_index, option in enumerate(options):
            is_active = option_index == index
            option.setAttribute("aria-selected", "true" if is_active else "false")
            option.classList.toggle("bg-[#2f293a]", is_active)
            option.classList.toggle("ring-1", is_active)
            option.classList.toggle("ring-inset", is_active)
            option.classList.toggle("ring-amber-400/20", is_active)

        active_option = options[index]
        inp.setAttribute("aria-activedescendant", str(active_option.id))

        if scroll:
            top = int(active_option.offsetTop)
            bottom = top + int(active_option.offsetHeight)
            scroll_top = int(results.scrollTop)
            client_height = int(results.clientHeight)
            if top < scroll_top:
                results.scrollTop = top
            elif bottom > scroll_top + client_height:
                results.scrollTop = bottom - client_height

    def _render_pantry_results(self, query: str = "") -> None:
        results_el = by_id("pantrySearchResults")
        hint = by_id("pantrySearchHint")
        if results_el is None:
            return

        search = str(query or "")
        free_button = self._build_free_ingredient_button(search)
        self._pantry_visible_results = filter_pantry_items(
            [dict(p) for p in self._cached_pantry], search
        )
        total = len(self._pantry_visible_results)
        results_el.scrollTop = 0

        if total == 0:
            empty_msg = (
                f'No hay coincidencias para «<span class="text-[#e6e1e5] font-medium">{escape_html(search.strip())}</span>».'
                if search.strip()
                else "La despensa no contiene insumos."
            )
            results_el.innerHTML = (
                '<div class="px-4 py-5 text-center space-y-3">'
                f'<p class="text-xs text-[#938f99]">{empty_msg}</p>'
                f"{free_button}</div>"
            )
            if hint is not None:
                hint.textContent = "No hay resultados en la despensa."
            self._set_pantry_active_index(-1, scroll=False)
            return

        sym = escape_html(self._state.get("currencySymbol") or "€")
        header_label = (
            f"{total} resultado{'' if total == 1 else 's'}"
            if search.strip()
            else f"{total} insumo{'' if total == 1 else 's'} en la despensa"
        )

        rows: list[str] = []
        for idx, item in enumerate(self._pantry_visible_results):
            price_label = (
                f"{format_number(item['unitPrice'], INGREDIENT_FIELD_DECIMALS['unitPrice'])} "
                f"{sym}/{escape_html(item['unit'])}"
            )
            waste_label = (
                f"Merma {format_number(item['wastePct'], 1)}%"
                if item["wastePct"] > 0
                else "Sin merma"
            )
            category_label = item.get("categoria") or "Sin categoría"
            active_cls = (
                "bg-[#2f293a] ring-1 ring-inset ring-amber-400/20" if idx == 0 else ""
            )
            rows.append(
                f'<button type="button" role="option" id="pantryOption{idx}" data-pantry-action="select" data-pantry-index="{idx}" '
                f'aria-selected="{"true" if idx == 0 else "false"}" '
                f'class="w-full text-left px-3.5 py-2.5 flex items-start gap-3 border-b border-[#2d2b35] last:border-0 hover:bg-[#2b2930] focus:outline-none transition {active_cls}">'
                '<span class="min-w-0 flex-1">'
                f'<span class="block truncate text-sm font-semibold text-[#f3eff4]">{escape_html(item["name"])}</span>'
                f'<span class="mt-0.5 block truncate text-[11px] text-[#938f99]">{escape_html(category_label)} · {escape_html(item["unit"])}</span>'
                "</span>"
                '<span class="shrink-0 text-right">'
                f'<span class="block font-mono text-xs font-semibold text-amber-300">{price_label}</span>'
                f'<span class="mt-0.5 block text-[10px] text-[#938f99]">{waste_label}</span>'
                "</span>"
                "</button>"
            )

        results_el.innerHTML = (
            '<div class="sticky top-0 z-10 px-3.5 py-1.5 bg-[#1b191f]/95 backdrop-blur-sm border-b border-[#2d2b35] '
            'flex items-center justify-between gap-2 text-[10px] uppercase tracking-wider text-[#79747e]">'
            f"<span>{header_label}</span>"
            '<span class="normal-case tracking-normal">↑↓ mover · Enter añadir</span>'
            "</div>"
            f"{''.join(rows)}"
        )
        if hint is not None:
            hint.textContent = f"{total} resultado{'' if total == 1 else 's'} disponible{'' if total == 1 else 's'} en la despensa."
        self._set_pantry_active_index(0, scroll=False)

    def _open_pantry_results(self) -> None:
        inp = by_id("pantrySearchInput")
        results = by_id("pantrySearchResults")
        if inp is None or results is None:
            return
        results.classList.remove("hidden")
        self._pantry_results_open = True
        inp.setAttribute("aria-expanded", "true")
        self._render_pantry_results(str(inp.value))

    def _close_pantry_results(self) -> None:
        inp = by_id("pantrySearchInput")
        results = by_id("pantrySearchResults")
        if inp is None or results is None:
            return
        results.classList.add("hidden")
        self._pantry_results_open = False
        self._active_pantry_index = -1
        inp.setAttribute("aria-expanded", "false")
        inp.removeAttribute("aria-activedescendant")

    def _refresh_pantry_results(self) -> None:
        if not self._pantry_results_open:
            return
        inp = by_id("pantrySearchInput")
        if inp is not None:
            self._render_pantry_results(str(inp.value))

    @staticmethod
    def _update_pantry_clear_button() -> None:
        inp = by_id("pantrySearchInput")
        btn = by_id("btnClearPantrySearch")
        if inp is not None and btn is not None:
            btn.classList.toggle("hidden", len(str(inp.value)) == 0)

    @staticmethod
    def _focus_ingredient_field(ingredient_id: str, field: str = "grossQty") -> None:
        if not ingredient_id:
            return

        def _do_focus() -> None:
            is_mobile = int(js.window.innerWidth) < 768
            root_el = qs(
                "#ingredientsMobileList" if is_mobile else "#ingredientsTableBody"
            )
            if root_el is None:
                return
            block = next(
                (
                    el
                    for el in qsa("[data-id]", root_el)
                    if el.dataset.id == ingredient_id
                ),
                None,
            )
            target = qs(f'[data-field="{field}"]', block) if block is not None else None
            if target is None:
                return
            target.focus(js_obj({"preventScroll": True}))
            if hasattr(target, "select"):
                target.select()
            target.scrollIntoView(js_obj({"behavior": "smooth", "block": "center"}))

        schedule_next_frame(_do_focus)

    def _add_pantry_item_to_recipe(self, raw_item: dict[str, Any]) -> str | None:
        item = normalize_pantry_item(raw_item)
        if item is None:
            return None

        existing = next(
            (
                ing
                for ing in self._state["ingredients"]
                if fold_text(ing["name"]) == fold_text(item["name"])
                and normalize_unit(ing["unit"]) == item["unit"]
            ),
            None,
        )
        if existing is not None:
            self._show_toast(
                f"«{item['name']}» ya está en el escandallo. No se ha modificado la cantidad."
            )
            return existing["id"]

        new_ing: Ingredient = {
            "id": generate_id(),
            "pantryItemId": item.get("id") or raw_item.get("id") or None,
            "name": item["name"],
            "grossQty": item["grossQty"],
            "unit": item["unit"],
            "wastePct": item["wastePct"],
            "unitPrice": item["unitPrice"],
        }
        self._state["ingredients"].append(new_ing)
        self._render_ingredients_table()
        self._recalculate_and_sync(immediate=True)
        self._show_toast(f"Insumo «{item['name']}» añadido al escandallo.")
        return new_ing["id"]

    def _add_free_ingredient_from_query(self, query: str) -> str | None:
        name = format_title_case(str(query or "").strip())
        if not name:
            return None
        new_ing: Ingredient = {
            "id": generate_id(),
            "pantryItemId": None,
            "name": name,
            "grossQty": 0.100,
            "unit": "kg",
            "wastePct": 0.0,
            "unitPrice": 0.0,
        }
        self._state["ingredients"].append(new_ing)
        self._render_ingredients_table()
        self._recalculate_and_sync(immediate=True)
        self._show_toast(
            f"Ingrediente libre «{name}» añadido. Puedes guardarlo en Despensa con «+ Despensa»."
        )
        return new_ing["id"]

    def _focus_pantry_search_without_opening(self) -> None:
        inp = by_id("pantrySearchInput")
        if inp is None:
            return
        self._suppress_pantry_focus_open = True
        inp.focus()

        async def _reset() -> None:
            await asyncio.sleep(0)
            self._suppress_pantry_focus_open = False

        asyncio.create_task(_reset())

    def _select_pantry_result(self, index: int) -> None:
        if not (0 <= index < len(self._pantry_visible_results)):
            return
        item = self._pantry_visible_results[index]
        ingredient_id = self._add_pantry_item_to_recipe(item)
        inp = by_id("pantrySearchInput")
        if inp is not None:
            inp.value = ""
            self._update_pantry_clear_button()
        self._close_pantry_results()
        if ingredient_id:
            self._focus_ingredient_field(ingredient_id)
        else:
            self._focus_pantry_search_without_opening()

    def _bind_pantry_picker_events(self) -> None:
        picker = by_id("pantryPicker")
        inp = by_id("pantrySearchInput")
        results = by_id("pantrySearchResults")
        clear_btn = by_id("btnClearPantrySearch")
        if picker is None or inp is None or results is None:
            return

        self._events.add(
            inp,
            "focus",
            lambda _e: (
                None
                if self._suppress_pantry_focus_open
                else self._open_pantry_results()
            ),
        )
        self._events.add(
            inp,
            "click",
            lambda _e: (
                None if self._pantry_results_open else self._open_pantry_results()
            ),
        )

        def _on_search_input(_e: Any) -> None:
            self._update_pantry_clear_button()
            self._open_pantry_results()

        def _on_search_keydown(event: Any) -> None:
            key = str(event.key)
            if key == "ArrowDown":
                event.preventDefault()
                if not self._pantry_results_open:
                    self._open_pantry_results()
                else:
                    self._set_pantry_active_index(self._active_pantry_index + 1)
            elif key == "ArrowUp":
                event.preventDefault()
                if not self._pantry_results_open:
                    self._open_pantry_results()
                else:
                    self._set_pantry_active_index(self._active_pantry_index - 1)
            elif key == "Enter":
                if self._pantry_results_open and self._active_pantry_index >= 0:
                    event.preventDefault()
                    self._select_pantry_result(self._active_pantry_index)
            elif key == "Escape":
                event.preventDefault()
                if self._pantry_results_open:
                    self._close_pantry_results()
                elif str(inp.value):
                    inp.value = ""
                    self._update_pantry_clear_button()
            elif key == "Tab":
                self._close_pantry_results()

        self._events.add(inp, "input", _on_search_input)
        self._events.add(inp, "keydown", _on_search_keydown)

        def _on_clear_click(_e: Any) -> None:
            inp.value = ""
            self._update_pantry_clear_button()
            inp.focus()
            self._open_pantry_results()

        self._events.add(clear_btn, "click", _on_clear_click)

        self._events.add(
            results,
            "mousedown",
            lambda e: (
                e.preventDefault()
                if closest(e.target, "[data-pantry-action]") is not None
                else None
            ),
        )

        def _on_results_click(event: Any) -> None:
            action_el = closest(event.target, "[data-pantry-action]")
            if action_el is None:
                return
            action = str(action_el.dataset.pantryAction or "")
            if action == "create":
                query = str(getattr(action_el.dataset, "pantryQuery", "") or inp.value)
                new_id = self._add_free_ingredient_from_query(query)
                inp.value = ""
                self._update_pantry_clear_button()
                self._close_pantry_results()
                if new_id:
                    self._focus_ingredient_field(new_id)
                else:
                    self._focus_pantry_search_without_opening()
            elif action == "select":
                self._select_pantry_result(int(action_el.dataset.pantryIndex))

        self._events.add(results, "click", _on_results_click)
        self._events.add(
            js.document,
            "pointerdown",
            lambda e: (
                None if picker.contains(e.target) else self._close_pantry_results()
            ),
        )

    def _find_ingredient_by_id(self, ing_id: str) -> Ingredient | None:
        return next(
            (i for i in self._state["ingredients"] if i["id"] == ing_id),
            None,
        )

    def _bind_ingredients_delegation(self, container: Any) -> None:
        if container is None:
            return

        def _on_input(event: Any) -> None:
            el = closest(event.target, "[data-field]")
            row = closest(event.target, "[data-id]")
            if el is None or row is None:
                return
            ing = self._find_ingredient_by_id(str(row.dataset.id))
            if ing is None:
                return
            field = str(el.dataset.field or "")
            is_num = field in INGREDIENT_FIELD_DECIMALS
            val = parse_locale_float(el.value) if is_num else str(el.value)
            cast(dict[str, Any], ing)[field] = (
                normalize_unit(val) if field == "unit" else val
            )

            for partner_row in qsa(f'[data-id="{ing["id"]}"]'):
                partner_input = qs(f'[data-field="{field}"]', partner_row)
                if partner_input is not None and partner_input != el:
                    partner_input.value = el.value

            updated = compute_ingredient_metrics(dict(ing))
            for view_row in qsa(f'[data-id="{ing["id"]}"]'):
                qs(
                    '[data-cell="netQty"]', view_row
                ).textContent = f"{format_number(updated['netQty'], 3)} {ing['unit']}"
                qs(
                    '[data-cell="effectiveUnitPrice"]', view_row
                ).textContent = self._format_curr(updated["effectiveUnitPrice"])
                qs('[data-cell="totalCost"]', view_row).textContent = self._format_curr(
                    updated["totalCost"]
                )

            self._recalculate_and_sync()

        def _on_change_or_focusout(event: Any) -> None:
            el = closest(event.target, "[data-field]")
            row = closest(event.target, "[data-id]")
            if el is None or row is None:
                return
            ing = self._find_ingredient_by_id(str(row.dataset.id))
            if ing is None:
                return
            field = str(el.dataset.field or "")

            if field in INGREDIENT_FIELD_DECIMALS:
                formatted = format_number(
                    parse_locale_float(el.value), INGREDIENT_FIELD_DECIMALS[field]
                )
                cast(dict[str, Any], ing)[field] = parse_locale_float(formatted)
                for view_row in qsa(f'[data-id="{ing["id"]}"]'):
                    partner_input = qs(f'[data-field="{field}"]', view_row)
                    if partner_input is not None:
                        partner_input.value = formatted
                self._recalculate_and_sync(immediate=True)
            elif field == "name":
                formatted = format_title_case(str(el.value))
                ing["name"] = formatted
                for view_row in qsa(f'[data-id="{ing["id"]}"]'):
                    partner_input = qs('[data-field="name"]', view_row)
                    if partner_input is not None:
                        partner_input.value = formatted
                self._update_ingredient_pantry_badges(ing)
                self._recalculate_and_sync(immediate=True)
            elif field == "unit" and event.type == "change":
                self._render_ingredients_table()
                self._recalculate_and_sync(immediate=True)

        def _on_click(event: Any) -> None:
            btn = closest(event.target, "button[data-action]")
            row = closest(event.target, "[data-id]")
            if btn is None or row is None:
                return
            ing = self._find_ingredient_by_id(str(row.dataset.id))
            if ing is None:
                return
            action = str(btn.dataset.action or "")

            if action == "remove":
                if len(self._state["ingredients"]) <= 1:
                    self._show_toast(
                        "El escandallo debe tener al menos una línea de ingrediente.",
                        "warning",
                    )
                    return
                self._state["ingredients"] = [
                    item
                    for item in self._state["ingredients"]
                    if item["id"] != ing["id"]
                ]
                self._render_ingredients_table()
                self._recalculate_and_sync(immediate=True)
            elif action == "save-to-pantry":
                if not str(ing.get("name") or "").strip():
                    return
                saved = self._store.upsert_pantry_item(
                    {
                        "categoria": "Sin Clasificar",
                        "name": ing["name"],
                        "unit": ing["unit"],
                        "grossQty": ing["grossQty"] if ing["grossQty"] > 0 else 0.1,
                        "wastePct": ing["wastePct"],
                        "unitPrice": ing["unitPrice"],
                    }
                )
                if saved is not None:
                    ing["pantryItemId"] = saved["id"]
                    self._render_ingredients_table()
                    self._recalculate_and_sync(immediate=True)
                    self._show_toast(f"«{saved['name']}» guardado en la Despensa.")
            elif action == "sync-pantry":
                updated = apply_pantry_updates_to_recipe(
                    dict(self._state),
                    [dict(p) for p in self._store.get_pantry()],
                    [ing["id"]],
                )
                self._state = cast(Recipe, updated)
                self._render_ingredients_table()
                self._recalculate_and_sync(immediate=True)
                self._show_toast(f"«{ing['name']}» actualizado desde la Despensa.")

        self._events.add(container, "input", _on_input)
        self._events.add(container, "change", _on_change_or_focusout)
        self._events.add(container, "focusout", _on_change_or_focusout)
        self._events.add(container, "click", _on_click)

    def mount(self) -> None:
        if self._is_mounted:
            return
        self._is_mounted = True

        self._state = self._store.get_active_recipe()
        self._cached_pantry = self._store.get_pantry()

        self._populate_form_inputs()
        self._bind_pantry_picker_events()
        self._render_team_datalist()

        self._bind_ingredients_delegation(by_id("ingredientsTableBody"))
        self._bind_ingredients_delegation(by_id("ingredientsMobileList"))

        def _on_allergen_change(event: Any) -> None:
            chk = closest(event.target, 'input[type="checkbox"][data-allergen]')
            if chk is None:
                return
            allergen_id = str(chk.dataset.allergen or "")
            if chk.checked:
                if allergen_id not in self._state["allergens"]:
                    self._state["allergens"].append(allergen_id)
            else:
                self._state["allergens"] = [
                    item for item in self._state["allergens"] if item != allergen_id
                ]
            self._render_allergens()
            self._recalculate_and_sync()

        self._events.add(by_id("allergensContainer"), "change", _on_allergen_change)

        def _on_recipe_select_change(event: Any) -> None:
            nxt = self._store.set_active_recipe(str(event.target.value))
            if nxt is not None:
                self._state = nxt
                self._populate_form_inputs()

        self._events.add(
            by_id("recipeLibrarySelect"), "change", _on_recipe_select_change
        )

        def _on_new_recipe(_e: Any) -> None:
            self._state = self._store.create_recipe()
            self._populate_form_inputs()
            name_el = by_id("recipeName")
            if name_el is not None:
                name_el.focus()
            self._show_toast("Nuevo escandallo creado en la biblioteca.")

        def _on_duplicate_recipe(_e: Any) -> None:
            if not self._state.get("id"):
                return
            copied = self._store.duplicate_recipe(self._state["id"])
            if copied is not None:
                self._state = copied
                self._populate_form_inputs()
                self._show_toast(f"Ficha duplicada: «{copied['recipeName']}».")

        def _on_delete_recipe(_e: Any) -> None:
            if not self._state.get("id"):
                return
            if len(self._store.list_recipes()) <= 1:
                self._show_toast(
                    "Debe existir al menos un escandallo en la biblioteca.",
                    "warning",
                )
                return
            title = self._state.get("recipeName") or "este escandallo"
            rec_id = self._state["id"]

            def _do_delete() -> None:
                nxt = self._store.delete_recipe(rec_id)
                if nxt is not None:
                    self._state = nxt
                self._populate_form_inputs()
                self._show_toast(f"Escandallo «{title}» eliminado.")

            self._ui.ask_confirm(
                title="¿Eliminar escandallo?",
                message=f"Se eliminará «{title}» de la biblioteca local del dispositivo.",
                confirm_label="Sí, eliminar",
                danger=True,
                on_confirm=_do_delete,
            )

        def _on_sync_all_pantry(_e: Any) -> None:
            updated = apply_pantry_updates_to_recipe(
                dict(self._state), [dict(p) for p in self._store.get_pantry()]
            )
            self._state = cast(Recipe, updated)
            self._render_ingredients_table()
            self._recalculate_and_sync(immediate=True)
            self._show_toast("Precios y mermas actualizados desde la Despensa.")

        self._events.add(by_id("btnNewRecipe"), "click", _on_new_recipe)
        self._events.add(by_id("btnDuplicateRecipe"), "click", _on_duplicate_recipe)
        self._events.add(by_id("btnDeleteRecipe"), "click", _on_delete_recipe)
        self._events.add(by_id("btnSyncAllPantry"), "click", _on_sync_all_pantry)

        text_inputs = (
            "recipeName",
            "recipeCode",
            "recipeCategory",
            "recipeChef",
            "recipeTags",
            "currencySymbol",
            "recipeSteps",
            "recipePlating",
            "recipeConservation",
        )
        for field_id in text_inputs:

            def _make_text_handler(fid: str) -> Any:
                def _handler(event: Any) -> None:
                    cast(dict[str, Any], self._state)[fid] = str(event.target.value)
                    if fid == "currencySymbol":
                        self._render_ingredients_table()
                        self._refresh_pantry_results()
                    self._recalculate_and_sync()

                return _handler

            self._events.add(by_id(field_id), "input", _make_text_handler(field_id))

        recipe_name_input = by_id("recipeName")
        if recipe_name_input is not None:

            def _format_recipe_name(event: Any) -> None:
                formatted = format_title_case(str(event.target.value))
                event.target.value = formatted
                self._state["recipeName"] = formatted
                self._recalculate_and_sync(immediate=True)

            self._events.add(recipe_name_input, "blur", _format_recipe_name)
            self._events.add(recipe_name_input, "change", _format_recipe_name)

        for int_id in ("recipeTime", "recipePortions", "taxRate"):

            def _make_int_handler(fid: str) -> Any:
                def _handler(event: Any) -> None:
                    cast(dict[str, Any], self._state)[fid] = parse_locale_float(
                        event.target.value
                    )
                    self._recalculate_and_sync()

                return _handler

            self._events.add(by_id(int_id), "input", _make_int_handler(int_id))

        for dec_id, decimals in (("targetFoodCost", 1), ("realMenuPrice", 2)):
            inp = by_id(dec_id)
            if inp is None:
                continue

            def _make_dec_input(fid: str) -> Any:
                def _handler(event: Any) -> None:
                    cast(dict[str, Any], self._state)[fid] = parse_locale_float(
                        event.target.value
                    )
                    self._recalculate_and_sync()

                return _handler

            def _make_dec_format(fid: str, decs: int) -> Any:
                def _handler(event: Any) -> None:
                    formatted = format_number(
                        parse_locale_float(event.target.value), decs
                    )
                    event.target.value = formatted
                    cast(dict[str, Any], self._state)[fid] = parse_locale_float(
                        formatted
                    )
                    self._recalculate_and_sync(immediate=True)

                return _handler

            self._events.add(inp, "input", _make_dec_input(dec_id))
            self._events.add(inp, "blur", _make_dec_format(dec_id, decimals))
            self._events.add(inp, "change", _make_dec_format(dec_id, decimals))

        for opt_id in ("optIncludeYaml", "optIncludeCallouts", "optWikiLinks"):

            def _make_opt_handler(fid: str) -> Any:
                def _handler(event: Any) -> None:
                    cast(dict[str, Any], self._state)[fid] = bool(event.target.checked)
                    self._recalculate_and_sync(immediate=True)

                return _handler

            self._events.add(by_id(opt_id), "change", _make_opt_handler(opt_id))

        def _add_empty_ingredient(_e: Any) -> None:
            new_ing: Ingredient = {
                "id": generate_id(),
                "pantryItemId": None,
                "name": "",
                "grossQty": 0.100,
                "unit": "kg",
                "wastePct": 0.0,
                "unitPrice": 0.0,
            }
            self._state["ingredients"].append(new_ing)
            self._render_ingredients_table()
            self._recalculate_and_sync(immediate=True)
            self._focus_ingredient_field(new_ing["id"], "name")

        self._events.add(by_id("btnAddIngredient"), "click", _add_empty_ingredient)
        self._events.add(by_id("btnMobileAddIng"), "click", _add_empty_ingredient)

        def _on_load_demo(_e: Any) -> None:
            self._state = self._store.create_recipe(dict(get_demo_state()))
            self._populate_form_inputs()
            self._show_toast("Receta de demostración profesional cargada.")

        def _on_clear_all(_e: Any) -> None:
            def _do_clear() -> None:
                self._state = {
                    **self._state,
                    "recipeName": "",
                    "recipeCode": "ESC-001",
                    "recipeCategory": "Plato Principal - Carnes",
                    "recipeChef": "",
                    "recipeTime": 30,
                    "recipeTags": "escandallo, cocina",
                    "recipePortions": 4,
                    "targetFoodCost": 30,
                    "taxRate": 10,
                    "realMenuPrice": 0,
                    "currencySymbol": "€",
                    "optIncludeYaml": True,
                    "optIncludeCallouts": True,
                    "optWikiLinks": True,
                    "allergens": [],
                    "ingredients": [
                        {
                            "id": generate_id(),
                            "pantryItemId": None,
                            "name": "",
                            "grossQty": 1.0,
                            "unit": "kg",
                            "wastePct": 0.0,
                            "unitPrice": 0.0,
                        }
                    ],
                    "recipeSteps": "",
                    "recipePlating": "",
                    "recipeConservation": "",
                }
                self._populate_form_inputs()
                self._show_toast("Formulario reiniciado para nuevo escandallo.")

            self._ui.ask_confirm(
                title="¿Reiniciar escandallo actual?",
                message="Se vaciarán todos los ingredientes y notas de esta ficha para empezar desde cero.",
                confirm_label="Sí, vaciar ficha",
                danger=True,
                on_confirm=_do_clear,
            )

        self._events.add(by_id("btnLoadDemo"), "click", _on_load_demo)
        self._events.add(by_id("btnClearAll"), "click", _on_clear_all)

        for btn_id in ("btnImportMdHeader", "btnImportMdToolbar", "btnMobileImportMd"):
            self._events.add(by_id(btn_id), "click", self._load_markdown_file)
        for btn_id in ("btnDownloadMd", "btnDownloadMdToolbar", "btnMobileDownloadMd"):
            self._events.add(by_id(btn_id), "click", self._download_markdown_file)
        for btn_id in ("btnCopyMdHeader", "btnCopyMdToolbar", "btnMobileCopyMd"):
            self._events.add(by_id(btn_id), "click", self._copy_markdown_to_clipboard)

        file_import_input = by_id("fileImportInput")

        async def _on_md_file_input(event: Any) -> None:
            file_obj = first_file(event.target.files)
            event.target.value = ""
            if file_obj is None:
                return
            try:
                content = str(await file_obj.text())
                self._apply_parsed_markdown(content, str(file_obj.name))
            except Exception:  # noqa: BLE001
                self._show_toast("Error al leer el archivo seleccionado.", "warning")

        self._events.add(file_import_input, "change", _on_md_file_input)

        def _on_pantry_update(next_pantry: list[PantryItem], _domain: str) -> None:
            self._cached_pantry = next_pantry
            self._refresh_pantry_results()
            self._render_ingredients_table()
            self._render_recipe_library()

        def _on_recipes_update(_payload: Any, _domain: str) -> None:
            if self._is_saving_own_recipe:
                return
            self._state = self._store.get_active_recipe()
            self._populate_form_inputs()

        def _on_schedules_update(_payload: Any, _domain: str) -> None:
            self._render_team_datalist()

        self._store.subscribe("pantry", _on_pantry_update)
        self._store.subscribe("recipes", _on_recipes_update)
        self._store.subscribe("schedules", _on_schedules_update)

        async def _on_keydown(event: Any) -> None:
            if self._ui.get_active_view() != "escandallos":
                return
            if (event.metaKey or event.ctrlKey) and str(event.key).lower() == "s":
                event.preventDefault()
                await self._download_markdown_file()

        self._events.add(js.document, "keydown", _on_keydown)

    def on_activate(self) -> None:
        self._cached_pantry = self._store.get_pantry()
        self._render_ingredients_table()
        self._render_recipe_library()
        self._render_team_datalist()
        self._refresh_pantry_results()

    def on_deactivate(self) -> None:
        self._close_pantry_results()
        if self._debouncer.is_pending:
            self._debouncer.flush()
