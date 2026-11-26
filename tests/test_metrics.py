import pytest

from escandallopro.domain.escandallos import (
    compute_ingredient_metrics,
    compute_recipe_totals,
    get_demo_state,
)


class TestComputeIngredientMetrics:
    def test_net_qty_cost_and_effective_price_with_waste(self) -> None:
        ing = {
            "grossQty": 2.500,
            "unit": "kg",
            "wastePct": 12,
            "unitPrice": 16.80,
        }
        metrics = compute_ingredient_metrics(ing)
        assert round(metrics["netQty"] * 1000) / 1000 == 2.2
        assert metrics["totalCost"] == pytest.approx(42.00)
        assert round(metrics["effectiveUnitPrice"] * 100) / 100 == 19.09
        assert metrics["netGrams"] == pytest.approx(2200)
        assert metrics["hasPonderableWeight"] is True

    def test_zero_waste(self) -> None:
        metrics = compute_ingredient_metrics(
            {"grossQty": 1.0, "unit": "L", "wastePct": 0, "unitPrice": 9.40}
        )
        assert metrics["netQty"] == 1.0
        assert metrics["totalCost"] == pytest.approx(9.40)
        assert metrics["effectiveUnitPrice"] == pytest.approx(9.40)
        assert metrics["netGrams"] == 1000
        assert metrics["hasPonderableWeight"] is True

    def test_ponderable_units(self) -> None:
        kg = compute_ingredient_metrics(
            {"grossQty": 0.5, "unit": "kg", "wastePct": 0, "unitPrice": 10}
        )
        assert kg["netGrams"] == 500
        assert kg["hasPonderableWeight"] is True

        g = compute_ingredient_metrics(
            {"grossQty": 250, "unit": "g", "wastePct": 0, "unitPrice": 0.05}
        )
        assert g["netGrams"] == 250
        assert g["hasPonderableWeight"] is True

        liters = compute_ingredient_metrics(
            {"grossQty": 1.5, "unit": "L", "wastePct": 0, "unitPrice": 4}
        )
        assert liters["netGrams"] == 1500
        assert liters["hasPonderableWeight"] is True

        ml = compute_ingredient_metrics(
            {"grossQty": 100, "unit": "ml", "wastePct": 0, "unitPrice": 0.02}
        )
        assert ml["netGrams"] == 100
        assert ml["hasPonderableWeight"] is True

    def test_discrete_units_not_ponderable(self) -> None:
        ud = compute_ingredient_metrics(
            {"grossQty": 4, "unit": "ud", "wastePct": 10, "unitPrice": 1.20}
        )
        assert ud["hasPonderableWeight"] is False
        assert ud["netGrams"] == 0
        assert ud["totalCost"] == pytest.approx(4.80)

        mjo = compute_ingredient_metrics(
            {"grossQty": 1, "unit": "mjo", "wastePct": 20, "unitPrice": 0.90}
        )
        assert mjo["hasPonderableWeight"] is False
        assert mjo["netGrams"] == 0

    def test_spanish_decimal_strings(self) -> None:
        metrics = compute_ingredient_metrics(
            {
                "grossQty": "1,5",
                "unit": "kg",
                "wastePct": "10,5",
                "unitPrice": "2,50",
            }
        )
        assert metrics["gross"] == 1.5
        assert metrics["waste"] == 10.5
        assert metrics["price"] == 2.5
        assert metrics["totalCost"] == 3.75

    def test_clamps_extreme_or_negative_values(self) -> None:
        neg_waste = compute_ingredient_metrics(
            {"grossQty": 1, "unit": "kg", "wastePct": -10, "unitPrice": 5}
        )
        assert neg_waste["waste"] == 0

        high_waste = compute_ingredient_metrics(
            {"grossQty": 1, "unit": "kg", "wastePct": 150, "unitPrice": 5}
        )
        assert high_waste["waste"] == 99.9

        neg_price = compute_ingredient_metrics(
            {"grossQty": -2, "unit": "kg", "wastePct": 0, "unitPrice": -10}
        )
        assert neg_price["gross"] == 0
        assert neg_price["price"] == 0
        assert neg_price["totalCost"] == 0


class TestComputeRecipeTotals:
    def test_financial_kpis(self) -> None:
        test_state = {
            "recipePortions": 4,
            "targetFoodCost": 30,
            "taxRate": 10,
            "realMenuPrice": 22.00,
            "ingredients": [
                {"grossQty": 1.0, "unit": "kg", "wastePct": 0, "unitPrice": 10.00},
                {"grossQty": 0.5, "unit": "kg", "wastePct": 20, "unitPrice": 4.00},
            ],
        }
        totals = compute_recipe_totals(test_state)
        assert totals["totalCost"] == pytest.approx(12.00)
        assert totals["costPerPortion"] == pytest.approx(3.00)
        assert totals["suggestedNetPrice"] == pytest.approx(10.00)
        assert totals["suggestedGrossPrice"] == pytest.approx(11.00)
        assert totals["realNetPrice"] == pytest.approx(20.00)
        assert totals["realFoodCostPct"] == pytest.approx(15.00)
        assert totals["grossMarginPerPortion"] == pytest.approx(17.00)
        assert totals["totalBatchMargin"] == pytest.approx(68.00)
        assert totals["totalNetGrams"] == pytest.approx(1400)
        assert totals["ponderableCount"] == 2

    def test_demo_recipe(self) -> None:
        demo = get_demo_state()
        totals = compute_recipe_totals(dict(demo))
        assert totals["totalCost"] > 0
        assert totals["portions"] == 10
        assert totals["targetFc"] == 26
        assert totals["taxPct"] == 10
        assert totals["realGrossPrice"] == 24.50
        assert totals["costPerPortion"] > 0
        assert totals["suggestedGrossPrice"] > 0
        assert totals["realNetPrice"] > 0
        assert totals["realFoodCostPct"] > 0
        assert totals["grossMarginPerPortion"] > 0

    def test_spanish_comma_parameters(self) -> None:
        totals = compute_recipe_totals(
            {
                "recipePortions": "2",
                "targetFoodCost": "25,5",
                "taxRate": "10",
                "realMenuPrice": "20,00",
                "ingredients": [
                    {
                        "grossQty": "1,5",
                        "unit": "kg",
                        "wastePct": "10,5",
                        "unitPrice": "2,50",
                    }
                ],
            }
        )
        assert totals["portions"] == 2
        assert totals["targetFc"] == 25.5
        assert totals["taxPct"] == 10
        assert totals["realGrossPrice"] == 20
        assert totals["totalCost"] == 3.75

    def test_avoids_division_by_zero(self) -> None:
        totals = compute_recipe_totals(
            {
                "recipePortions": 0,
                "targetFoodCost": 0,
                "taxRate": 0,
                "realMenuPrice": 0,
                "ingredients": [],
            }
        )
        assert totals["totalCost"] == 0
        assert totals["costPerPortion"] == 0
        assert totals["realFoodCostPct"] == 0
        assert totals["totalNetGrams"] == 0
        assert totals["portions"] == 1
