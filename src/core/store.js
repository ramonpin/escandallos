/**
 * Capa única de estado y persistencia en localStorage para EscandalloPro.
 * Gestiona despensa viva, biblioteca de escandallos, biblioteca de horarios,
 * migración v1->v2, sincronización asistida y copias de seguridad globales.
 */
(function (root) {
  "use strict";

  const utils =
    typeof module !== "undefined" && module.exports && typeof require === "function"
      ? require("./utils.js")
      : root.EP_UTILS;

  const KEYS = {
    meta: "escandalloPro.v2.meta",
    pantry: "escandalloPro.v2.pantry",
    recipes: "escandalloPro.v2.recipes",
    schedules: "escandalloPro.v2.schedules",
  };

  const LEGACY_RECIPE_KEY = "escandallo_pro_obsidian_v1";
  const LEGACY_SCHEDULE_KEY = "horarioPro.schedule.v1";

  const DAYS = [
    "Lunes",
    "Martes",
    "Miércoles",
    "Jueves",
    "Viernes",
    "Sábado",
    "Domingo",
  ];

  const PRICE_EPSILON = 0.0001;
  const WASTE_EPSILON = 0.05;

  function clone(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  function createEmptyScheduleArray() {
    return DAYS.map((day) => ({
      day,
      morning: { start: null, end: null },
      evening: { start: null, end: null },
    }));
  }

  function normalizePantryRecord(raw) {
    const src = raw && typeof raw === "object" ? raw : {};
    const hasGross = src.grossQty !== undefined && src.grossQty !== null &&
      src.grossQty !== "";
    const hasWaste = src.wastePct !== undefined && src.wastePct !== null &&
      src.wastePct !== "";
    const hasPrice = src.unitPrice !== undefined && src.unitPrice !== null &&
      src.unitPrice !== "";
    const gross = hasGross ? utils.parseLocaleFloat(src.grossQty) : 0.1;
    const waste = hasWaste ? utils.parseLocaleFloat(src.wastePct) : 0;
    const price = hasPrice ? utils.parseLocaleFloat(src.unitPrice) : 0;

    return {
      id: typeof src.id === "string" && src.id.trim()
        ? src.id.trim()
        : utils.generateId(),
      categoria: utils.formatTitleCase(src.categoria),
      name: utils.formatTitleCase(src.name),
      unit: utils.normalizeUnit(src.unit),
      grossQty: utils.roundTo(gross, 3),
      wastePct: utils.roundTo(Math.min(99.99, Math.max(0, waste)), 2),
      unitPrice: utils.roundTo(Math.max(0, price), 4),
    };
  }

  function normalizeIngredientRecord(raw) {
    const src = raw && typeof raw === "object" ? raw : {};
    const gross = src.grossQty !== undefined && src.grossQty !== null &&
        src.grossQty !== ""
      ? utils.parseLocaleFloat(src.grossQty)
      : 0.1;
    const waste = src.wastePct !== undefined && src.wastePct !== null &&
        src.wastePct !== ""
      ? utils.parseLocaleFloat(src.wastePct)
      : 0;
    const price = src.unitPrice !== undefined && src.unitPrice !== null &&
        src.unitPrice !== ""
      ? utils.parseLocaleFloat(src.unitPrice)
      : 0;

    return {
      id: typeof src.id === "string" && src.id.trim()
        ? src.id.trim()
        : utils.generateId(),
      pantryItemId: typeof src.pantryItemId === "string" && src.pantryItemId
        ? src.pantryItemId
        : null,
      name: utils.formatTitleCase(src.name || ""),
      grossQty: Math.max(0, gross),
      unit: utils.normalizeUnit(src.unit),
      wastePct: Math.min(99.9, Math.max(0, waste)),
      unitPrice: utils.roundTo(Math.max(0, price), 4),
    };
  }

  function createBlankRecipe(overrides = {}) {
    return {
      id: utils.generateId(),
      updatedAt: new Date().toISOString(),
      recipeName: "",
      recipeCode: "ESC-001",
      recipeCategory: "Plato Principal - Carnes",
      recipeChef: "",
      recipeTime: 30,
      recipeTags: "escandallo, cocina",
      recipePortions: 4,
      targetFoodCost: 30,
      taxRate: 10,
      realMenuPrice: 0,
      currencySymbol: "€",
      optIncludeYaml: true,
      optIncludeCallouts: true,
      optWikiLinks: true,
      allergens: [],
      ingredients: [
        {
          id: utils.generateId(),
          pantryItemId: null,
          name: "",
          grossQty: 1.0,
          unit: "kg",
          wastePct: 0,
          unitPrice: 0,
        },
      ],
      recipeSteps: "",
      recipePlating: "",
      recipeConservation: "",
      ...overrides,
    };
  }

  function normalizeRecipeRecord(raw) {
    const base = createBlankRecipe();
    const src = raw && typeof raw === "object" ? raw : {};
    const ingredients = Array.isArray(src.ingredients) && src.ingredients.length > 0
      ? src.ingredients.map(normalizeIngredientRecord)
      : base.ingredients;

    return {
      ...base,
      ...src,
      id: typeof src.id === "string" && src.id.trim()
        ? src.id.trim()
        : base.id,
      updatedAt: typeof src.updatedAt === "string" && src.updatedAt
        ? src.updatedAt
        : new Date().toISOString(),
      recipeName: utils.formatTitleCase(src.recipeName || ""),
      recipeCode: String(src.recipeCode ?? base.recipeCode),
      recipeCategory: String(src.recipeCategory || base.recipeCategory),
      recipeChef: String(src.recipeChef ?? ""),
      recipeTime: Number.isFinite(Number(src.recipeTime))
        ? Number(src.recipeTime)
        : base.recipeTime,
      recipeTags: String(src.recipeTags ?? base.recipeTags),
      recipePortions: Math.max(
        1,
        utils.parseLocaleFloat(src.recipePortions) || base.recipePortions,
      ),
      targetFoodCost: utils.parseLocaleFloat(
        src.targetFoodCost !== undefined ? src.targetFoodCost : base.targetFoodCost,
      ),
      taxRate: utils.parseLocaleFloat(
        src.taxRate !== undefined ? src.taxRate : base.taxRate,
      ),
      realMenuPrice: utils.parseLocaleFloat(
        src.realMenuPrice !== undefined ? src.realMenuPrice : base.realMenuPrice,
      ),
      currencySymbol: String(src.currencySymbol || "€"),
      optIncludeYaml: src.optIncludeYaml !== false,
      optIncludeCallouts: src.optIncludeCallouts !== false,
      optWikiLinks: src.optWikiLinks !== false,
      allergens: Array.isArray(src.allergens)
        ? src.allergens.filter((a) => typeof a === "string")
        : [],
      ingredients,
      recipeSteps: String(src.recipeSteps ?? ""),
      recipePlating: String(src.recipePlating ?? ""),
      recipeConservation: String(src.recipeConservation ?? ""),
    };
  }

  function normalizeScheduleShiftRecord(shift) {
    const s = shift && typeof shift === "object" ? shift : {};
    const cleanTime = (val) => {
      if (val === null || val === undefined || val === "") return null;
      if (typeof val === "number" && Number.isInteger(val) && val >= 0 && val <= 1440) {
        const h = Math.floor(val / 60);
        const m = val % 60;
        return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
      }
      const match = /^(\d{1,2}):(\d{2})$/.exec(String(val).trim());
      if (!match) return null;
      const h = Number(match[1]);
      const m = Number(match[2]);
      if (m > 59 || h > 24 || (h === 24 && m !== 0)) return null;
      return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
    };
    return {
      start: cleanTime(s.start),
      end: cleanTime(s.end),
    };
  }

  function normalizeScheduleRecord(raw) {
    const src = raw && typeof raw === "object" ? raw : {};
    const rawDays = Array.isArray(src.horario)
      ? src.horario
      : Array.isArray(src.schedule)
      ? src.schedule
      : [];
    const horario = DAYS.map((day, idx) => ({
      day,
      morning: normalizeScheduleShiftRecord(rawDays[idx]?.morning),
      evening: normalizeScheduleShiftRecord(rawDays[idx]?.evening),
    }));
    const rawEmployee = src.employee !== undefined ? src.employee : src.empleado;
    const employee = String(rawEmployee ?? "")
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, 80);

    return {
      id: typeof src.id === "string" && src.id.trim()
        ? src.id.trim()
        : utils.generateId(),
      updatedAt: typeof src.updatedAt === "string" && src.updatedAt
        ? src.updatedAt
        : new Date().toISOString(),
      employee,
      horario,
    };
  }

  function matchPantryItem(ingredient, pantryItems) {
    if (!ingredient || !Array.isArray(pantryItems) || pantryItems.length === 0) {
      return null;
    }
    if (ingredient.pantryItemId) {
      const byId = pantryItems.find((item) => item.id === ingredient.pantryItemId);
      if (byId) return byId;
    }
    const targetName = utils.foldText(ingredient.name);
    if (!targetName) return null;
    const targetUnit = utils.normalizeUnit(ingredient.unit);
    return (
      pantryItems.find(
        (item) =>
          utils.foldText(item.name) === targetName &&
          utils.normalizeUnit(item.unit) === targetUnit,
      ) || null
    );
  }

  function findOutdatedIngredients(recipe, pantryItems) {
    if (!recipe || !Array.isArray(recipe.ingredients) || !Array.isArray(pantryItems)) {
      return [];
    }
    const outdated = [];
    for (const ing of recipe.ingredients) {
      const matched = matchPantryItem(ing, pantryItems);
      if (!matched) continue;
      const ingPrice = utils.roundTo(utils.parseLocaleFloat(ing.unitPrice), 4);
      const pantryPrice = utils.roundTo(utils.parseLocaleFloat(matched.unitPrice), 4);
      const ingWaste = utils.roundTo(utils.parseLocaleFloat(ing.wastePct), 2);
      const pantryWaste = utils.roundTo(utils.parseLocaleFloat(matched.wastePct), 2);

      const changes = {};
      if (Math.abs(ingPrice - pantryPrice) > PRICE_EPSILON) {
        changes.unitPrice = { from: ingPrice, to: pantryPrice };
      }
      if (Math.abs(ingWaste - pantryWaste) > WASTE_EPSILON) {
        changes.wastePct = { from: ingWaste, to: pantryWaste };
      }
      if (Object.keys(changes).length > 0) {
        outdated.push({
          ingredientId: ing.id,
          ingredientName: ing.name || matched.name,
          unit: matched.unit,
          pantryItem: matched,
          changes,
        });
      }
    }
    return outdated;
  }

  function applyPantryUpdatesToRecipe(recipe, pantryItems, ingredientIds = null) {
    if (!recipe || !Array.isArray(recipe.ingredients)) return recipe;
    const filterSet = Array.isArray(ingredientIds)
      ? new Set(ingredientIds)
      : null;

    const nextIngredients = recipe.ingredients.map((ing) => {
      if (filterSet && !filterSet.has(ing.id)) return { ...ing };
      const matched = matchPantryItem(ing, pantryItems);
      if (!matched) return { ...ing };
      return {
        ...ing,
        pantryItemId: matched.id || ing.pantryItemId || null,
        unitPrice: utils.roundTo(utils.parseLocaleFloat(matched.unitPrice), 4),
        wastePct: Math.min(
          99.9,
          Math.max(0, utils.roundTo(utils.parseLocaleFloat(matched.wastePct), 2)),
        ),
      };
    });

    return {
      ...recipe,
      ingredients: nextIngredients,
    };
  }

  function countPantryUsage(pantryItem, recipes) {
    if (!pantryItem || !Array.isArray(recipes)) return 0;
    let count = 0;
    for (const recipe of recipes) {
      const ings = Array.isArray(recipe?.ingredients) ? recipe.ingredients : [];
      if (ings.some((ing) => Boolean(matchPantryItem(ing, [pantryItem])))) {
        count += 1;
      }
    }
    return count;
  }

  function resolveDefaultStorage() {
    try {
      if (typeof globalThis !== "undefined" && globalThis.localStorage) {
        return globalThis.localStorage;
      }
    } catch (_err) {
      // Blocked storage access
    }
    return null;
  }

  function createStore(options = {}) {
    let storage = options.storage !== undefined
      ? options.storage
      : resolveDefaultStorage();

    let state = {
      meta: {
        schemaVersion: 2,
        activeView: "escandallos",
        activeRecipeId: null,
        activeScheduleId: null,
        migratedFromV1: false,
      },
      pantry: {
        updatedAt: null,
        source: "embedded",
        sourceName: "",
        items: [],
      },
      recipes: {
        updatedAt: null,
        items: [],
      },
      schedules: {
        updatedAt: null,
        items: [],
      },
    };

    const listeners = {
      pantry: new Set(),
      recipes: new Set(),
      schedules: new Set(),
      meta: new Set(),
      error: new Set(),
      "*": new Set(),
    };

    let initialized = false;
    let storageSyncBound = false;

    function emit(domain, payload) {
      const domainSet = listeners[domain];
      if (domainSet) {
        domainSet.forEach((fn) => {
          try {
            fn(payload, domain);
          } catch (err) {
            console.error(`Error en listener de store (${domain}):`, err);
          }
        });
      }
      if (domain !== "*") {
        listeners["*"].forEach((fn) => {
          try {
            fn(payload, domain);
          } catch (err) {
            console.error("Error en listener global de store:", err);
          }
        });
      }
    }

    function subscribe(domain, fn) {
      const target = listeners[domain] || listeners["*"];
      target.add(fn);
      return () => target.delete(fn);
    }

    function readJson(key) {
      if (!storage) return null;
      try {
        const raw = storage.getItem(key);
        if (!raw) return null;
        return JSON.parse(raw);
      } catch (_err) {
        return null;
      }
    }

    function writeJson(key, value) {
      if (!storage) return false;
      try {
        storage.setItem(key, JSON.stringify(value));
        return true;
      } catch (err) {
        const isQuota = err &&
          (err.name === "QuotaExceededError" ||
            err.code === 22 ||
            err.code === 1014);
        emit("error", {
          type: isQuota ? "quota" : "storage",
          message: isQuota
            ? "Espacio de almacenamiento local lleno. Exporta una copia de seguridad para no perder cambios."
            : "No se pudo guardar en el almacenamiento local del navegador.",
          error: err,
        });
        return false;
      }
    }

    function persistMeta() {
      writeJson(KEYS.meta, state.meta);
    }

    function persistPantry() {
      writeJson(KEYS.pantry, state.pantry);
    }

    function persistRecipes() {
      writeJson(KEYS.recipes, state.recipes);
    }

    function persistSchedules() {
      writeJson(KEYS.schedules, state.schedules);
    }

    function ensureActiveIds() {
      if (
        state.recipes.items.length > 0 &&
        !state.recipes.items.some((r) => r.id === state.meta.activeRecipeId)
      ) {
        state.meta.activeRecipeId = state.recipes.items[0].id;
      }
      if (
        state.schedules.items.length > 0 &&
        !state.schedules.items.some((s) => s.id === state.meta.activeScheduleId)
      ) {
        state.meta.activeScheduleId = state.schedules.items[0].id;
      }
    }

    function loadFromStorage() {
      const savedMeta = readJson(KEYS.meta);
      if (savedMeta && typeof savedMeta === "object") {
        state.meta = { ...state.meta, ...savedMeta, schemaVersion: 2 };
      }

      const savedPantry = readJson(KEYS.pantry);
      const hasPantryInStorage = Boolean(
        savedPantry && Array.isArray(savedPantry.items),
      );
      if (hasPantryInStorage) {
        state.pantry = {
          updatedAt: savedPantry.updatedAt || null,
          source: savedPantry.source || "local",
          sourceName: savedPantry.sourceName || "",
          items: savedPantry.items.map(normalizePantryRecord),
        };
      }

      const savedRecipes = readJson(KEYS.recipes);
      const hasRecipesInStorage = Boolean(
        savedRecipes && Array.isArray(savedRecipes.items),
      );
      if (hasRecipesInStorage) {
        state.recipes = {
          updatedAt: savedRecipes.updatedAt || null,
          items: savedRecipes.items.map(normalizeRecipeRecord),
        };
      }

      const savedSchedules = readJson(KEYS.schedules);
      const hasSchedulesInStorage = Boolean(
        savedSchedules && Array.isArray(savedSchedules.items),
      );
      if (hasSchedulesInStorage) {
        state.schedules = {
          updatedAt: savedSchedules.updatedAt || null,
          items: savedSchedules.items.map(normalizeScheduleRecord),
        };
      }

      return {
        hasPantryInStorage,
        hasRecipesInStorage,
        hasSchedulesInStorage,
      };
    }

    async function init(initOptions = {}) {
      const {
        fetchPantry = null,
        seedPantry = [],
        defaultRecipeFactory = null,
      } = initOptions;

      const presence = loadFromStorage();
      let migrated = false;

      if (!presence.hasRecipesInStorage) {
        const legacyRecipe = readJson(LEGACY_RECIPE_KEY);
        if (legacyRecipe && Array.isArray(legacyRecipe.ingredients)) {
          const rec = normalizeRecipeRecord(legacyRecipe);
          state.recipes = {
            updatedAt: new Date().toISOString(),
            items: [rec],
          };
          state.meta.activeRecipeId = rec.id;
          migrated = true;
        } else {
          const initial = typeof defaultRecipeFactory === "function"
            ? normalizeRecipeRecord(defaultRecipeFactory())
            : createBlankRecipe();
          state.recipes = {
            updatedAt: new Date().toISOString(),
            items: [initial],
          };
          state.meta.activeRecipeId = initial.id;
        }
        persistRecipes();
      } else if (state.recipes.items.length === 0) {
        const initial = typeof defaultRecipeFactory === "function"
          ? normalizeRecipeRecord(defaultRecipeFactory())
          : createBlankRecipe();
        state.recipes.items = [initial];
        persistRecipes();
      }

      if (!presence.hasSchedulesInStorage) {
        const legacySchedule = readJson(LEGACY_SCHEDULE_KEY);
        if (
          legacySchedule &&
          (Array.isArray(legacySchedule.horario) || Array.isArray(legacySchedule))
        ) {
          const rec = normalizeScheduleRecord(legacySchedule);
          state.schedules = {
            updatedAt: new Date().toISOString(),
            items: [rec],
          };
          state.meta.activeScheduleId = rec.id;
          migrated = true;
        } else {
          const empty = normalizeScheduleRecord({
            employee: "",
            horario: createEmptyScheduleArray(),
          });
          state.schedules = {
            updatedAt: new Date().toISOString(),
            items: [empty],
          };
          state.meta.activeScheduleId = empty.id;
        }
        persistSchedules();
      } else if (state.schedules.items.length === 0) {
        const empty = normalizeScheduleRecord({
          employee: "",
          horario: createEmptyScheduleArray(),
        });
        state.schedules.items = [empty];
        persistSchedules();
      }

      if (!presence.hasPantryInStorage) {
        let loadedItems = null;
        let source = "embedded";

        if (typeof fetchPantry === "function") {
          try {
            const fetched = await fetchPantry();
            if (Array.isArray(fetched)) {
              loadedItems = fetched;
              source = "server";
            }
          } catch (_err) {
            // Fall back to seed
          }
        }

        if (!loadedItems) {
          loadedItems = Array.isArray(seedPantry) ? seedPantry : [];
          source = "embedded";
        }

        state.pantry = {
          updatedAt: new Date().toISOString(),
          source,
          sourceName: "",
          items: loadedItems.map(normalizePantryRecord),
        };
        persistPantry();
      }

      if (migrated) {
        state.meta.migratedFromV1 = true;
      }
      ensureActiveIds();
      persistMeta();
      initialized = true;

      return getSnapshot();
    }

    function getSnapshot() {
      return {
        meta: clone(state.meta),
        pantry: clone(state.pantry),
        recipes: clone(state.recipes),
        schedules: clone(state.schedules),
      };
    }

    function getMeta() {
      return clone(state.meta);
    }

    function setActiveView(viewName) {
      if (state.meta.activeView === viewName) return;
      state.meta.activeView = viewName;
      persistMeta();
      emit("meta", getMeta());
    }

    function getPantry() {
      return state.pantry.items.map((item) => ({ ...item }));
    }

    function getPantryMeta() {
      return {
        updatedAt: state.pantry.updatedAt,
        source: state.pantry.source,
        sourceName: state.pantry.sourceName,
      };
    }

    function setPantry(items, meta = {}) {
      const normalized = (Array.isArray(items) ? items : []).map(
        normalizePantryRecord,
      );
      state.pantry = {
        updatedAt: new Date().toISOString(),
        source: meta.source || state.pantry.source || "local",
        sourceName: meta.sourceName !== undefined
          ? meta.sourceName
          : state.pantry.sourceName,
        items: normalized,
      };
      persistPantry();
      const snapshot = getPantry();
      emit("pantry", snapshot);
      return snapshot;
    }

    function upsertPantryItem(rawItem) {
      const normalized = normalizePantryRecord(rawItem);
      if (!normalized.name) return null;

      const targetName = utils.foldText(normalized.name);
      const targetUnit = utils.normalizeUnit(normalized.unit);

      const idx = state.pantry.items.findIndex((existing) =>
        (rawItem.id && existing.id === rawItem.id) ||
        (utils.foldText(existing.name) === targetName &&
          utils.normalizeUnit(existing.unit) === targetUnit)
      );

      let saved;
      if (idx >= 0) {
        saved = {
          ...state.pantry.items[idx],
          ...normalized,
          id: state.pantry.items[idx].id,
        };
        state.pantry.items[idx] = saved;
      } else {
        saved = normalized;
        state.pantry.items.push(saved);
      }

      state.pantry.updatedAt = new Date().toISOString();
      state.pantry.source = "local";
      persistPantry();
      emit("pantry", getPantry());
      return { ...saved };
    }

    function mergeSeedPantry(seedItems, mode = "merge", source = "server") {
      const incoming = (Array.isArray(seedItems) ? seedItems : []).map(
        normalizePantryRecord,
      );

      if (mode === "replace") {
        state.pantry = {
          updatedAt: new Date().toISOString(),
          source,
          sourceName: "",
          items: incoming,
        };
        persistPantry();
        emit("pantry", getPantry());
        return { added: incoming.length, total: incoming.length };
      }

      const existingKeys = new Set(
        state.pantry.items.map(
          (i) => `${utils.foldText(i.name)}::${utils.normalizeUnit(i.unit)}`,
        ),
      );
      let added = 0;
      for (const item of incoming) {
        const key = `${utils.foldText(item.name)}::${utils.normalizeUnit(item.unit)}`;
        if (!existingKeys.has(key)) {
          existingKeys.add(key);
          state.pantry.items.push(item);
          added += 1;
        }
      }
      state.pantry.updatedAt = new Date().toISOString();
      persistPantry();
      emit("pantry", getPantry());
      return { added, total: state.pantry.items.length };
    }

    function listRecipes() {
      return state.recipes.items.map(clone);
    }

    function getRecipe(id) {
      const found = state.recipes.items.find((r) => r.id === id);
      return found ? clone(found) : null;
    }

    function getActiveRecipe() {
      ensureActiveIds();
      const found = state.recipes.items.find(
        (r) => r.id === state.meta.activeRecipeId,
      ) || state.recipes.items[0];
      return found ? clone(found) : createBlankRecipe();
    }

    function setActiveRecipe(id) {
      const found = state.recipes.items.find((r) => r.id === id);
      if (!found) return null;
      state.meta.activeRecipeId = found.id;
      persistMeta();
      emit("meta", getMeta());
      return clone(found);
    }

    function saveRecipe(recipe) {
      const normalized = normalizeRecipeRecord({
        ...recipe,
        updatedAt: new Date().toISOString(),
      });
      const idx = state.recipes.items.findIndex((r) => r.id === normalized.id);
      if (idx >= 0) {
        state.recipes.items[idx] = normalized;
      } else {
        state.recipes.items.unshift(normalized);
      }
      state.recipes.updatedAt = normalized.updatedAt;
      state.meta.activeRecipeId = normalized.id;
      persistRecipes();
      persistMeta();
      emit("recipes", listRecipes());
      return clone(normalized);
    }

    function createRecipe(initial = {}) {
      const created = normalizeRecipeRecord({
        ...createBlankRecipe(),
        ...initial,
        id: utils.generateId(),
        updatedAt: new Date().toISOString(),
      });
      state.recipes.items.unshift(created);
      state.recipes.updatedAt = created.updatedAt;
      state.meta.activeRecipeId = created.id;
      persistRecipes();
      persistMeta();
      emit("recipes", listRecipes());
      emit("meta", getMeta());
      return clone(created);
    }

    function duplicateRecipe(id) {
      const source = state.recipes.items.find((r) => r.id === id);
      if (!source) return null;
      const copy = normalizeRecipeRecord({
        ...clone(source),
        id: utils.generateId(),
        recipeName: source.recipeName
          ? `${source.recipeName} (Copia)`
          : "Escandallo (Copia)",
        updatedAt: new Date().toISOString(),
      });
      copy.ingredients = copy.ingredients.map((ing) => ({
        ...ing,
        id: utils.generateId(),
      }));
      const idx = state.recipes.items.findIndex((r) => r.id === id);
      state.recipes.items.splice(idx + 1, 0, copy);
      state.recipes.updatedAt = copy.updatedAt;
      state.meta.activeRecipeId = copy.id;
      persistRecipes();
      persistMeta();
      emit("recipes", listRecipes());
      emit("meta", getMeta());
      return clone(copy);
    }

    function deleteRecipe(id) {
      const idx = state.recipes.items.findIndex((r) => r.id === id);
      if (idx < 0) return null;
      state.recipes.items.splice(idx, 1);
      if (state.recipes.items.length === 0) {
        const blank = createBlankRecipe();
        state.recipes.items.push(blank);
      }
      if (state.meta.activeRecipeId === id) {
        const nextIdx = Math.min(idx, state.recipes.items.length - 1);
        state.meta.activeRecipeId = state.recipes.items[nextIdx].id;
      }
      state.recipes.updatedAt = new Date().toISOString();
      persistRecipes();
      persistMeta();
      emit("recipes", listRecipes());
      emit("meta", getMeta());
      return getActiveRecipe();
    }

    function listSchedules() {
      return state.schedules.items.map(clone);
    }

    function getSchedule(id) {
      const found = state.schedules.items.find((s) => s.id === id);
      return found ? clone(found) : null;
    }

    function getActiveSchedule() {
      ensureActiveIds();
      const found = state.schedules.items.find(
        (s) => s.id === state.meta.activeScheduleId,
      ) || state.schedules.items[0];
      return found
        ? clone(found)
        : normalizeScheduleRecord({
          employee: "",
          horario: createEmptyScheduleArray(),
        });
    }

    function setActiveSchedule(id) {
      const found = state.schedules.items.find((s) => s.id === id);
      if (!found) return null;
      state.meta.activeScheduleId = found.id;
      persistMeta();
      emit("meta", getMeta());
      return clone(found);
    }

    function saveSchedule(record) {
      const normalized = normalizeScheduleRecord({
        ...record,
        updatedAt: new Date().toISOString(),
      });
      const idx = state.schedules.items.findIndex((s) => s.id === normalized.id);
      if (idx >= 0) {
        state.schedules.items[idx] = normalized;
      } else {
        state.schedules.items.push(normalized);
      }
      state.schedules.updatedAt = normalized.updatedAt;
      state.meta.activeScheduleId = normalized.id;
      persistSchedules();
      persistMeta();
      emit("schedules", listSchedules());
      return clone(normalized);
    }

    function createSchedule(employee = "", horario = null) {
      const created = normalizeScheduleRecord({
        id: utils.generateId(),
        employee,
        horario: horario || createEmptyScheduleArray(),
        updatedAt: new Date().toISOString(),
      });
      state.schedules.items.push(created);
      state.schedules.updatedAt = created.updatedAt;
      state.meta.activeScheduleId = created.id;
      persistSchedules();
      persistMeta();
      emit("schedules", listSchedules());
      emit("meta", getMeta());
      return clone(created);
    }

    function duplicateSchedule(id) {
      const source = state.schedules.items.find((s) => s.id === id);
      if (!source) return null;
      const copy = normalizeScheduleRecord({
        ...clone(source),
        id: utils.generateId(),
        employee: source.employee ? `${source.employee} (copia)` : "",
        updatedAt: new Date().toISOString(),
      });
      const idx = state.schedules.items.findIndex((s) => s.id === id);
      state.schedules.items.splice(idx + 1, 0, copy);
      state.schedules.updatedAt = copy.updatedAt;
      state.meta.activeScheduleId = copy.id;
      persistSchedules();
      persistMeta();
      emit("schedules", listSchedules());
      emit("meta", getMeta());
      return clone(copy);
    }

    function deleteSchedule(id) {
      const idx = state.schedules.items.findIndex((s) => s.id === id);
      if (idx < 0) return null;
      state.schedules.items.splice(idx, 1);
      if (state.schedules.items.length === 0) {
        state.schedules.items.push(
          normalizeScheduleRecord({
            employee: "",
            horario: createEmptyScheduleArray(),
          }),
        );
      }
      if (state.meta.activeScheduleId === id) {
        const nextIdx = Math.min(idx, state.schedules.items.length - 1);
        state.meta.activeScheduleId = state.schedules.items[nextIdx].id;
      }
      state.schedules.updatedAt = new Date().toISOString();
      persistSchedules();
      persistMeta();
      emit("schedules", listSchedules());
      emit("meta", getMeta());
      return getActiveSchedule();
    }

    function getEmployeeNames() {
      const map = new Map();
      for (const s of state.schedules.items) {
        const name = String(s.employee || "").trim();
        if (!name) continue;
        const key = utils.foldText(name);
        if (!map.has(key)) map.set(key, name);
      }
      return Array.from(map.values()).sort((a, b) =>
        a.localeCompare(b, "es", { sensitivity: "base" })
      );
    }

    function exportWorkspaceBackup() {
      return {
        app: "EscandalloPro",
        schemaVersion: 2,
        exportedAt: new Date().toISOString(),
        meta: {
          activeView: state.meta.activeView,
          activeRecipeId: state.meta.activeRecipeId,
          activeScheduleId: state.meta.activeScheduleId,
        },
        pantry: {
          items: getPantry(),
        },
        recipes: {
          items: listRecipes(),
        },
        schedules: {
          items: listSchedules(),
        },
      };
    }

    function importWorkspaceBackup(rawInput, mode = "replace") {
      const parsed = typeof rawInput === "string"
        ? JSON.parse(rawInput)
        : rawInput;

      if (!parsed || typeof parsed !== "object") {
        throw new Error("El archivo no contiene un objeto JSON válido.");
      }

      const rawPantry = Array.isArray(parsed.pantry?.items)
        ? parsed.pantry.items
        : Array.isArray(parsed.pantry)
        ? parsed.pantry
        : null;
      const rawRecipes = Array.isArray(parsed.recipes?.items)
        ? parsed.recipes.items
        : Array.isArray(parsed.recipes)
        ? parsed.recipes
        : null;
      const rawSchedules = Array.isArray(parsed.schedules?.items)
        ? parsed.schedules.items
        : Array.isArray(parsed.schedules)
        ? parsed.schedules
        : null;

      if (
        parsed.app !== "EscandalloPro" &&
        !rawPantry &&
        !rawRecipes &&
        !rawSchedules
      ) {
        throw new Error(
          "El archivo no corresponde a una copia de seguridad de EscandalloPro.",
        );
      }

      const incomingPantry = (rawPantry || []).map(normalizePantryRecord);
      const incomingRecipes = (rawRecipes || []).map(normalizeRecipeRecord);
      const incomingSchedules = (rawSchedules || []).map(
        normalizeScheduleRecord,
      );

      if (mode === "replace") {
        if (rawPantry) {
          state.pantry = {
            updatedAt: new Date().toISOString(),
            source: "file",
            sourceName: "backup",
            items: incomingPantry,
          };
        }
        if (rawRecipes) {
          state.recipes = {
            updatedAt: new Date().toISOString(),
            items: incomingRecipes.length > 0
              ? incomingRecipes
              : [createBlankRecipe()],
          };
        }
        if (rawSchedules) {
          state.schedules = {
            updatedAt: new Date().toISOString(),
            items: incomingSchedules.length > 0
              ? incomingSchedules
              : [
                normalizeScheduleRecord({
                  employee: "",
                  horario: createEmptyScheduleArray(),
                }),
              ],
          };
        }
        if (parsed.meta && typeof parsed.meta === "object") {
          if (parsed.meta.activeRecipeId) {
            state.meta.activeRecipeId = parsed.meta.activeRecipeId;
          }
          if (parsed.meta.activeScheduleId) {
            state.meta.activeScheduleId = parsed.meta.activeScheduleId;
          }
        }
      } else {
        if (incomingPantry.length > 0) {
          const pantryKeys = new Set(
            state.pantry.items.map(
              (i) => `${utils.foldText(i.name)}::${utils.normalizeUnit(i.unit)}`,
            ),
          );
          for (const item of incomingPantry) {
            const key = `${utils.foldText(item.name)}::${utils.normalizeUnit(item.unit)}`;
            if (!pantryKeys.has(key)) {
              pantryKeys.add(key);
              state.pantry.items.push(item);
            }
          }
          state.pantry.updatedAt = new Date().toISOString();
        }

        if (incomingRecipes.length > 0) {
          const existingIds = new Set(state.recipes.items.map((r) => r.id));
          for (const rec of incomingRecipes) {
            const toInsert = existingIds.has(rec.id)
              ? { ...rec, id: utils.generateId() }
              : rec;
            existingIds.add(toInsert.id);
            state.recipes.items.push(toInsert);
          }
          state.recipes.updatedAt = new Date().toISOString();
        }

        if (incomingSchedules.length > 0) {
          const existingIds = new Set(state.schedules.items.map((s) => s.id));
          const existingNames = new Set(
            state.schedules.items
              .map((s) => utils.foldText(s.employee))
              .filter(Boolean),
          );
          for (const sched of incomingSchedules) {
            const nameKey = utils.foldText(sched.employee);
            if (nameKey && existingNames.has(nameKey)) continue;
            const toInsert = existingIds.has(sched.id)
              ? { ...sched, id: utils.generateId() }
              : sched;
            existingIds.add(toInsert.id);
            if (nameKey) existingNames.add(nameKey);
            state.schedules.items.push(toInsert);
          }
          state.schedules.updatedAt = new Date().toISOString();
        }
      }

      ensureActiveIds();
      persistPantry();
      persistRecipes();
      persistSchedules();
      persistMeta();

      emit("pantry", getPantry());
      emit("recipes", listRecipes());
      emit("schedules", listSchedules());
      emit("meta", getMeta());

      return {
        pantryCount: state.pantry.items.length,
        recipesCount: state.recipes.items.length,
        schedulesCount: state.schedules.items.length,
      };
    }

    function estimateStorageBytes() {
      if (!storage) return 0;
      let total = 0;
      for (const key of Object.values(KEYS)) {
        try {
          const val = storage.getItem(key);
          if (val) {
            total += new Blob([key, val]).size;
          }
        } catch (_err) {
          // Ignore
        }
      }
      return total;
    }

    function attachStorageSync(win) {
      if (storageSyncBound || !win || typeof win.addEventListener !== "function") {
        return;
      }
      storageSyncBound = true;
      win.addEventListener("storage", (event) => {
        if (!event || !event.key || !Object.values(KEYS).includes(event.key)) {
          return;
        }
        loadFromStorage();
        ensureActiveIds();
        if (event.key === KEYS.pantry) emit("pantry", getPantry());
        else if (event.key === KEYS.recipes) emit("recipes", listRecipes());
        else if (event.key === KEYS.schedules) emit("schedules", listSchedules());
        else if (event.key === KEYS.meta) emit("meta", getMeta());
      });
    }

    return {
      KEYS,
      LEGACY_RECIPE_KEY,
      LEGACY_SCHEDULE_KEY,
      init,
      isInitialized: () => initialized,
      subscribe,
      attachStorageSync,
      getSnapshot,
      getMeta,
      setActiveView,
      getPantry,
      getPantryMeta,
      setPantry,
      upsertPantryItem,
      mergeSeedPantry,
      listRecipes,
      getRecipe,
      getActiveRecipe,
      setActiveRecipe,
      saveRecipe,
      createRecipe,
      duplicateRecipe,
      deleteRecipe,
      listSchedules,
      getSchedule,
      getActiveSchedule,
      setActiveSchedule,
      saveSchedule,
      createSchedule,
      duplicateSchedule,
      deleteSchedule,
      getEmployeeNames,
      exportWorkspaceBackup,
      importWorkspaceBackup,
      estimateStorageBytes,
    };
  }

  const defaultStore = createStore();

  const exported = {
    KEYS,
    LEGACY_RECIPE_KEY,
    LEGACY_SCHEDULE_KEY,
    DAYS,
    createStore,
    normalizePantryRecord,
    normalizeIngredientRecord,
    createBlankRecipe,
    normalizeRecipeRecord,
    normalizeScheduleRecord,
    matchPantryItem,
    findOutdatedIngredients,
    applyPantryUpdatesToRecipe,
    countPantryUsage,
    init: (...args) => defaultStore.init(...args),
    isInitialized: () => defaultStore.isInitialized(),
    subscribe: (...args) => defaultStore.subscribe(...args),
    attachStorageSync: (...args) => defaultStore.attachStorageSync(...args),
    getSnapshot: () => defaultStore.getSnapshot(),
    getMeta: () => defaultStore.getMeta(),
    setActiveView: (...args) => defaultStore.setActiveView(...args),
    getPantry: () => defaultStore.getPantry(),
    getPantryMeta: () => defaultStore.getPantryMeta(),
    setPantry: (...args) => defaultStore.setPantry(...args),
    upsertPantryItem: (...args) => defaultStore.upsertPantryItem(...args),
    mergeSeedPantry: (...args) => defaultStore.mergeSeedPantry(...args),
    listRecipes: () => defaultStore.listRecipes(),
    getRecipe: (...args) => defaultStore.getRecipe(...args),
    getActiveRecipe: () => defaultStore.getActiveRecipe(),
    setActiveRecipe: (...args) => defaultStore.setActiveRecipe(...args),
    saveRecipe: (...args) => defaultStore.saveRecipe(...args),
    createRecipe: (...args) => defaultStore.createRecipe(...args),
    duplicateRecipe: (...args) => defaultStore.duplicateRecipe(...args),
    deleteRecipe: (...args) => defaultStore.deleteRecipe(...args),
    listSchedules: () => defaultStore.listSchedules(),
    getSchedule: (...args) => defaultStore.getSchedule(...args),
    getActiveSchedule: () => defaultStore.getActiveSchedule(),
    setActiveSchedule: (...args) => defaultStore.setActiveSchedule(...args),
    saveSchedule: (...args) => defaultStore.saveSchedule(...args),
    createSchedule: (...args) => defaultStore.createSchedule(...args),
    duplicateSchedule: (...args) => defaultStore.duplicateSchedule(...args),
    deleteSchedule: (...args) => defaultStore.deleteSchedule(...args),
    getEmployeeNames: () => defaultStore.getEmployeeNames(),
    exportWorkspaceBackup: () => defaultStore.exportWorkspaceBackup(),
    importWorkspaceBackup: (...args) =>
      defaultStore.importWorkspaceBackup(...args),
    estimateStorageBytes: () => defaultStore.estimateStorageBytes(),
  };

  root.EP_STORE = exported;

  if (typeof module !== "undefined" && module.exports) {
    module.exports = exported;
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
