import json
from pathlib import Path

PANTRY_PATH = Path(__file__).resolve().parent.parent / "src" / "despensa.json"


def test_pantry_json_exists_and_is_valid() -> None:
    assert PANTRY_PATH.exists(), "src/despensa.json debe existir"
    raw = PANTRY_PATH.read_text(encoding="utf-8")
    parsed = json.loads(raw)
    assert isinstance(parsed, list)


def test_pantry_items_have_required_properties() -> None:
    items = json.loads(PANTRY_PATH.read_text(encoding="utf-8"))
    assert isinstance(items, list)
    assert len(items) >= 10
    valid_units = {"kg", "g", "L", "ml", "ud", "mjo"}

    for idx, item in enumerate(items):
        name = item.get("name")
        assert isinstance(name, str) and len(name.strip()) > 0, (
            f"El insumo en índice {idx} debe tener un nombre válido"
        )
        cat = item.get("categoria")
        assert isinstance(cat, str) and len(cat.strip()) > 0, (
            f"El insumo «{name}» debe tener una categoría válida"
        )
        assert item.get("unit") in valid_units
        gross_qty = item.get("grossQty")
        assert (
            isinstance(gross_qty, (int, float))
            and not isinstance(gross_qty, bool)
            and gross_qty > 0
        )
        waste_pct = item.get("wastePct")
        assert (
            isinstance(waste_pct, (int, float))
            and not isinstance(waste_pct, bool)
            and 0 <= waste_pct < 100
        )
        unit_price = item.get("unitPrice")
        assert (
            isinstance(unit_price, (int, float))
            and not isinstance(unit_price, bool)
            and unit_price >= 0
        )


def test_pantry_includes_structured_categories() -> None:
    items = json.loads(PANTRY_PATH.read_text(encoding="utf-8"))
    categories = {item["categoria"] for item in items}
    assert len(categories) >= 4
    assert "Verduras y Hortalizas" in categories
    assert "Grasas y Aceites" in categories
