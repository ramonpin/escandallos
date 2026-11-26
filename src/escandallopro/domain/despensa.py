"""Pure pantry catalog normalization, validation, filtering, and statistics."""

from __future__ import annotations

import json
import math
from typing import Any

from .models import (
    PantryExportItem,
    PantryItem,
    PantryStats,
    ValidationErrorInfo,
    ValidationResult,
)
from .utils import (
    UNITS,
    es_sort_key,
    fold_text,
    format_number,
    format_title_case,
    generate_id,
    normalize_unit,
    parse_locale_float,
    round_to,
)

SUGGESTED_CATEGORIES: tuple[str, ...] = (
    "Grasas y Aceites",
    "Verduras y Hortalizas",
    "Lácteos y Derivados",
    "Fondos y Caldos",
    "Huevos y Proteínas",
    "Condimentos y Especias",
    "Carnes y Aves",
    "Pescados y Mariscos",
    "Harinas y Cereales",
    "Salsas y Vinagres",
    "Bebidas",
    "Congelados",
)

NUMERIC_FIELDS: dict[str, int] = {
    "grossQty": 3,
    "wastePct": 2,
    "unitPrice": 4,
}


def display_field_value(field: str, value: object) -> str:
    """Format numeric pantry fields with fixed Spanish decimals."""
    decimals = NUMERIC_FIELDS.get(field)
    if decimals is not None:
        return format_number(value, decimals)
    return "" if value is None else str(value)


def normalize_item(raw: Any) -> PantryExportItem:
    """Normalize a raw pantry dictionary into canonical export fields."""
    src = raw if isinstance(raw, dict) else {}
    raw_gross = src.get("grossQty")
    raw_waste = src.get("wastePct")
    raw_price = src.get("unitPrice")

    has_gross = raw_gross not in (None, "")
    has_waste = raw_waste not in (None, "")
    has_price = raw_price not in (None, "")

    return {
        "categoria": format_title_case(src.get("categoria")),
        "name": format_title_case(src.get("name")),
        "unit": normalize_unit(src.get("unit")),
        "grossQty": parse_locale_float(raw_gross) if has_gross else 0.1,
        "wastePct": parse_locale_float(raw_waste) if has_waste else 0.0,
        "unitPrice": (
            round_to(parse_locale_float(raw_price), NUMERIC_FIELDS["unitPrice"])
            if has_price
            else 0.0
        ),
    }


def to_internal_item(raw: Any) -> PantryItem:
    """Normalize a raw pantry dictionary and ensure it has an id."""
    clean = normalize_item(raw)
    raw_id = raw.get("id") if isinstance(raw, dict) else None
    item_id = (
        raw_id.strip() if isinstance(raw_id, str) and raw_id.strip() else generate_id()
    )
    return {"id": item_id, **clean}


def to_export_item(item: dict[str, Any]) -> PantryExportItem:
    """Convert an internal pantry item to export format with rounded numbers."""
    return {
        "categoria": str(item.get("categoria") or "").strip(),
        "name": str(item.get("name") or "").strip(),
        "unit": normalize_unit(item.get("unit")),
        "grossQty": round_to(parse_locale_float(item.get("grossQty")), 3),
        "wastePct": round_to(parse_locale_float(item.get("wastePct")), 2),
        "unitPrice": round_to(
            parse_locale_float(item.get("unitPrice")),
            NUMERIC_FIELDS["unitPrice"],
        ),
    }


def serialize_items(items: list[dict[str, Any]]) -> str:
    """Serialize pantry items to pretty-printed JSON."""
    return json.dumps(
        [to_export_item(item) for item in items],
        ensure_ascii=False,
        indent=2,
    )


def get_item_errors(item: dict[str, Any]) -> dict[str, str]:
    """Validate a single pantry item and return field error messages."""
    errors: dict[str, str] = {}
    categoria = str(item.get("categoria") or "").strip()
    name = str(item.get("name") or "").strip()
    gross = round_to(parse_locale_float(item.get("grossQty")), 3)
    waste = round_to(parse_locale_float(item.get("wastePct")), 2)
    price = parse_locale_float(item.get("unitPrice"))

    if not categoria:
        errors["categoria"] = "La categoría es obligatoria."
    if not name:
        errors["name"] = "El nombre del insumo es obligatorio."
    if item.get("unit") not in UNITS:
        errors["unit"] = "Unidad no válida."
    if not (math.isfinite(gross) and gross > 0):
        errors["grossQty"] = "La cantidad bruta debe ser mayor que 0."
    if not (math.isfinite(waste) and 0 <= waste < 100):
        errors["wastePct"] = "La merma debe estar entre 0 y 99,99 %."
    if not (math.isfinite(price) and price >= 0):
        errors["unitPrice"] = "El precio debe ser 0 o mayor."

    return errors


