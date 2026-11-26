"""Pure recipe costing, Obsidian Markdown generation/parsing, and pantry search."""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import date
from typing import Any

from .models import EnrichedIngredient, Ingredient, PantryItem, Recipe, RecipeTotals
from .utils import (
    compact_number_str,
    es_sort_key,
    escape_md_cell,
    escape_yaml,
    fold_text,
    format_currency,
    format_number,
    format_title_case,
    generate_id,
    normalize_unit,
    parse_locale_float,
    round_to,
)

EU_ALLERGENS: tuple[dict[str, str], ...] = (
    {"id": "gluten", "name": "Gluten", "icon": "🌾"},
    {"id": "crustaceos", "name": "Crustáceos", "icon": "🦀"},
    {"id": "huevos", "name": "Huevos", "icon": "🥚"},
    {"id": "pescado", "name": "Pescado", "icon": "🐟"},
    {"id": "cacahuetes", "name": "Cacahuetes", "icon": "🥜"},
    {"id": "soja", "name": "Soja", "icon": "🫘"},
    {"id": "lacteos", "name": "Lácteos", "icon": "🥛"},
    {"id": "frutos_cascara", "name": "Frutos cáscara", "icon": "🌰"},
    {"id": "apio", "name": "Apio", "icon": "🥬"},
    {"id": "mostaza", "name": "Mostaza", "icon": "🌭"},
    {"id": "sesamo", "name": "Sésamo", "icon": "🥯"},
    {"id": "sulfitos", "name": "Sulfitos", "icon": "🍷"},
    {"id": "altramuces", "name": "Altramuces", "icon": "🌼"},
    {"id": "moluscos", "name": "Moluscos", "icon": "🦪"},
)

STORAGE_KEY = "escandallo_pro_obsidian_v1"

INGREDIENT_FIELD_DECIMALS: dict[str, int] = {
    "grossQty": 3,
    "wastePct": 1,
    "unitPrice": 4,
}


