import re

from escandallopro.domain.escandallos import (
    compute_recipe_totals,
    generate_obsidian_markdown,
    get_demo_state,
    parse_markdown_escandallo,
)


class TestGenerateObsidianMarkdown:
    def test_full_markdown_with_yaml_callouts_and_wikilinks(self) -> None:
        demo = dict(get_demo_state())
        totals = compute_recipe_totals(demo)
        md = generate_obsidian_markdown(totals, demo)

        assert re.search(r"^---\r?\n", md)
        assert (
            'title: "Carrillera Ibérica Glaseada al Oporto con Parmentier Trufado"'
            in md
        )
        assert 'codigo: "ESC-CAR-014"' in md
        assert "tipo: escandallo" in md
        assert "raciones: 10" in md
        assert "food_cost_objetivo: 26" in md
        assert "pvp_carta_real: 24.50" in md
        assert re.search(r'alergenos:\r?\n\s+- "Lácteos"', md)
        assert re.search(r"tags:\r?\n\s+- escandallo", md)

        assert "# 🍽️ Carrillera Ibérica Glaseada al Oporto con Parmentier Trufado" in md
        assert re.search(
            r"> \[!(?:success|warning)\] Resumen Económico y Rentabilidad", md
        )
        assert "> [!danger] Alérgenos Presentes" in md
        assert "> [!info] Conservación, Vacío y Control APPCC" in md
        assert "| [[Carrillera de Cerdo Ibérico Limpia]] |" in md
        assert "| [[Vino Oporto Ruby]] |" in md
        assert "| | **TOTALES** |" in md
        assert "**100%**" in md

    def test_clean_markdown_without_yaml_callouts_or_wikilinks(self) -> None:
        custom_state = {
            **dict(get_demo_state()),
            "recipeName": "Merluza en Salsa Verde",
            "recipeCode": "ESC-PES-002",
            "optIncludeYaml": False,
            "optIncludeCallouts": False,
            "optWikiLinks": False,
            "allergens": ["pescado"],
            "ingredients": [
                {
                    "id": "1",
                    "name": "Merluza de pincho",
                    "grossQty": 0.8,
                    "unit": "kg",
                    "wastePct": 15,
                    "unitPrice": 18.00,
                }
            ],
        }
        totals = compute_recipe_totals(custom_state)
        md = generate_obsidian_markdown(totals, custom_state)

        assert not md.startswith("---")
        assert "tipo: escandallo" not in md
        assert "> [!success]" not in md
        assert "> [!danger]" not in md
        assert "## 📊 Resumen Económico" in md
        assert "## ⚠️ Alérgenos" in md
        assert "🐟 Pescado" in md
        assert "[[Merluza de pincho]]" not in md
        assert "| Merluza de pincho |" in md

    def test_four_decimal_unit_price_round_trip(self) -> None:
        custom_state = {
            **dict(get_demo_state()),
            "recipeName": "Prueba de precisión",
            "ingredients": [
                {
                    "id": "1",
                    "name": "Insumo de precisión",
                    "grossQty": 1,
                    "unit": "kg",
                    "wastePct": 10,
                    "unitPrice": 12.3456,
                }
            ],
        }
        md = generate_obsidian_markdown(
            compute_recipe_totals(custom_state), custom_state
        )

        assert "| 12,3456 € |" in md
        assert "| 13,72 € |" in md
        assert "**12,35 €**" in md

        parsed = parse_markdown_escandallo(md)
        assert parsed is not None
        assert parsed["ingredients"][0]["unitPrice"] == 12.3456

    def test_no_allergens(self) -> None:
        state_no_allergens = {**dict(get_demo_state()), "allergens": []}
        totals = compute_recipe_totals(state_no_allergens)
        md = generate_obsidian_markdown(totals, state_no_allergens)

        assert "Sin alérgenos declarados" in md
        assert "✅ Sin alérgenos de declaración obligatoria" in md


