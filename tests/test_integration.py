import zipfile
from pathlib import Path

from escandallopro.domain import despensa, escandallos, store, utils


def test_matches_pantry_items_by_id_or_normalized_name_and_unit() -> None:
    pantry = [
        {
            "id": "p-1",
            "categoria": "Verduras",
            "name": "Cebolla Dulce",
            "unit": "kg",
            "grossQty": 1,
            "wastePct": 15,
            "unitPrice": 1.4,
        },
        {
            "id": "p-2",
            "categoria": "Condimentos",
            "name": "Perejil Fresco",
            "unit": "mjo",
            "grossQty": 1,
            "wastePct": 10,
            "unitPrice": 0.9,
        },
    ]

    by_id = store.match_pantry_item(
        {"pantryItemId": "p-1", "name": "Otro", "unit": "kg"}, pantry
    )
    assert by_id is not None
    assert by_id["id"] == "p-1"

    by_name = store.match_pantry_item(
        {"name": "perejíl fresco", "unit": "manojo"}, pantry
    )
    assert by_name is not None
    assert by_name["id"] == "p-2"


def test_detects_outdated_ingredients_and_applies_selective_or_full_updates() -> None:
    pantry = [
        {
            "id": "p-aceite",
            "categoria": "Grasas",
            "name": "Aceite de Oliva Virgen Extra",
            "unit": "L",
            "grossQty": 1,
            "wastePct": 0,
            "unitPrice": 9.5,
        },
        {
            "id": "p-patata",
            "categoria": "Verduras",
            "name": "Patata Agria",
            "unit": "kg",
            "grossQty": 1,
            "wastePct": 18,
            "unitPrice": 1.15,
        },
    ]
    recipe = {
        "id": "rec-1",
        "recipeName": "Patatas Confitadas",
        "ingredients": [
            {
                "id": "i-1",
                "pantryItemId": "p-aceite",
                "name": "Aceite de Oliva Virgen Extra",
                "grossQty": 0.5,
                "unit": "L",
                "wastePct": 0,
                "unitPrice": 8.0,
            },
            {
                "id": "i-2",
                "pantryItemId": None,
                "name": "Patata Agria",
                "grossQty": 2,
                "unit": "kg",
                "wastePct": 10,
                "unitPrice": 1.15,
            },
        ],
    }

    outdated = store.find_outdated_ingredients(recipe, pantry)
    assert len(outdated) == 2
    assert outdated[0]["changes"]["unitPrice"] == {"from": 8.0, "to": 9.5}
    assert outdated[1]["changes"]["wastePct"] == {"from": 10.0, "to": 18.0}

    partial = store.apply_pantry_updates_to_recipe(recipe, pantry, ["i-1"])
    assert partial["ingredients"][0]["unitPrice"] == 9.5
    assert partial["ingredients"][1]["wastePct"] == 10

    full = store.apply_pantry_updates_to_recipe(recipe, pantry)
    assert full["ingredients"][0]["unitPrice"] == 9.5
    assert full["ingredients"][1]["wastePct"] == 18.0
    assert full["ingredients"][1]["pantryItemId"] == "p-patata"

    assert store.count_pantry_usage(pantry[0], [full]) == 1
    assert store.count_pantry_usage(pantry[1], [full]) == 1


def test_normalizes_manojo_to_mjo_consistently_across_modules() -> None:
    assert utils.normalize_unit("manojo") == "mjo"
    assert (
        despensa.normalize_item({"name": "Cilantro", "unit": "manojo"})["unit"] == "mjo"
    )
    norm_pantry = escandallos.normalize_pantry_item(
        {"name": "Cilantro", "unit": "manojo"}
    )
    assert norm_pantry is not None
    assert norm_pantry["unit"] == "mjo"

    parsed = escandallos.parse_markdown_escandallo(
        """# 🍽️ Mojo Verde

| # | Ingrediente | Cant. Bruta | Ud | Merma % | Cant. Neta | Precio/Ud | Coste Real/Ud | Coste Total | % Coste |
|---:|:---|---:|:---:|---:|---:|---:|---:|---:|---:|
| 1 | Cilantro fresco | 2,000 | manojo | 10,0% | 1,800 | 0,8000 € | 0,89 € | **1,60 €** | 100,0% |
"""
    )
    assert parsed is not None
    assert parsed["ingredients"][0]["unit"] == "mjo"


def test_dist_artifacts_integrity_when_present() -> None:
    dist_dir = Path(__file__).resolve().parent.parent / "dist"
    index_path = dist_dir / "index.html"
    zip_path = dist_dir / "escandallopro.zip"
    if not index_path.exists() or not zip_path.exists():
        return

    index_html = index_path.read_text(encoding="utf-8")
    markers = [
        "/* __COMPILED_CSS__ */",
        "<!-- __VIEW_ESCANDALLOS__ -->",
        "<!-- __VIEW_DESPENSA__ -->",
        "<!-- __VIEW_HORARIOS__ -->",
        "/* __PANTRY_SEED__ */",
        "__APP_ZIP_URL__",
    ]
    for marker in markers:
        assert marker not in index_html, (
            f"dist/index.html no debe contener el marcador {marker}"
        )

    assert sorted(p.name for p in dist_dir.iterdir()) == [
        ".nojekyll",
        "despensa.json",
        "escandallopro.zip",
        "index.html",
    ]

    with zipfile.ZipFile(zip_path, "r") as zf:
        names = zf.namelist()
        assert "escandallopro/web/main.py" in names
        assert not any("__pycache__" in n or n.endswith(".pyc") for n in names)