def get_demo_state() -> Recipe:
    """Return the built-in professional demo recipe."""
    ingredients: list[Ingredient] = [
        {
            "id": generate_id(),
            "pantryItemId": None,
            "name": format_title_case("Carrillera de Cerdo Ibérico limpia"),
            "grossQty": 2.500,
            "unit": "kg",
            "wastePct": 12,
            "unitPrice": 16.80,
        },
        {
            "id": generate_id(),
            "pantryItemId": None,
            "name": format_title_case("Cebolla Morada"),
            "grossQty": 0.800,
            "unit": "kg",
            "wastePct": 15,
            "unitPrice": 1.50,
        },
        {
            "id": generate_id(),
            "pantryItemId": None,
            "name": format_title_case("Zanahoria y Apio (Mirepoix)"),
            "grossQty": 0.600,
            "unit": "kg",
            "wastePct": 18,
            "unitPrice": 1.75,
        },
        {
            "id": generate_id(),
            "pantryItemId": None,
            "name": format_title_case("Vino Oporto Ruby"),
            "grossQty": 0.750,
            "unit": "L",
            "wastePct": 0,
            "unitPrice": 9.40,
        },
        {
            "id": generate_id(),
            "pantryItemId": None,
            "name": format_title_case("Fondo Oscuro de Ternera reducido"),
            "grossQty": 1.200,
            "unit": "L",
            "wastePct": 0,
            "unitPrice": 6.20,
        },
        {
            "id": generate_id(),
            "pantryItemId": None,
            "name": format_title_case("Patata Kennebec (para Parmentier)"),
            "grossQty": 1.800,
            "unit": "kg",
            "wastePct": 20,
            "unitPrice": 1.35,
        },
        {
            "id": generate_id(),
            "pantryItemId": None,
            "name": format_title_case("Mantequilla Extra 82% M.G."),
            "grossQty": 0.350,
            "unit": "kg",
            "wastePct": 0,
            "unitPrice": 11.20,
        },
        {
            "id": generate_id(),
            "pantryItemId": None,
            "name": format_title_case("Pasta de Trufa Negra (Tuber melanosporum)"),
            "grossQty": 0.045,
            "unit": "kg",
            "wastePct": 0,
            "unitPrice": 85.00,
        },
        {
            "id": generate_id(),
            "pantryItemId": None,
            "name": format_title_case("Aceite de Oliva Virgen Extra y Sal en escamas"),
            "grossQty": 0.120,
            "unit": "L",
            "wastePct": 0,
            "unitPrice": 9.10,
        },
    ]

    return {
        "id": generate_id(),
        "updatedAt": "",
        "recipeName": format_title_case(
            "Carrillera Ibérica Glaseada al Oporto con Parmentier Trufado"
        ),
        "recipeCode": "ESC-CAR-014",
        "recipeCategory": "Plato Principal - Carnes",
        "recipeChef": "Partida de Carnes",
        "recipeTime": 150,
        "recipeTags": "escandallo, carnes, iberico, carta-principal, produccion",
        "recipePortions": 10,
        "targetFoodCost": 26,
        "taxRate": 10,
        "realMenuPrice": 24.50,
        "currencySymbol": "€",
        "optIncludeYaml": True,
        "optIncludeCallouts": True,
        "optWikiLinks": True,
        "allergens": ["lacteos", "apio", "sulfitos"],
        "ingredients": ingredients,
        "recipeSteps": (
            "1. Limpiar las carrilleras retirando el exceso de grasa exterior y la aponeurosis superficial (aprox. 12% de merma).\n"
            "2. Salpimentar y marcar a fuego vivo en rondeau con AOVE hasta lograr una reacción de Maillard uniforme. Retirar y reservar.\n"
            "3. En la misma grasa, pochar la bresa de verduras (cebolla, zanahoria y apio en mirepoix) durante 25 minutos.\n"
            "4. Desglasar con el vino de Oporto y reducir a seco hasta un tercio de su volumen.\n"
            "5. Reincorporar las carrilleras, mojar con el fondo oscuro y estofar a fuego suave (o en horno mixto a 145°C tapado) durante 2 horas hasta que estén tiernas.\n"
            "6. Colar la salsa por chino fino, desgrasar y reducir hasta textura napante.\n"
            "7. Cocer la patata con piel en agua salada, pelar en caliente, pasar por pasapurés y emulsionar con la mantequilla fría en dados y la pasta de trufa."
        ),
        "recipePlating": (
            "En plato hondo de gres oscuro caliente, trazar una lágrima generosa de parmentier trufado (140 g/ración). Disponer 2 piezas y media de carrillera glaseada encima (aprox. 180 g netos en crudo) y salsear con el jugo de Oporto brillante. Decorar con brotes de mostaza frisée."
        ),
        "recipeConservation": (
            "Enfriamiento rápido en abatidor de temperatura a +3°C en menos de 90 min. Envasar las carrilleras con su salsa en bolsas de vacío de 5 raciones. Conservación en cámara a 2°C durante 14 días."
        ),
    }


def format_unit_price(num: object, symbol: str = "€") -> str:
    """Format unit price with 4 decimals and currency symbol."""
    return f"{format_number(num, INGREDIENT_FIELD_DECIMALS['unitPrice'])} {symbol}"


def compute_ingredient_metrics(ing: dict[str, Any]) -> dict[str, Any]:
    """Compute net quantity, cost, effective unit price, and net grams for an ingredient."""
    gross = max(0.0, parse_locale_float(ing.get("grossQty")))
    waste = min(99.9, max(0.0, parse_locale_float(ing.get("wastePct"))))
    price = max(0.0, parse_locale_float(ing.get("unitPrice")))
    yield_factor = (100.0 - waste) / 100.0

    net_qty = gross * yield_factor
    total_cost = gross * price
    effective_unit_price = price / yield_factor if yield_factor > 0 else price

    unit = ing.get("unit")
    net_grams = 0.0
    has_ponderable_weight = False
    if unit in ("kg", "L"):
        net_grams = net_qty * 1000.0
        has_ponderable_weight = True
    elif unit in ("g", "ml"):
        net_grams = net_qty
        has_ponderable_weight = True

    return {
        "gross": gross,
        "waste": waste,
        "price": price,
        "netQty": net_qty,
        "totalCost": total_cost,
        "effectiveUnitPrice": effective_unit_price,
        "netGrams": net_grams,
        "hasPonderableWeight": has_ponderable_weight,
    }