class TestParseMarkdownEscandallo:
    def test_reconstructs_full_state_from_yaml_and_callouts(self) -> None:
        demo = get_demo_state()
        totals = compute_recipe_totals(demo)
        md = generate_obsidian_markdown(totals, demo)

        parsed = parse_markdown_escandallo(md)
        assert parsed is not None
        assert parsed["recipeName"] == demo["recipeName"]
        assert parsed["recipeCode"] == demo["recipeCode"]
        assert parsed["recipeCategory"] == demo["recipeCategory"]
        assert parsed["recipeChef"] == demo["recipeChef"]
        assert parsed["recipeTime"] == demo["recipeTime"]
        assert parsed["recipePortions"] == demo["recipePortions"]
        assert parsed["targetFoodCost"] == demo["targetFoodCost"]
        assert parsed["taxRate"] == demo["taxRate"]
        assert parsed["realMenuPrice"] == demo["realMenuPrice"]
        assert parsed["currencySymbol"] == "€"
        assert parsed["optIncludeYaml"] is True
        assert parsed["optIncludeCallouts"] is True
        assert parsed["optWikiLinks"] is True

        assert sorted(parsed["allergens"]) == sorted(demo["allergens"])
        assert len(parsed["ingredients"]) == len(demo["ingredients"])
        assert parsed["ingredients"][0]["name"] == demo["ingredients"][0]["name"]
        assert (
            parsed["ingredients"][0]["grossQty"] == demo["ingredients"][0]["grossQty"]
        )
        assert parsed["ingredients"][0]["unit"] == demo["ingredients"][0]["unit"]
        assert (
            parsed["ingredients"][0]["wastePct"] == demo["ingredients"][0]["wastePct"]
        )
        assert (
            parsed["ingredients"][0]["unitPrice"] == demo["ingredients"][0]["unitPrice"]
        )

        assert parsed["recipePlating"] == demo["recipePlating"]
        assert "Conservación" not in parsed["recipePlating"]
        assert parsed["recipeConservation"] == demo["recipeConservation"]

    def test_reconstructs_from_plain_markdown(self) -> None:
        raw_markdown = """# 🍽️ Bacalao al Pil Pil

**Código:** `ESC-BAC-001` | **Partida:** Pescados | **Responsable:** Jefe de Partida | **Tiempo:** 40 min

## 📊 Resumen Económico (4 raciones)

- **Coste Total Receta:** 18,50 €
- **Coste por Ración:** **4,63 €**
- **PVP Sugerido (+10% IVA):** 17,20 €
- **PVP Carta Real:** 19,00 € (Food Cost Real: **26,8%**)
- **Margen Bruto por Ración:** 12,64 €

## 🧾 Escandallo de Ingredientes y Mermas

| # | Ingrediente | Cant. Bruta | Ud | Merma % | Cant. Neta | Precio/Ud | Coste Real/Ud | Coste Total | % Coste |
|---:|:---|---:|:---:|---:|---:|---:|---:|---:|---:|
| 1 | Lomo de bacalao desalado | 0,800 | kg | 5% | 0,760 | 18,00 € | 18,95 € | **14,40 €** | 77,8% |
| 2 | Aceite de oliva virgen extra | 0,300 | L | 0% | 0,300 | 9,00 € | 9,00 € | **2,70 €** | 14,6% |
| 3 | Dientes de ajo y guindilla | 0,050 | kg | 10% | 0,045 | 4,00 € | 4,44 € | **0,20 €** | 1,1% |
| | **TOTALES** | | | | **1,105 kg** | | | **17,30 €** | **100%** |

## ⚠️ Alérgenos
🐟 Pescado

## 👨‍🍳 Procedimiento de Elaboración (Mise en Place)
Confitar los lomos a 65°C con ajos y guindilla. Emulsionar el pil pil con colador y movimientos circulares.

## 🎨 Acabado y Pase (Emplatado)
Napar el bacalao con la emulsión templada y decorar con los ajos laminados.

## ❄️ Conservación y APPCC
Servir inmediatamente o mantener en pase a 60°C.
"""
        parsed = parse_markdown_escandallo(raw_markdown)
        assert parsed is not None
        assert parsed["recipeName"] == "Bacalao al Pil Pil"
        assert parsed["recipeCode"] == "ESC-BAC-001"
        assert parsed["recipeCategory"] == "Pescados"
        assert parsed["recipeChef"] == "Jefe de Partida"
        assert parsed["recipeTime"] == 40
        assert parsed["recipePortions"] == 4
        assert parsed["taxRate"] == 10
        assert parsed["realMenuPrice"] == 19.00
        assert parsed["currencySymbol"] == "€"
        assert parsed["optIncludeYaml"] is False
        assert parsed["optIncludeCallouts"] is False
        assert parsed["optWikiLinks"] is False

        assert parsed["allergens"] == ["pescado"]
        assert len(parsed["ingredients"]) == 3
        assert parsed["ingredients"][0]["name"] == "Lomo de Bacalao Desalado"
        assert parsed["ingredients"][1]["name"] == "Aceite de Oliva Virgen Extra"
        assert parsed["ingredients"][2]["name"] == "Dientes de Ajo y Guindilla"
        assert parsed["ingredients"][0]["grossQty"] == 0.8
        assert parsed["ingredients"][0]["wastePct"] == 5
        assert parsed["ingredients"][0]["unitPrice"] == 18.00

        assert "Confitar los lomos" in parsed["recipeSteps"]
        assert "Napar el bacalao" in parsed["recipePlating"]
        assert "Servir inmediatamente" in parsed["recipeConservation"]

    def test_invalid_inputs_return_safe_values(self) -> None:
        assert parse_markdown_escandallo(None) is None
        assert parse_markdown_escandallo("") is None
        assert parse_markdown_escandallo(123) is None

        parsed = parse_markdown_escandallo("Hola mundo sin formato de escandallo")
        assert parsed is not None
        assert parsed["recipeName"] == ""
        assert len(parsed["ingredients"]) == 0