def count_field_errors(items: list[dict[str, Any]]) -> int:
    return sum(len(get_item_errors(item)) for item in items)


def count_invalid_items(items: list[dict[str, Any]]) -> int:
    return sum(1 for item in items if len(get_item_errors(item)) > 0)


def validate_items(items: list[dict[str, Any]]) -> ValidationResult:
    """Validate all pantry items, reporting total errors and the first error."""
    count = 0
    first: ValidationErrorInfo | None = None

    for index, item in enumerate(items):
        errors = get_item_errors(item)
        for field, message in errors.items():
            count += 1
            if first is None:
                first = {"index": index, "field": field, "message": message}

    return {"valid": count == 0, "count": count, "first": first}


def build_validated_json(items: list[dict[str, Any]]) -> dict[str, Any]:
    """Validate pantry items and return serialized JSON only when valid."""
    validation = validate_items(items)
    return {
        **validation,
        "content": serialize_items(items) if validation["valid"] else None,
    }


def compute_stats(items: list[dict[str, Any]]) -> PantryStats:
    """Compute summary KPIs for the pantry catalog."""
    total = len(items)
    categories = {
        str(i.get("categoria") or "").strip()
        for i in items
        if str(i.get("categoria") or "").strip()
    }
    waste_values = [max(0.0, parse_locale_float(i.get("wastePct"))) for i in items]
    price_values = [max(0.0, parse_locale_float(i.get("unitPrice"))) for i in items]

    avg_waste = sum(waste_values) / total if total else 0.0
    avg_price = sum(price_values) / total if total else 0.0
    with_waste = sum(1 for v in waste_values if v > 0)
    total_cost = sum(
        max(0.0, parse_locale_float(i.get("grossQty")))
        * max(0.0, parse_locale_float(i.get("unitPrice")))
        for i in items
    )

    return {
        "total": total,
        "categories": len(categories),
        "avgWaste": avg_waste,
        "avgPrice": avg_price,
        "withWaste": with_waste,
        "totalCost": total_cost,
    }


def item_cost(item: dict[str, Any]) -> float:
    return max(0.0, parse_locale_float(item.get("grossQty"))) * max(
        0.0, parse_locale_float(item.get("unitPrice"))
    )


def filter_and_sort_entries(
    items: list[PantryItem],
    *,
    search: str = "",
    category: str = "",
    sort: str = "custom",
) -> list[tuple[int, PantryItem]]:
    """Filter and sort pantry items while preserving original indices."""
    search_fold = fold_text(search)
    entries: list[tuple[int, PantryItem]] = list(enumerate(items))

    if search_fold:
        entries = [
            (idx, item)
            for idx, item in entries
            if search_fold in fold_text(item["name"])
            or search_fold in fold_text(item["categoria"])
        ]

    if category:
        entries = [
            (idx, item)
            for idx, item in entries
            if str(item.get("categoria") or "").strip() == category
        ]

    if sort == "category":
        entries.sort(
            key=lambda pair: (
                es_sort_key(pair[1]["categoria"], numeric=True),
                es_sort_key(pair[1]["name"], numeric=True),
            )
        )
    elif sort == "name":
        entries.sort(key=lambda pair: es_sort_key(pair[1]["name"], numeric=True))
    elif sort == "price-desc":
        entries.sort(
            key=lambda pair: parse_locale_float(pair[1]["unitPrice"]),
            reverse=True,
        )
    elif sort == "waste-desc":
        entries.sort(
            key=lambda pair: parse_locale_float(pair[1]["wastePct"]),
            reverse=True,
        )
    elif sort == "gross-desc":
        entries.sort(
            key=lambda pair: parse_locale_float(pair[1]["grossQty"]),
            reverse=True,
        )

    return entries