def compute_recipe_totals(target_state: Mapping[str, Any]) -> RecipeTotals:
    """Compute recipe financial totals and KPIs."""
    total_cost = 0.0
    total_net_grams = 0.0
    ponderable_count = 0

    enriched_ingredients: list[EnrichedIngredient] = []
    for ing in target_state.get("ingredients") or []:
        metrics = compute_ingredient_metrics(ing)
        total_cost += metrics["totalCost"]
        total_net_grams += metrics["netGrams"]
        if metrics["hasPonderableWeight"]:
            ponderable_count += 1
        enriched_ingredients.append({**ing, **metrics})  # type: ignore[arg-type]

    portions = max(1.0, parse_locale_float(target_state.get("recipePortions")) or 1.0)
    target_fc = min(
        99.0,
        max(1.0, parse_locale_float(target_state.get("targetFoodCost")) or 30.0),
    )
    tax_pct = max(0.0, parse_locale_float(target_state.get("taxRate")) or 0.0)
    real_gross_price = max(
        0.0, parse_locale_float(target_state.get("realMenuPrice")) or 0.0
    )

    cost_per_portion = total_cost / portions
    suggested_net_price = cost_per_portion / (target_fc / 100.0)
    suggested_gross_price = suggested_net_price * (1.0 + tax_pct / 100.0)

    real_net_price = real_gross_price / (1.0 + tax_pct / 100.0)
    real_food_cost_pct = (
        (cost_per_portion / real_net_price) * 100.0 if real_net_price > 0 else 0.0
    )
    gross_margin_per_portion = real_net_price - cost_per_portion
    total_batch_margin = gross_margin_per_portion * portions

    return {
        "enrichedIngredients": enriched_ingredients,
        "totalCost": total_cost,
        "totalNetGrams": total_net_grams,
        "ponderableCount": ponderable_count,
        "portions": portions,
        "targetFc": target_fc,
        "taxPct": tax_pct,
        "realGrossPrice": real_gross_price,
        "costPerPortion": cost_per_portion,
        "suggestedNetPrice": suggested_net_price,
        "suggestedGrossPrice": suggested_gross_price,
        "realNetPrice": real_net_price,
        "realFoodCostPct": real_food_cost_pct,
        "grossMarginPerPortion": gross_margin_per_portion,
        "totalBatchMargin": total_batch_margin,
    }


