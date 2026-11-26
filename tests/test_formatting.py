from escandallopro.domain.escandallos import (
    INGREDIENT_FIELD_DECIMALS,
    filter_pantry_items,
    format_unit_price,
    normalize_pantry_item,
)
from escandallopro.domain.utils import (
    escape_html,
    escape_md_cell,
    escape_yaml,
    format_currency,
    format_number,
    format_title_case,
    generate_id,
    parse_locale_float,
    slugify_filename,
)


class TestFormatNumber:
    def test_formats_two_decimals_standard(self) -> None:
        assert format_number(16.8, 2) == "16,80"
        assert format_number(0, 2) == "0,00"
        assert format_number(24.5, 2) == "24,50"
        assert format_number(100, 2) == "100,00"
        assert format_number(1.999, 2) == "2,00"

    def test_respects_decimal_count(self) -> None:
        assert format_number(2.5, 3) == "2,500"
        assert format_number(24.3123, 1) == "24,3"
        assert format_number(12, 0) == "12"

    def test_handles_numeric_strings(self) -> None:
        assert format_number("16.8", 2) == "16,80"
        assert format_number("16,8", 2) == "16,80"
        assert format_number("1.500,50", 2) == "1500,50"
        assert format_number("0", 2) == "0,00"

    def test_handles_nan_or_non_numeric_safely(self) -> None:
        assert format_number(float("nan"), 2) == "0,00"
        assert format_number(float("inf"), 2) == "0,00"
        assert format_number(None, 2) == "0,00"
        assert format_number("invalido", 2) == "0,00"


class TestFormatCurrencyAndUnitPrice:
    def test_format_currency(self) -> None:
        assert format_currency(16.8, "€") == "16,80 €"
        assert format_currency(24.5, "$") == "24,50 $"
        assert format_currency(0, "£") == "0,00 £"

    def test_format_unit_price_four_decimals(self) -> None:
        assert INGREDIENT_FIELD_DECIMALS["unitPrice"] == 4
        assert format_unit_price(16.8, "€") == "16,8000 €"
        assert format_unit_price(0.12345, "$") == "0,1235 $"
        assert format_unit_price(0, "£") == "0,0000 £"


class TestFormatTitleCase:
    def test_spanish_title_case(self) -> None:
        assert (
            format_title_case("aceite de oliva virgen extra")
            == "Aceite de Oliva Virgen Extra"
        )
        assert (
            format_title_case("carrillera de cerdo ibérico limpia")
            == "Carrillera de Cerdo Ibérico Limpia"
        )
        assert format_title_case("sal y pimienta") == "Sal y Pimienta"
        assert format_title_case("  carrillera   cerdo  ") == "Carrillera Cerdo"
        assert format_title_case("nata culinaria 35% M.G.") == "Nata Culinaria 35% M.G."
        assert format_title_case("sub-receta / base") == "Sub-Receta / Base"
        assert format_title_case("") == ""


