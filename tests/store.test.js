const { describe, it } = require("node:test");
const assert = require("node:assert/strict");

const storeModule = require("../src/core/store.js");

function createMemoryStorage(initial = {}, quotaLimitBytes = Infinity) {
  const map = new Map(Object.entries(initial));
  return {
    getItem(key) {
      return map.has(key) ? map.get(key) : null;
    },
    setItem(key, value) {
      const str = String(value);
      if (str.length > quotaLimitBytes) {
        const err = new Error("Quota exceeded");
        err.name = "QuotaExceededError";
        throw err;
      }
      map.set(key, str);
    },
    removeItem(key) {
      map.delete(key);
    },
    dump() {
      return Object.fromEntries(map.entries());
    },
  };
}

describe("Store unificado (localStorage, migración y backup)", () => {
  it("migra automáticamente recetas y horarios heredados v1 a v2 sin perder datos", async () => {
    const legacyRecipe = {
      recipeName: "gazpacho andaluz",
      recipeCode: "ESC-LEG-01",
      recipePortions: 6,
      ingredients: [
        {
          id: "ing-1",
          name: "tomate pera",
          grossQty: 1.5,
          unit: "kg",
          wastePct: 5,
          unitPrice: 1.8,
        },
      ],
    };
    const legacySchedule = {
      empleado: "  Carlos   Ruiz ",
      horario: [
        {
          day: "Lunes",
          morning: { start: "10:00", end: "14:00" },
          evening: { start: null, end: null },
        },
      ],
    };

    const storage = createMemoryStorage({
      [storeModule.LEGACY_RECIPE_KEY]: JSON.stringify(legacyRecipe),
      [storeModule.LEGACY_SCHEDULE_KEY]: JSON.stringify(legacySchedule),
    });

    const store = storeModule.createStore({ storage });
    await store.init({
      seedPantry: [
        {
          categoria: "Verduras y Hortalizas",
          name: "Tomate Pera",
          unit: "kg",
          grossQty: 1,
          wastePct: 5,
          unitPrice: 1.8,
        },
      ],
    });

    const recipes = store.listRecipes();
    const schedules = store.listSchedules();
    const pantry = store.getPantry();

    assert.equal(recipes.length, 1);
    assert.equal(recipes[0].recipeName, "Gazpacho Andaluz");
    assert.equal(recipes[0].recipeCode, "ESC-LEG-01");
    assert.equal(schedules.length, 1);
    assert.equal(schedules[0].employee, "Carlos Ruiz");
    assert.deepEqual(schedules[0].horario[0].morning, {
      start: "10:00",
      end: "14:00",
    });
    assert.equal(pantry.length, 1);
    assert.equal(store.getMeta().migratedFromV1, true);
  });

  it("prioriza la despensa persistida en localStorage frente a la semilla y soporta merge/replace", async () => {
    const storage = createMemoryStorage();
    const store1 = storeModule.createStore({ storage });

    await store1.init({
      fetchPantry: async () => [
        {
          categoria: "Aceites",
          name: "Aceite de Oliva",
          unit: "L",
          grossQty: 1,
          wastePct: 0,
          unitPrice: 8.5,
        },
      ],
    });

    const [first] = store1.getPantry();
    store1.upsertPantryItem({ ...first, unitPrice: 9.25 });
    store1.upsertPantryItem({
      categoria: "Sin Clasificar",
      name: "Sal Maldon",
      unit: "kg",
      grossQty: 0.5,
      wastePct: 0,
      unitPrice: 12,
    });

    let fetchCalled = false;
    const store2 = storeModule.createStore({ storage });
    await store2.init({
      fetchPantry: async () => {
        fetchCalled = true;
        return [];
      },
    });
    assert.equal(fetchCalled, false);
    assert.equal(store2.getPantry().length, 2);
    assert.equal(store2.getPantry()[0].unitPrice, 9.25);

    const mergeRes = store2.mergeSeedPantry(
      [
        {
          categoria: "Aceites",
          name: "Aceite de Oliva",
          unit: "L",
          grossQty: 1,
          wastePct: 0,
          unitPrice: 7.0,
        },
        {
          categoria: "Especias",
          name: "Pimienta Negra",
          unit: "kg",
          grossQty: 0.1,
          wastePct: 0,
          unitPrice: 22,
        },
      ],
      "merge",
    );
    assert.equal(mergeRes.added, 1);
    assert.equal(store2.getPantry().length, 3);
    assert.equal(store2.getPantry()[0].unitPrice, 9.25);

    const replaceRes = store2.mergeSeedPantry(
      [
        {
          categoria: "Aceites",
          name: "Aceite de Oliva",
          unit: "L",
          grossQty: 1,
          wastePct: 0,
          unitPrice: 7.0,
        },
      ],
      "replace",
    );
    assert.equal(replaceRes.total, 1);
    assert.equal(store2.getPantry()[0].unitPrice, 7.0);
  });

  it("gestiona bibliotecas múltiples de escandallos y horarios sin quedar vacías", async () => {
    const storage = createMemoryStorage();
    const store = storeModule.createStore({ storage });
    await store.init({ seedPantry: [] });

    const r1 = store.getActiveRecipe();
    store.saveRecipe({ ...r1, recipeName: "Plato Uno" });
    const r2 = store.createRecipe({ recipeName: "Plato Dos" });
    const r3 = store.duplicateRecipe(r2.id);

    assert.equal(store.listRecipes().length, 3);
    assert.equal(r3.recipeName, "Plato Dos (Copia)");

    store.deleteRecipe(r3.id);
    store.deleteRecipe(r2.id);
    store.deleteRecipe(r1.id);
    assert.equal(store.listRecipes().length, 1);

    const s1 = store.getActiveSchedule();
    store.saveSchedule({ ...s1, employee: "Lucía Pérez" });
    const s2 = store.createSchedule("Marcos Gil");
    store.createSchedule("Ana Belén");

    assert.deepEqual(store.getEmployeeNames(), [
      "Ana Belén",
      "Lucía Pérez",
      "Marcos Gil",
    ]);

    const dupS2 = store.duplicateSchedule(s2.id);
    assert.equal(dupS2.employee, "Marcos Gil (copia)");
    store.deleteSchedule(dupS2.id);
    assert.equal(store.listSchedules().length, 3);
  });

  it("exporta e importa copias de seguridad globales en modos replace y merge y rechaza JSON inválido", async () => {
    const storageA = createMemoryStorage();
    const storeA = storeModule.createStore({ storage: storageA });
    await storeA.init({
      seedPantry: [
        {
          categoria: "Lácteos",
          name: "Mantequilla",
          unit: "kg",
          grossQty: 1,
          wastePct: 0,
          unitPrice: 10,
        },
      ],
    });
    storeA.saveRecipe({
      ...storeA.getActiveRecipe(),
      recipeName: "Salsa Bearnesa",
    });
    storeA.saveSchedule({
      ...storeA.getActiveSchedule(),
      employee: "Elena Martín",
    });

    const backupJson = JSON.stringify(storeA.exportWorkspaceBackup());

    const storageB = createMemoryStorage();
    const storeB = storeModule.createStore({ storage: storageB });
    await storeB.init({
      seedPantry: [
        {
          categoria: "Verduras",
          name: "Cebolla",
          unit: "kg",
          grossQty: 1,
          wastePct: 10,
          unitPrice: 1.2,
        },
      ],
    });
    storeB.saveRecipe({
      ...storeB.getActiveRecipe(),
      recipeName: "Caldo Base",
    });
    storeB.saveSchedule({
      ...storeB.getActiveSchedule(),
      employee: "Pedro Sanz",
    });

    const mergeSummary = storeB.importWorkspaceBackup(backupJson, "merge");
    assert.equal(mergeSummary.pantryCount, 2);
    assert.equal(mergeSummary.recipesCount, 2);
    assert.equal(mergeSummary.schedulesCount, 2);

    const replaceSummary = storeB.importWorkspaceBackup(backupJson, "replace");
    assert.equal(replaceSummary.pantryCount, 1);
    assert.equal(replaceSummary.recipesCount, 1);
    assert.equal(replaceSummary.schedulesCount, 1);
    assert.equal(storeB.getActiveRecipe().recipeName, "Salsa Bearnesa");
    assert.equal(storeB.getEmployeeNames()[0], "Elena Martín");

    assert.throws(() => storeB.importWorkspaceBackup("no es json"));
    assert.throws(() => storeB.importWorkspaceBackup({ foo: "bar" }));
  });

  it("emite evento de error si localStorage supera la cuota", async () => {
    const storage = createMemoryStorage({}, 10);
    const store = storeModule.createStore({ storage });
    const errors = [];
    store.subscribe("error", (err) => errors.push(err));

    await store.init({ seedPantry: [] });
    assert.ok(errors.length > 0);
    assert.equal(errors[0].type, "quota");
  });
});