def generate_obsidian_markdown(
    totals: RecipeTotals,
    target_state: Mapping[str, Any],
    *,
    today_iso: str | None = None,
) -> str:
    """Render a recipe and its computed totals as Obsidian-ready Markdown."""
    sym = str(target_state.get("currencySymbol") or "€")
    today = today_iso or date.today().isoformat()
    title = str(target_state.get("recipeName") or "Escandallo Sin Título").strip()
    code = str(target_state.get("recipeCode") or "S/C").strip()
    category = str(target_state.get("recipeCategory") or "General")
    chef = str(target_state.get("recipeChef") or "Cocina").strip()
    time_min = target_state.get("recipeTime") or 0

    raw_tags = str(target_state.get("recipeTags") or "escandallo, cocina")
    tags_list: list[str] = []
    for raw_tag in raw_tags.split(","):
        t = re.sub(r"\s+", "-", raw_tag.strip().lstrip("#")).lower()
        t = re.sub(r"[^a-z0-9_\-/]", "", t)
        if t:
            tags_list.append(t)
    if not tags_list:
        tags_list.append("escandallo")

    state_allergens = target_state.get("allergens") or []
    selected_allergens = [
        f"{a['icon']} {a['name']}" for a in EU_ALLERGENS if a["id"] in state_allergens
    ]

    portions_str = compact_number_str(totals["portions"])
    target_fc_str = compact_number_str(totals["targetFc"])
    tax_pct_str = compact_number_str(totals["taxPct"])

    md = ""

    if target_state.get("optIncludeYaml"):
        md += "---\n"
        md += f'title: "{escape_yaml(title)}"\n'
        md += f'codigo: "{escape_yaml(code)}"\n'
        md += "tipo: escandallo\n"
        md += f'categoria: "{escape_yaml(category)}"\n'
        md += f'responsable: "{escape_yaml(chef)}"\n'
        md += f"fecha: {today}\n"
        md += f"tiempo_min: {time_min}\n"
        md += f"raciones: {portions_str}\n"
        md += f"coste_total: {totals['totalCost']:.2f}\n"
        md += f"coste_racion: {totals['costPerPortion']:.2f}\n"
        md += f"food_cost_objetivo: {target_fc_str}\n"
        md += f"food_cost_real: {totals['realFoodCostPct']:.2f}\n"
        md += f"pvp_sugerido_iva: {totals['suggestedGrossPrice']:.2f}\n"
        md += f"pvp_carta_real: {totals['realGrossPrice']:.2f}\n"
        md += f"margen_bruto_racion: {totals['grossMarginPerPortion']:.2f}\n"
        md += "alergenos:\n"
        if selected_allergens:
            for a in EU_ALLERGENS:
                if a["id"] in state_allergens:
                    md += f'  - "{escape_yaml(a["name"])}"\n'
        else:
            md += '  - "Sin alérgenos declarados"\n'
        md += "tags:\n"
        for tag in tags_list:
            md += f"  - {tag}\n"
        md += "---\n\n"

    md += f"# 🍽️ {title}\n\n"
    md += (
        f"**Código:** `{code}` | **Partida:** {category} | "
        f"**Responsable:** {chef} | **Tiempo:** {time_min} min\n\n"
    )

    enriched = totals["enrichedIngredients"]
    has_partial_weight = (
        totals["ponderableCount"] < len(enriched) and totals["ponderableCount"] > 0
    )
    weight_formatted = (
        "N/D"
        if totals["ponderableCount"] == 0
        else (
            f"{format_number(totals['totalNetGrams'] / 1000.0, 3)} kg"
            + (" *(estimación ponderable)*" if has_partial_weight else "")
        )
    )

    if target_state.get("optIncludeCallouts"):
        fc_callout = (
            "[!success]"
            if totals["realFoodCostPct"] <= totals["targetFc"]
            else "[!warning]"
        )
        md += f"> {fc_callout} Resumen Económico y Rentabilidad ({portions_str} raciones)\n"
        md += (
            f"> - **Coste Total Lote:** {format_currency(totals['totalCost'], sym)} "
            f"*(Peso neto est.: {weight_formatted})*\n"
        )
        md += f"> - **Coste por Ración:** **{format_currency(totals['costPerPortion'], sym)}**\n"
        md += (
            f"> - **PVP Sugerido (FC {target_fc_str}%):** "
            f"{format_currency(totals['suggestedNetPrice'], sym)} *(sin IVA)* | "
            f"**{format_currency(totals['suggestedGrossPrice'], sym)}** *(+{tax_pct_str}% IVA)*\n"
        )
        md += (
            f"> - **PVP Real en Carta:** **{format_currency(totals['realGrossPrice'], sym)}** "
            f"*(Neto: {format_currency(totals['realNetPrice'], sym)})*\n"
        )
        md += (
            f"> - **Food Cost Real:** **{format_number(totals['realFoodCostPct'], 1)}%** | "
            f"**Margen Bruto / Ración:** **{format_currency(totals['grossMarginPerPortion'], sym)}**\n\n"
        )
    else:
        md += f"## 📊 Resumen Económico ({portions_str} raciones)\n\n"
        md += f"- **Coste Total Receta:** {format_currency(totals['totalCost'], sym)}\n"
        md += f"- **Coste por Ración:** **{format_currency(totals['costPerPortion'], sym)}**\n"
        md += (
            f"- **PVP Sugerido (+{tax_pct_str}% IVA):** "
            f"{format_currency(totals['suggestedGrossPrice'], sym)}\n"
        )
        md += (
            f"- **PVP Carta Real:** {format_currency(totals['realGrossPrice'], sym)} "
            f"(Food Cost Real: **{format_number(totals['realFoodCostPct'], 1)}%**)\n"
        )
        md += (
            f"- **Margen Bruto por Ración:** "
            f"{format_currency(totals['grossMarginPerPortion'], sym)}\n\n"
        )

    md += "## 🧾 Escandallo de Ingredientes y Mermas\n\n"
    md += (
        "| # | Ingrediente | Cant. Bruta | Ud | Merma % | Cant. Neta | "
        "Precio/Ud | Coste Real/Ud | Coste Total | % Coste |\n"
    )
    md += "|---:|:---|---:|:---:|---:|---:|---:|---:|---:|---:|\n"

    use_wiki = bool(target_state.get("optWikiLinks"))
    for idx, ing in enumerate(enriched):
        raw_name = str(ing.get("name") or "Ingrediente sin nombre").strip()
        clean_wiki = re.sub(r"\s+", " ", re.sub(r"[\[\]|]", " ", raw_name)).strip()
        display_name = f"[[{clean_wiki}]]" if use_wiki else escape_md_cell(raw_name)
        weight_share = (
            (ing["totalCost"] / totals["totalCost"]) * 100.0
            if totals["totalCost"] > 0
            else 0.0
        )
        md += (
            f"| {idx + 1} | {display_name} | {format_number(ing['gross'], 3)} | "
            f"{escape_md_cell(ing['unit'])} | {format_number(ing['waste'], 1)}% | "
            f"{format_number(ing['netQty'], 3)} | {format_unit_price(ing['price'], sym)} | "
            f"{format_currency(ing['effectiveUnitPrice'], sym)} | "
            f"**{format_currency(ing['totalCost'], sym)}** | "
            f"{format_number(weight_share, 1)}% |\n"
        )

    md += (
        f"| | **TOTALES** | | | | **{weight_formatted}** | | | "
        f"**{format_currency(totals['totalCost'], sym)}** | **100%** |\n\n"
    )

    if target_state.get("optIncludeCallouts"):
        md += "> [!danger] Alérgenos Presentes (Reglamento UE 1169/2011)\n"
        allergen_line = (
            " · ".join(selected_allergens)
            if selected_allergens
            else "✅ Sin alérgenos de declaración obligatoria en esta fórmula."
        )
        md += f"> {allergen_line}\n\n"
    else:
        md += "## ⚠️ Alérgenos\n"
        allergen_line = (
            ", ".join(selected_allergens)
            if selected_allergens
            else "Sin alérgenos declarados."
        )
        md += f"{allergen_line}\n\n"

    md += "## 👨‍🍳 Procedimiento de Elaboración (Mise en Place)\n\n"
    steps = str(
        target_state.get("recipeSteps") or "Sin instrucciones especificadas."
    ).strip()
    md += f"{steps}\n\n"

    md += "## 🎨 Acabado y Pase (Emplatado)\n\n"
    plating = str(
        target_state.get("recipePlating") or "Sin notas de emplatado."
    ).strip()
    md += f"{plating}\n\n"

    conservation = str(target_state.get("recipeConservation") or "").strip()
    if conservation:
        if target_state.get("optIncludeCallouts"):
            md += "> [!info] Conservación, Vacío y Control APPCC\n"
            for line in conservation.split("\n"):
                md += f"> {line}\n"
            md += "\n"
        else:
            md += f"## ❄️ Conservación y APPCC\n\n{conservation}\n\n"

    return md


