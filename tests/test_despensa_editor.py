import json
import re
from pathlib import Path

import pytest

from escandallopro.domain import despensa as editor
from escandallopro.domain.utils import format_title_case


def test_normalizes_decimals_units_and_missing_values() -> None:
    item = editor.normalize_item(
        {
            "categoria": "  Verduras y Hortalizas ",
            "name": "  Cebolla  ",
            "unit": "KILOS",
            "grossQty": "0,40",
            "wastePct": "15,5",
            "unitPrice": "1,60",
        }
    )
    assert item == {
        "categoria": "Verduras y Hortalizas",
        "name": "Cebolla",
        "unit": "kg",
        "grossQty": 0.4,
        "wastePct": 15.5,
        "unitPrice": 1.6,
    }


def test_detects_all_invalid_fields() -> None:
    errors = editor.get_item_errors(
        {
            "categoria": "",
            "name": "",
            "unit": "xx",
            "grossQty": 0,
            "wastePct": 100,
            "unitPrice": -1,
        }
    )
    assert sorted(errors.keys()) == [
        "categoria",
        "grossQty",
        "name",
        "unit",
        "unitPrice",
        "wastePct",
    ]


def test_accepts_zero_waste_and_price() -> None:
    errors = editor.get_item_errors(
        {
            "categoria": "Fondos y Caldos",
            "name": "Agua",
            "unit": "L",
            "grossQty": 1,
            "wastePct": 0,
            "unitPrice": 0,
        }
    )
    assert errors == {}


def test_serializes_with_expected_key_order_and_format() -> None:
    raw_json = editor.serialize_items(
        [
            {
                "categoria": "Grasas y Aceites",
                "name": "Aceite de Oliva Virgen Extra",
                "unit": "L",
                "grossQty": 0.08,
                "wastePct": 0,
                "unitPrice": 9.2345,
            }
        ]
    )
    parsed = json.loads(raw_json)
    assert list(parsed[0].keys()) == [
        "categoria",
        "name",
        "unit",
        "grossQty",
        "wastePct",
        "unitPrice",
    ]
    assert parsed[0]["unitPrice"] == 9.2345
    assert '"unitPrice": 9.2345' in raw_json
    assert re.match(r"^\s*\[", raw_json)


def test_rounds_unit_price_to_four_decimals_on_export() -> None:
    exported = editor.to_export_item(
        {
            "categoria": "Carnes",
            "name": "Pollo",
            "unit": "kg",
            "grossQty": 1.23456,
            "wastePct": 12.345,
            "unitPrice": 5.67891,
        }
    )
    assert exported["grossQty"] == 1.235
    assert exported["wastePct"] == 12.35
    assert exported["unitPrice"] == 5.6789


def test_displays_numeric_fields_with_spanish_comma() -> None:
    assert editor.display_field_value("unitPrice", 1.5) == "1,5000"
    assert editor.display_field_value("unitPrice", 1.2345) == "1,2345"
    assert editor.display_field_value("grossQty", 0.08) == "0,080"
    assert editor.display_field_value("wastePct", 15) == "15,00"
    assert editor.display_field_value("name", "Cebolla") == "Cebolla"


def test_title_case_respecting_minor_words() -> None:
    assert (
        format_title_case("aceite de oliva virgen extra")
        == "Aceite de Oliva Virgen Extra"
    )
    assert format_title_case("grasas y aceites") == "Grasas y Aceites"
    assert format_title_case("la sal en escamas") == "La Sal en Escamas"
    assert format_title_case("sal y pimienta") == "Sal y Pimienta"
    assert format_title_case("producto a granel") == "Producto a Granel"
    assert format_title_case("de la casa") == "De la Casa"
    assert format_title_case("  carrillera   cerdo  ") == "Carrillera Cerdo"
    assert format_title_case("nata culinaria 35% M.G.") == "Nata Culinaria 35% M.G."
    assert (
        format_title_case("queso parmigiano reggiano 24m")
        == "Queso Parmigiano Reggiano 24m"
    )
    assert format_title_case("sub-receta / base") == "Sub-Receta / Base"
    assert format_title_case("") == ""


def test_applies_title_case_when_normalizing_item() -> None:
    item = editor.normalize_item(
        {
            "categoria": "grasas y aceites",
            "name": "aceite de oliva virgen extra 82% M.G.",
            "unit": "L",
            "grossQty": 1,
            "wastePct": 0,
            "unitPrice": 10,
        }
    )
    assert item["categoria"] == "Grasas y Aceites"
    assert item["name"] == "Aceite de Oliva Virgen Extra 82% M.G."


def test_blocks_export_on_error_and_locates_first() -> None:
    result = editor.build_validated_json(
        [
            {
                "categoria": "Carnes",
                "name": "Pollo",
                "unit": "kg",
                "grossQty": 1,
                "wastePct": 0,
                "unitPrice": 5,
            },
            {
                "categoria": "",
                "name": "",
                "unit": "kg",
                "grossQty": 0,
                "wastePct": 0,
                "unitPrice": 0,
            },
        ]
    )
    assert result["valid"] is False
    assert result["content"] is None
    assert result["first"] == {
        "index": 1,
        "field": "categoria",
        "message": "La categoría es obligatoria.",
    }


def test_computes_pantry_stats() -> None:
    stats = editor.compute_stats(
        [
            {
                "categoria": "A",
                "name": "Uno",
                "unit": "kg",
                "grossQty": 1,
                "wastePct": 10,
                "unitPrice": 2,
            },
            {
                "categoria": "A",
                "name": "Dos",
                "unit": "L",
                "grossQty": 2,
                "wastePct": 0,
                "unitPrice": 4,
            },
            {
                "categoria": "B",
                "name": "Tres",
                "unit": "ud",
                "grossQty": 0,
                "wastePct": 20,
                "unitPrice": 1,
            },
        ]
    )
    assert stats["total"] == 3
    assert stats["categories"] == 2
    assert stats["withWaste"] == 2
    assert stats["avgWaste"] == pytest.approx(10)
    assert stats["avgPrice"] == pytest.approx(7 / 3)
    assert stats["totalCost"] == pytest.approx(10)


def test_project_pantry_passes_editor_validation() -> None:
    pantry_path = Path(__file__).resolve().parent.parent / "src" / "despensa.json"
    raw = pantry_path.read_text(encoding="utf-8")
    items = [dict(editor.normalize_item(item)) for item in json.loads(raw)]
    result = editor.build_validated_json(items)

    assert result["valid"] is True, (
        result["first"]["message"] if result["first"] else ""
    )
    assert len(json.loads(result["content"])) >= 10