class TestPantrySearch:
    PANTRY = [
        {
            "categoria": "Verduras y Hortalizas",
            "name": "Cebolla Dulce",
            "unit": "kg",
            "grossQty": 1,
            "wastePct": 15,
            "unitPrice": 0.9234,
        },
        {
            "categoria": "Grasas y Aceites",
            "name": "Aceite de Oliva Virgen Extra",
            "unit": "L",
            "grossQty": 1,
            "wastePct": 0,
            "unitPrice": 9.2345,
        },
        {
            "categoria": "Carnes y Aves",
            "name": "Pechuga de Pollo",
            "unit": "kg",
            "grossQty": 1,
            "wastePct": 5,
            "unitPrice": 6.7891,
        },
        {
            "categoria": "Verduras y Hortalizas",
            "name": "Ajo Morado",
            "unit": "kg",
            "grossQty": 1,
            "wastePct": 20,
            "unitPrice": 3,
        },
    ]

    def test_normalizes_item_and_preserves_four_decimals(self) -> None:
        item = normalize_pantry_item(
            {
                "categoria": "grasas y aceites",
                "name": "aceite de oliva virgen extra",
                "unit": "L",
                "grossQty": "1,5",
                "wastePct": "0",
                "unitPrice": "9,23456",
            }
        )
        assert item is not None
        assert item["categoria"] == "Grasas y Aceites"
        assert item["name"] == "Aceite de Oliva Virgen Extra"
        assert item["unit"] == "L"
        assert item["grossQty"] == 1.5
        assert item["unitPrice"] == 9.2346

    def test_searches_by_name_and_category_ignoring_accents_and_case(self) -> None:
        assert [i["name"] for i in filter_pantry_items(self.PANTRY, "cebolla")] == [
            "Cebolla Dulce"
        ]
        assert [i["name"] for i in filter_pantry_items(self.PANTRY, "ACEITE")] == [
            "Aceite de Oliva Virgen Extra"
        ]
        assert [i["name"] for i in filter_pantry_items(self.PANTRY, "verduras")] == [
            "Ajo Morado",
            "Cebolla Dulce",
        ]
        assert [i["name"] for i in filter_pantry_items(self.PANTRY, "pollo")] == [
            "Pechuga de Pollo"
        ]

    def test_prioritizes_prefix_matches(self) -> None:
        results = filter_pantry_items(self.PANTRY, "aceite")
        assert results[0]["name"] == "Aceite de Oliva Virgen Extra"
        assert len(filter_pantry_items(self.PANTRY, "")) == len(self.PANTRY)
        assert filter_pantry_items(self.PANTRY, "inexistente") == []


class TestParseLocaleFloat:
    def test_spanish_comma_decimals(self) -> None:
        assert parse_locale_float("16,80") == 16.80
        assert parse_locale_float("0,05") == 0.05
        assert parse_locale_float("2,500") == 2.5

    def test_thousands_separator_with_comma_decimal(self) -> None:
        assert parse_locale_float("1.500,50") == 1500.50
        assert parse_locale_float("12.345,67") == 12345.67

    def test_english_dot_decimal_and_comma_thousands(self) -> None:
        assert parse_locale_float("16.80") == 16.80
        assert parse_locale_float("1,500.50") == 1500.50

    def test_strips_currency_and_percent_symbols(self) -> None:
        assert parse_locale_float("16,80 €") == 16.80
        assert parse_locale_float("24.50 $") == 24.50
        assert parse_locale_float("12,0%") == 12.0
        assert parse_locale_float("+10% IVA") == 10.0

    def test_numeric_and_invalid_inputs(self) -> None:
        assert parse_locale_float(16.8) == 16.8
        assert parse_locale_float(0) == 0.0
        assert parse_locale_float("") == 0.0
        assert parse_locale_float(None) == 0.0
        assert parse_locale_float("sin_numeros") == 0.0


class TestEscapingSlugAndId:
    def test_escape_yaml(self) -> None:
        assert escape_yaml('Plato "Especial"') == 'Plato \\"Especial\\"'
        assert escape_yaml("C:\\Ruta") == "C:\\\\Ruta"
        assert escape_yaml(None) == ""

    def test_escape_md_cell(self) -> None:
        assert escape_md_cell("Solomillo | Salsa") == "Solomillo \\| Salsa"
        assert escape_md_cell("Normal") == "Normal"

    def test_escape_html(self) -> None:
        assert (
            escape_html('<script>alert("x")&foo</script>')
            == "&lt;script&gt;alert(&quot;x&quot;)&amp;foo&lt;/script&gt;"
        )
        assert escape_html(None) == ""

    def test_slugify_filename(self) -> None:
        assert (
            slugify_filename("Carrillera Ibérica al Oporto")
            == "carrillera-iberica-al-oporto"
        )
        assert (
            slugify_filename("Receta #1: Merluza & Almejas!")
            == "receta-1-merluza-almejas"
        )
        assert slugify_filename("   Espacios   y   Guiones--- ") == "espacios-y-guiones"
        assert slugify_filename("") == "escandallo-cocina"
        assert slugify_filename("!@#$%^&*()") == "escandallo-cocina"

    def test_generate_id_unique(self) -> None:
        id1 = generate_id()
        id2 = generate_id()
        assert isinstance(id1, str) and len(id1) > 0
        assert isinstance(id2, str) and len(id2) > 0
        assert id1 != id2