def parse_markdown_escandallo(content: Any) -> dict[str, Any] | None:
    """Parse an exported Obsidian Markdown file back into a recipe dictionary."""
    if not content or not isinstance(content, str):
        return None

    body = content
    fm_match = re.match(r"^---\r?\n([\s\S]*?)\r?\n---\r?\n?", content)
    has_yaml = fm_match is not None
    yaml_data: dict[str, Any] = {}

    if fm_match:
        frontmatter = fm_match.group(1)
        body = content[len(fm_match.group(0)) :]
        current_key: str | None = None

        for line in re.split(r"\r?\n", frontmatter):
            list_match = re.match(r"^\s*-\s+(.*)$", line)
            if list_match and current_key:
                val = list_match.group(1).strip()
                if (val.startswith('"') and val.endswith('"')) or (
                    val.startswith("'") and val.endswith("'")
                ):
                    val = val[1:-1]
                if not isinstance(yaml_data.get(current_key), list):
                    yaml_data[current_key] = []
                yaml_data[current_key].append(val)
                continue

            kv_match = re.match(r"^([a-z0-9_]+)\s*:\s*(.*)$", line, re.IGNORECASE)
            if kv_match:
                current_key = kv_match.group(1).strip()
                val = kv_match.group(2).strip()
                if val == "":
                    yaml_data[current_key] = []
                else:
                    if (val.startswith('"') and val.endswith('"')) or (
                        val.startswith("'") and val.endswith("'")
                    ):
                        val = val[1:-1]
                    yaml_data[current_key] = val

    recipe_name = yaml_data.get("title")
    if not recipe_name:
        title_match = re.search(r"^#\s*(?:🍽️\s*)?(.*?)$", body, re.MULTILINE)
        if title_match:
            recipe_name = title_match.group(1).strip()

    recipe_code = yaml_data.get("codigo")
    recipe_category = yaml_data.get("categoria")
    recipe_chef = yaml_data.get("responsable")
    recipe_time: int | None = (
        int(float(yaml_data["tiempo_min"])) if "tiempo_min" in yaml_data else None
    )

    code_match = re.search(r"\*\*Código:\*\*\s*`?([^`|\n]+)`?", body, re.IGNORECASE)
    if not recipe_code and code_match:
        recipe_code = code_match.group(1).strip()

    cat_match = re.search(r"\*\*Partida:\*\*\s*([^|\n]+)", body, re.IGNORECASE)
    if not recipe_category and cat_match:
        recipe_category = cat_match.group(1).strip()

    chef_match = re.search(r"\*\*Responsable:\*\*\s*([^|\n]+)", body, re.IGNORECASE)
    if not recipe_chef and chef_match:
        recipe_chef = chef_match.group(1).strip()

    time_match = re.search(r"\*\*Tiempo:\*\*\s*(\d+)", body, re.IGNORECASE)
    if recipe_time is None and time_match:
        recipe_time = int(time_match.group(1))

    recipe_portions: int | None = (
        int(float(yaml_data["raciones"])) if "raciones" in yaml_data else None
    )
    if recipe_portions is None:
        portions_match = re.search(
            r"Resumen Económico.*?\((\d+)\s*raciones\)", body, re.IGNORECASE
        )
        if portions_match:
            recipe_portions = int(portions_match.group(1))

    target_food_cost: float | None = (
        parse_locale_float(yaml_data["food_cost_objetivo"])
        if "food_cost_objetivo" in yaml_data
        else None
    )
    if target_food_cost is None:
        fc_match = re.search(
            r"(?:Food Cost|FC)\s*(\d+(?:[.,]\d+)?)\s*%", body, re.IGNORECASE
        )
        if fc_match:
            target_food_cost = parse_locale_float(fc_match.group(1))

    tax_rate: float | None = None
    tax_match = re.search(r"\+(\d+(?:[.,]\d+)?)\s*%\s*IVA", body, re.IGNORECASE)
    if tax_match:
        tax_rate = parse_locale_float(tax_match.group(1))

    real_menu_price: float | None = (
        parse_locale_float(yaml_data["pvp_carta_real"])
        if "pvp_carta_real" in yaml_data
        else None
    )
    if real_menu_price is None:
        rmp_match = re.search(
            r"PVP (?:Real en Carta|Carta Real|Carta):.*?\*?([0-9.,]+)",
            body,
            re.IGNORECASE,
        )
        if rmp_match:
            real_menu_price = parse_locale_float(rmp_match.group(1))

    recipe_tags: str | None = None
    if isinstance(yaml_data.get("tags"), list) and len(yaml_data["tags"]) > 0:
        recipe_tags = ", ".join(yaml_data["tags"])

    ingredients: list[Ingredient] = []
    lines = re.split(r"\r?\n", body)
    in_table = False
    detected_currency: str | None = None
    has_wiki_links = False

    for raw_line in lines:
        line = raw_line.strip()
        if not line.startswith("|"):
            if in_table and len(ingredients) > 0:
                in_table = False
            continue

        raw_cells = [c.strip() for c in line.split("|")]
        row = raw_cells[1:-1] if len(raw_cells) >= 2 else []
        if len(row) < 8:
            continue

        if "---" in row[0] or "ingrediente" in row[1].lower():
            in_table = True
            continue

        if any("TOTAL" in cell.upper() for cell in row):
            continue

        in_table = True

        raw_name = row[1] or ""
        if "[[" in raw_name:
            has_wiki_links = True
            raw_name = re.sub(r"\[\[(.*?)\]\]", r"\1", raw_name)
        name = format_title_case(raw_name.replace("**", "").strip())
        gross_qty = parse_locale_float(row[2])
        raw_unit = re.sub(r"[`*]", "", row[3] or "kg").strip()
        unit = normalize_unit(raw_unit)
        waste_pct = parse_locale_float(row[4])

        price_cell = row[6] or ""
        curr_match = re.search(r"([€$£¥])|([A-Z]{3})", price_cell)
        if curr_match and not detected_currency:
            detected_currency = curr_match.group(0)
        unit_price = parse_locale_float(price_cell)

        if name or gross_qty > 0 or unit_price > 0:
            ingredients.append(
                {
                    "id": generate_id(),
                    "pantryItemId": None,
                    "name": name,
                    "grossQty": gross_qty or 0.1,
                    "unit": unit,
                    "wastePct": waste_pct or 0.0,
                    "unitPrice": round_to(
                        unit_price or 0.0, INGREDIENT_FIELD_DECIMALS["unitPrice"]
                    ),
                }
            )

    allergen_section_match = re.search(
        r"(?:Alérgenos(?: Presentes)?)[^\n]*\n([\s\S]*?)(?=\n(?:##?|> \[!|\s*$))",
        body,
        re.IGNORECASE,
    )
    raw_allergen_data = yaml_data.get("alergenos") or (
        allergen_section_match.group(1) if allergen_section_match else ""
    )
    allergen_ids: list[str] = []
    allergen_str = (
        " ".join(raw_allergen_data)
        if isinstance(raw_allergen_data, list)
        else str(raw_allergen_data)
    ).lower()

    if "sin alérgenos" not in allergen_str and "sin alergenos" not in allergen_str:
        for allergen in EU_ALLERGENS:
            clean_name = fold_text(allergen["name"])
            if (
                allergen["icon"] in allergen_str
                or clean_name in allergen_str
                or allergen["name"].lower() in allergen_str
            ):
                allergen_ids.append(allergen["id"])

    def extract_section(header_pattern: str) -> str:
        header_re = re.compile(header_pattern, re.IGNORECASE)
        capturing = False
        collected: list[str] = []
        for line in lines:
            if not capturing:
                if header_re.search(line):
                    capturing = True
            else:
                if re.match(r"^##?\s+", line) or re.match(r"^>\s*\[!", line):
                    break
                collected.append(line)
        return "\n".join(collected).strip()

    recipe_steps = extract_section(r"##.*Procedimiento")
    if "Sin instrucciones especificadas." in recipe_steps:
        recipe_steps = ""

    recipe_plating = extract_section(r"##.*(?:Acabado|Emplatado)")
    if "Sin notas de emplatado." in recipe_plating:
        recipe_plating = ""

    cons_callout_match = re.search(
        r">\s*\[!info\]\s*Conservación[^\n]*\n([\s\S]*?)(?=\n(?:##?|> \[!|\s*$))",
        body,
        re.IGNORECASE,
    )
    if cons_callout_match:
        recipe_conservation = "\n".join(
            re.sub(r"^>\s?", "", ln)
            for ln in re.split(r"\r?\n", cons_callout_match.group(1))
        ).strip()
    else:
        recipe_conservation = extract_section(r"##.*Conservación")

    has_callouts = bool(re.search(r">\s*\[!", body))

    return {
        "recipeName": format_title_case(recipe_name or ""),
        "recipeCode": recipe_code or "ESC-001",
        "recipeCategory": recipe_category or "Plato Principal - Carnes",
        "recipeChef": recipe_chef or "",
        "recipeTime": recipe_time if recipe_time is not None else 30,
        "recipePortions": recipe_portions if recipe_portions is not None else 4,
        "targetFoodCost": target_food_cost if target_food_cost is not None else 30,
        "taxRate": tax_rate if tax_rate is not None else 10,
        "realMenuPrice": real_menu_price if real_menu_price is not None else 0,
        "currencySymbol": detected_currency or "€",
        "optIncludeYaml": has_yaml,
        "optIncludeCallouts": has_callouts,
        "optWikiLinks": has_wiki_links,
        "allergens": allergen_ids,
        "ingredients": ingredients,
        "recipeSteps": recipe_steps,
        "recipePlating": recipe_plating,
        "recipeConservation": recipe_conservation,
        "recipeTags": recipe_tags or "escandallo, cocina",
    }