class TestRoundTripConsistency:
    def test_state_to_markdown_to_state_to_totals(self) -> None:
        original_state = get_demo_state()
        original_totals = compute_recipe_totals(original_state)
        generated_md = generate_obsidian_markdown(original_totals, original_state)

        reconstructed_state = parse_markdown_escandallo(generated_md)
        assert reconstructed_state is not None
        reconstructed_totals = compute_recipe_totals(reconstructed_state)

        assert reconstructed_state["recipeName"] == original_state["recipeName"]
        assert reconstructed_state["recipeCode"] == original_state["recipeCode"]
        assert reconstructed_state["recipeCategory"] == original_state["recipeCategory"]
        assert reconstructed_state["recipeChef"] == original_state["recipeChef"]
        assert reconstructed_state["recipeTime"] == original_state["recipeTime"]
        assert reconstructed_state["recipePortions"] == original_state["recipePortions"]
        assert len(reconstructed_state["ingredients"]) == len(
            original_state["ingredients"]
        )
        assert sorted(reconstructed_state["allergens"]) == sorted(
            original_state["allergens"]
        )

        assert f"{reconstructed_totals['totalCost']:.2f}" == (
            f"{original_totals['totalCost']:.2f}"
        )
        assert f"{reconstructed_totals['costPerPortion']:.2f}" == (
            f"{original_totals['costPerPortion']:.2f}"
        )
        assert f"{reconstructed_totals['suggestedGrossPrice']:.2f}" == (
            f"{original_totals['suggestedGrossPrice']:.2f}"
        )
        assert f"{reconstructed_totals['realGrossPrice']:.2f}" == (
            f"{original_totals['realGrossPrice']:.2f}"
        )
        assert f"{reconstructed_totals['realFoodCostPct']:.2f}" == (
            f"{original_totals['realFoodCostPct']:.2f}"
        )
        assert f"{reconstructed_totals['grossMarginPerPortion']:.2f}" == (
            f"{original_totals['grossMarginPerPortion']:.2f}"
        )
