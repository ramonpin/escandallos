const { describe, it } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("fs");
const path = require("path");

const utils = require("../src/core/utils.js");
const store = require("../src/core/store.js");
const app = require("../src/app.js");
const despensa = require("../src/despensa.js");

describe("Integración entre módulos (Despensa, Escandallos y Horarios)", () => {
  it("empareja insumos por pantryItemId o por nombre y unidad normalizados", () => {
    const pantry = [
      {
        id: "p-1",
        categoria: "Verduras",
        name: "Cebolla Dulce",
        unit: "kg",
        grossQty: 1,
        wastePct: 15,
        unitPrice: 1.4,
      },
      {
        id: "p-2",
        categoria: "Condimentos",
        name: "Perejil Fresco",
        unit: "mjo",
        grossQty: 1,
        wastePct: 10,
        unitPrice: 0.9,
      },
    ];

    const byId = store.matchPantryItem(
      { pantryItemId: "p-1", name: "Otro", unit: "kg" },
      pantry,
    );
    assert.equal(byId.id, "p-1");

    const byName = store.matchPantryItem(
      { name: "perejíl fresco", unit: "manojo" },
      pantry,
    );
    assert.equal(byName.id, "p-2");
  });

  it("detecta ingredientes desactualizados respecto a Despensa y aplica actualizaciones totales o selectivas", () => {
    const pantry = [
      {
        id: "p-aceite",
        categoria: "Grasas",
        name: "Aceite de Oliva Virgen Extra",
        unit: "L",
        grossQty: 1,
        wastePct: 0,
        unitPrice: 9.5,
      },
      {
        id: "p-patata",
        categoria: "Verduras",
        name: "Patata Agria",
        unit: "kg",
        grossQty: 1,
        wastePct: 18,
        unitPrice: 1.15,
      },
    ];

    const recipe = {
      id: "rec-1",
      recipeName: "Patatas Confitadas",
      ingredients: [
        {
          id: "i-1",
          pantryItemId: "p-aceite",
          name: "Aceite de Oliva Virgen Extra",
          grossQty: 0.5,
          unit: "L",
          wastePct: 0,
          unitPrice: 8.0,
        },
        {
          id: "i-2",
          pantryItemId: null,
          name: "Patata Agria",
          grossQty: 2,
          unit: "kg",
          wastePct: 10,
          unitPrice: 1.15,
        },
      ],
    };

    const outdated = store.findOutdatedIngredients(recipe, pantry);
    assert.equal(outdated.length, 2);
    assert.deepEqual(outdated[0].changes.unitPrice, { from: 8, to: 9.5 });
    assert.deepEqual(outdated[1].changes.wastePct, { from: 10, to: 18 });

    const partial = store.applyPantryUpdatesToRecipe(recipe, pantry, ["i-1"]);
    assert.equal(partial.ingredients[0].unitPrice, 9.5);
    assert.equal(partial.ingredients[1].wastePct, 10);

    const full = store.applyPantryUpdatesToRecipe(recipe, pantry);
    assert.equal(full.ingredients[0].unitPrice, 9.5);
    assert.equal(full.ingredients[1].wastePct, 18);
    assert.equal(full.ingredients[1].pantryItemId, "p-patata");

    assert.equal(store.countPantryUsage(pantry[0], [full]), 1);
    assert.equal(store.countPantryUsage(pantry[1], [full]), 1);
  });

  it("normaliza la unidad 'manojo' a 'mjo' de forma consistente en todos los módulos", () => {
    assert.equal(utils.normalizeUnit("manojo"), "mjo");
    assert.equal(
      despensa.normalizeItem({ name: "Cilantro", unit: "manojo" }).unit,
      "mjo",
    );
    assert.equal(
      app.normalizePantryItem({ name: "Cilantro", unit: "manojo" }).unit,
      "mjo",
    );

    const parsed = app.parseMarkdownEscandallo(`# 🍽️ Mojo Verde

| # | Ingrediente | Cant. Bruta | Ud | Merma % | Cant. Neta | Precio/Ud | Coste Real/Ud | Coste Total | % Coste |
|---:|:---|---:|:---:|---:|---:|---:|---:|---:|---:|
| 1 | Cilantro fresco | 2,000 | manojo | 10,0% | 1,800 | 0,8000 € | 0,89 € | **1,60 €** | 100,0% |
`);
    assert.equal(parsed.ingredients[0].unit, "mjo");
  });

  it("verifica la integridad de los artefactos ensamblados en dist/ (si existen)", () => {
    const distDir = path.resolve(__dirname, "../dist");
    const indexPath = path.join(distDir, "index.html");
    if (!fs.existsSync(indexPath)) return;

    const indexHtml = fs.readFileSync(indexPath, "utf8");
    const markers = [
      "/* __COMPILED_CSS__ */",
      "<!-- __VIEW_ESCANDALLOS__ -->",
      "<!-- __VIEW_DESPENSA__ -->",
      "<!-- __VIEW_HORARIOS__ -->",
      "/* __PANTRY_SEED__ */",
      "<!-- __BUNDLE_JS__ -->",
    ];
    for (const marker of markers) {
      assert.ok(
        !indexHtml.includes(marker),
        `dist/index.html no debe contener el marcador ${marker}`,
      );
    }

    assert.ok(fs.existsSync(path.join(distDir, ".nojekyll")));
    assert.ok(fs.existsSync(path.join(distDir, "despensa.json")));
    assert.ok(
      fs.existsSync(
        path.join(distDir, "generador_de_escandallos_pro_para_obsidian.html"),
      ),
    );

    const despensaStub = fs.readFileSync(
      path.join(distDir, "editor_despensa.html"),
      "utf8",
    );
    const horariosStub = fs.readFileSync(
      path.join(distDir, "horarios.html"),
      "utf8",
    );
    assert.match(despensaStub, /\.\/index\.html#despensa/);
    assert.match(horariosStub, /\.\/index\.html#horarios/);
  });
});