def normalize_pantry_item(raw: Any) -> dict[str, Any] | None:
    """Normalize a pantry item for recipe ingredient picking."""
    src = raw if isinstance(raw, dict) else {}
    name = format_title_case(str(src.get("name") or "").strip())
    if not name:
        return None

    gross_qty = max(0.0, parse_locale_float(src.get("grossQty")))
    waste_pct = min(99.9, max(0.0, parse_locale_float(src.get("wastePct"))))

    item: dict[str, Any] = {
        "categoria": format_title_case(str(src.get("categoria") or "").strip()),
        "name": name,
        "unit": normalize_unit(src.get("unit")),
        "grossQty": round_to(
            gross_qty if gross_qty > 0 else 0.1,
            INGREDIENT_FIELD_DECIMALS["grossQty"],
        ),
        "wastePct": waste_pct,
        "unitPrice": round_to(
            max(0.0, parse_locale_float(src.get("unitPrice"))),
            INGREDIENT_FIELD_DECIMALS["unitPrice"],
        ),
    }
    raw_id = src.get("id")
    if isinstance(raw_id, str) and raw_id.strip():
        item["id"] = raw_id.strip()
    return item


def filter_pantry_items(
    items: list[dict[str, Any]] | list[PantryItem] | None, query: str = ""
) -> list[dict[str, Any]]:
    """Filter and rank pantry items by tokenized accent-insensitive query."""
    item_list = items if isinstance(items, list) else []
    tokens = [t for t in fold_text(query).split() if t]

    entries: list[dict[str, Any]] = []
    for raw in item_list:
        item = normalize_pantry_item(raw)
        if not item:
            continue
        name_fold = fold_text(item["name"])
        category_fold = fold_text(item["categoria"])
        entries.append(
            {
                "item": item,
                "nameFold": name_fold,
                "categoryFold": category_fold,
                "haystack": f"{name_fold} {category_fold} {fold_text(item['unit'])}",
            }
        )

    filtered = (
        [
            entry
            for entry in entries
            if all(token in entry["haystack"] for token in tokens)
        ]
        if tokens
        else entries
    )

    def sort_key(entry: dict[str, Any]) -> tuple[Any, ...]:
        if tokens:
            first_tok = tokens[0]
            starts = 0 if entry["nameFold"].startswith(first_tok) else 1
            pos = entry["nameFold"].find(first_tok)
            return (
                starts,
                pos,
                es_sort_key(entry["categoryFold"]),
                es_sort_key(entry["nameFold"]),
            )
        return (
            0,
            0,
            es_sort_key(entry["categoryFold"]),
            es_sort_key(entry["nameFold"]),
        )

    filtered.sort(key=sort_key)
    return [entry["item"] for entry in filtered]
