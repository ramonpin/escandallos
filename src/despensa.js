/**
 * DespensaPro - Editor de catálogo despensa.json integrado con localStorage.
 */
(function (root) {
  "use strict";

  const isNode = typeof module !== "undefined" && module.exports &&
    typeof require === "function";

  const utils = isNode ? require("./core/utils.js") : root.EP_UTILS;
  const store = isNode ? require("./core/store.js") : root.EP_STORE;

  function getUi() {
    return root.EP_UI || null;
  }

  const {
    UNITS,
    byId,
    escapeHtml,
    formatNumber,
    formatCurrency,
    roundTo,
    parseLocaleFloat,
    foldText,
    formatTitleCase,
    normalizeUnit,
  } = utils;

  const SUGGESTED_CATEGORIES = [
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
  ];

  const NUMERIC_FIELDS = { grossQty: 3, wastePct: 2, unitPrice: 4 };

  let items = [];
  let visibleEntries = [];
  let currentFileHandle = null;
  let source = "local";
  let sourceName = "";
  let bannerDismissed = false;
  let jsonPanelOpen = false;
  let isMounted = false;
  let isSavingOwnPantry = false;
  let saveTimer = null;

  function showToast(message, type = "success") {
    const ui = getUi();
    if (ui && typeof ui.showToast === "function") {
      ui.showToast(message, type);
    }
  }

  function displayFieldValue(field, value) {
    const decimals = NUMERIC_FIELDS[field];
    return decimals !== undefined
      ? formatNumber(value, decimals)
      : String(value ?? "");
  }

  function normalizeItem(raw) {
    const src = raw && typeof raw === "object" ? raw : {};
    const hasGross = src.grossQty !== undefined && src.grossQty !== null &&
      src.grossQty !== "";
    const hasWaste = src.wastePct !== undefined && src.wastePct !== null &&
      src.wastePct !== "";
    const hasPrice = src.unitPrice !== undefined && src.unitPrice !== null &&
      src.unitPrice !== "";

    return {
      categoria: formatTitleCase(src.categoria),
      name: formatTitleCase(src.name),
      unit: normalizeUnit(src.unit),
      grossQty: hasGross ? parseLocaleFloat(src.grossQty) : 0.1,
      wastePct: hasWaste ? parseLocaleFloat(src.wastePct) : 0,
      unitPrice: hasPrice
        ? roundTo(parseLocaleFloat(src.unitPrice), NUMERIC_FIELDS.unitPrice)
        : 0,
    };
  }

  function toInternalItem(raw) {
    const clean = normalizeItem(raw);
    return {
      id: raw && typeof raw.id === "string" && raw.id.trim()
        ? raw.id.trim()
        : utils.generateId(),
      ...clean,
    };
  }

  function toExportItem(item) {
    return {
      categoria: String(item.categoria ?? "").trim(),
      name: String(item.name ?? "").trim(),
      unit: normalizeUnit(item.unit),
      grossQty: roundTo(parseLocaleFloat(item.grossQty), 3),
      wastePct: roundTo(parseLocaleFloat(item.wastePct), 2),
      unitPrice: roundTo(
        parseLocaleFloat(item.unitPrice),
        NUMERIC_FIELDS.unitPrice,
      ),
    };
  }

  function serializeItems(list) {
    return JSON.stringify(list.map(toExportItem), null, 2);
  }

  function getItemErrors(item) {
    const errors = {};
    const categoria = String(item.categoria ?? "").trim();
    const name = String(item.name ?? "").trim();
    const gross = roundTo(parseLocaleFloat(item.grossQty), 3);
    const waste = roundTo(parseLocaleFloat(item.wastePct), 2);
    const price = parseLocaleFloat(item.unitPrice);

    if (!categoria) errors.categoria = "La categoría es obligatoria.";
    if (!name) errors.name = "El nombre del insumo es obligatorio.";
    if (!UNITS.includes(item.unit)) errors.unit = "Unidad no válida.";
    if (!(Number.isFinite(gross) && gross > 0)) {
      errors.grossQty = "La cantidad bruta debe ser mayor que 0.";
    }
    if (!(Number.isFinite(waste) && waste >= 0 && waste < 100)) {
      errors.wastePct = "La merma debe estar entre 0 y 99,99 %.";
    }
    if (!(Number.isFinite(price) && price >= 0)) {
      errors.unitPrice = "El precio debe ser 0 o mayor.";
    }

    return errors;
  }

  function countFieldErrors(list) {
    return list.reduce(
      (total, item) => total + Object.keys(getItemErrors(item)).length,
      0,
    );
  }

  function countInvalidItems(list) {
    return list.reduce(
      (total, item) =>
        total + (Object.keys(getItemErrors(item)).length > 0 ? 1 : 0),
      0,
    );
  }

  function validateItems(list) {
    let count = 0;
    let first = null;

    list.forEach((item, index) => {
      const errors = getItemErrors(item);
      Object.keys(errors).forEach((field) => {
        count += 1;
        if (!first) first = { index, field, message: errors[field] };
      });
    });

    return { valid: count === 0, count, first };
  }

  function buildValidatedJson(list) {
    const validation = validateItems(list);
    return {
      ...validation,
      content: validation.valid ? serializeItems(list) : null,
    };
  }

  function computeStats(list) {
    const total = list.length;
    const categories = new Set(
      list.map((i) => String(i.categoria ?? "").trim()).filter(Boolean),
    );
    const wasteValues = list.map((i) =>
      Math.max(0, parseLocaleFloat(i.wastePct))
    );
    const priceValues = list.map((i) =>
      Math.max(0, parseLocaleFloat(i.unitPrice))
    );
    const avgWaste = total ? wasteValues.reduce((a, b) => a + b, 0) / total : 0;
    const avgPrice = total ? priceValues.reduce((a, b) => a + b, 0) / total : 0;
    const withWaste = wasteValues.filter((v) => v > 0).length;
    const totalCost = list.reduce((sum, item) => {
      const gross = Math.max(0, parseLocaleFloat(item.grossQty));
      const price = Math.max(0, parseLocaleFloat(item.unitPrice));
      return sum + gross * price;
    }, 0);

    return {
      total,
      categories: categories.size,
      avgWaste,
      avgPrice,
      withWaste,
      totalCost,
    };
  }

  function getCategories() {
    const set = new Set(
      items.map((i) => String(i.categoria ?? "").trim()).filter(Boolean),
    );
    return Array.from(set).sort((a, b) =>
      a.localeCompare(b, "es", { sensitivity: "base" })
    );
  }

  function getSuggestedCategories() {
    const set = new Set([...SUGGESTED_CATEGORIES, ...getCategories()]);
    return Array.from(set).sort((a, b) =>
      a.localeCompare(b, "es", { sensitivity: "base" })
    );
  }

  function canReorderItems() {
    const search = byId("searchInput")?.value.trim() || "";
    const category = byId("categoryFilter")?.value || "";
    const sort = byId("sortSelect")?.value || "custom";
    return !search && !category && sort === "custom";
  }

  function getVisibleEntries() {
    const search = foldText(byId("searchInput")?.value || "");
    const category = byId("categoryFilter")?.value || "";
    const sort = byId("sortSelect")?.value || "custom";

    let entries = items.map((item, index) => ({ item, index }));

    if (search) {
      entries = entries.filter(({ item }) =>
        foldText(item.name).includes(search) ||
        foldText(item.categoria).includes(search)
      );
    }

    if (category) {
      entries = entries.filter(
        ({ item }) => String(item.categoria ?? "").trim() === category,
      );
    }

    const collator = new Intl.Collator("es", {
      sensitivity: "base",
      numeric: true,
    });
    if (sort === "category") {
      entries.sort(
        (a, b) =>
          collator.compare(a.item.categoria, b.item.categoria) ||
          collator.compare(a.item.name, b.item.name),
      );
    } else if (sort === "name") {
      entries.sort((a, b) => collator.compare(a.item.name, b.item.name));
    } else if (sort === "price-desc") {
      entries.sort(
        (a, b) =>
          parseLocaleFloat(b.item.unitPrice) -
          parseLocaleFloat(a.item.unitPrice),
      );
    } else if (sort === "waste-desc") {
      entries.sort(
        (a, b) =>
          parseLocaleFloat(b.item.wastePct) - parseLocaleFloat(a.item.wastePct),
      );
    } else if (sort === "gross-desc") {
      entries.sort(
        (a, b) =>
          parseLocaleFloat(b.item.grossQty) - parseLocaleFloat(a.item.grossQty),
      );
    }

    return entries;
  }

  function refreshCategoryFilterOptions() {
    const select = byId("categoryFilter");
    if (!select) return;
    const current = select.value;
    const categories = getCategories();
    select.innerHTML = '<option value="">Todas las categorías</option>' +
      categories
        .map(
          (cat) =>
            `<option value="${escapeHtml(cat)}">${escapeHtml(cat)}</option>`,
        )
        .join("");
    select.value = categories.includes(current) ? current : "";
  }

  function refreshCategoryDatalist() {
    const datalist = byId("categoryOptions");
    if (!datalist) return;
    datalist.innerHTML = getSuggestedCategories()
      .map((cat) => `<option value="${escapeHtml(cat)}"></option>`)
      .join("");
  }

  function unitOptions(selected) {
    return UNITS.map(
      (unit) =>
        `<option value="${unit}"${
          unit === selected ? " selected" : ""
        }>${unit}</option>`,
    ).join("");
  }

  function fieldBorderClass(invalid) {
    return invalid
      ? "border-rose-500/70 ring-1 ring-rose-500/20"
      : "border-[#3e3c46]";
  }

  function inputClasses(extra, invalid) {
    return `w-full bg-[#141218] border rounded-lg text-[#e6e1e5] placeholder:text-[#79747e] focus:outline-none focus:border-amber-400 transition ${
      fieldBorderClass(invalid)
    } ${extra}`;
  }

  function actionButtons(index, position, total, reorderEnabled) {
    const upDisabled = !reorderEnabled || position === 0;
    const downDisabled = !reorderEnabled || position === total - 1;
    const disabled = "disabled:opacity-30 disabled:cursor-not-allowed";
    return `
      <button type="button" data-action="up" ${
        upDisabled ? "disabled" : ""
      } class="p-1.5 rounded-lg text-[#938f99] hover:text-[#e6e1e5] hover:bg-[#36343b] transition ${disabled}" title="Mover arriba" aria-label="Mover arriba">
        <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 15l7-7 7 7"/></svg>
      </button>
      <button type="button" data-action="down" ${
        downDisabled ? "disabled" : ""
      } class="p-1.5 rounded-lg text-[#938f99] hover:text-[#e6e1e5] hover:bg-[#36343b] transition ${disabled}" title="Mover abajo" aria-label="Mover abajo">
        <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7"/></svg>
      </button>
      <button type="button" data-action="duplicate" class="p-1.5 rounded-lg text-[#938f99] hover:text-[#d0bcff] hover:bg-[#4f378b]/30 transition" title="Duplicar insumo" aria-label="Duplicar insumo">
        <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 7V5a2 2 0 012-2h8a2 2 0 012 2v8a2 2 0 01-2 2h-2M6 9h8a2 2 0 012 2v8a2 2 0 01-2 2H6a2 2 0 01-2-2v-8a2 2 0 012-2z"/></svg>
      </button>
      <button type="button" data-action="delete" class="p-1.5 rounded-lg text-[#938f99] hover:text-rose-300 hover:bg-rose-950/50 transition" title="Eliminar insumo" aria-label="Eliminar insumo">
        <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/></svg>
      </button>`;
  }

  function itemCost(item) {
    return Math.max(0, parseLocaleFloat(item.grossQty)) *
      Math.max(0, parseLocaleFloat(item.unitPrice));
  }

  function renderTableRow(entry, position, total, reorderEnabled, recipesList) {
    const { item, index } = entry;
    const errors = getItemErrors(item);
    const cost = itemCost(item);
    const usageCount = store
      ? store.countPantryUsage(item, recipesList)
      : 0;
    const usageBadge = usageCount > 0
      ? `<span class="mt-1 inline-block text-[10px] font-mono text-[#d0bcff] bg-[#4f378b]/30 border border-[#7c3aed]/40 px-1.5 py-0.5 rounded-md" title="Usado en ${usageCount} escandallo(s)">${usageCount} rec.</span>`
      : "";

    return `
      <tr data-index="${index}" class="hover:bg-[#24222a]/60 transition">
        <td class="py-2.5 pl-4 pr-2 text-center text-[#938f99] font-mono text-xs">${
          position + 1
        }</td>
        <td class="py-2.5 px-2">
          <input type="text" list="categoryOptions" data-field="categoria" value="${
            escapeHtml(item.categoria)
          }" placeholder="Categoría" class="${
            inputClasses("px-2.5 py-2 text-xs", Boolean(errors.categoria))
          }" aria-label="Categoría del insumo ${position + 1}">
        </td>
        <td class="py-2.5 px-2">
          <input type="text" data-field="name" value="${
            escapeHtml(item.name)
          }" placeholder="Nombre del insumo" class="${
            inputClasses("px-2.5 py-2 text-sm font-medium", Boolean(errors.name))
          }" aria-label="Nombre del insumo ${position + 1}">
          ${usageBadge}
        </td>
        <td class="py-2.5 px-2">
          <select data-field="unit" class="${
            inputClasses(
              "px-2 py-2 text-xs text-center font-mono font-semibold",
              Boolean(errors.unit),
            )
          }" aria-label="Unidad del insumo ${position + 1}">
            ${unitOptions(item.unit)}
          </select>
        </td>
        <td class="py-2.5 px-2">
          <input type="text" inputmode="decimal" data-field="grossQty" value="${
            escapeHtml(displayFieldValue("grossQty", item.grossQty))
          }" class="${
            inputClasses(
              "px-2.5 py-2 text-xs text-right font-mono",
              Boolean(errors.grossQty),
            )
          }" aria-label="Cantidad bruta del insumo ${position + 1}">
        </td>
        <td class="py-2.5 px-2">
          <input type="text" inputmode="decimal" data-field="wastePct" value="${
            escapeHtml(displayFieldValue("wastePct", item.wastePct))
          }" class="${
            inputClasses(
              "px-2.5 py-2 text-xs text-right font-mono",
              Boolean(errors.wastePct),
            )
          }" aria-label="Merma del insumo ${position + 1}">
        </td>
        <td class="py-2.5 px-2">
          <input type="text" inputmode="decimal" data-field="unitPrice" value="${
            escapeHtml(displayFieldValue("unitPrice", item.unitPrice))
          }" class="${
            inputClasses(
              "px-2.5 py-2 text-xs text-right font-mono",
              Boolean(errors.unitPrice),
            )
          }" aria-label="Precio por unidad del insumo ${position + 1}">
        </td>
        <td class="py-2.5 px-3 text-right">
          <span data-cost class="font-mono text-xs font-semibold text-amber-300">${
            formatCurrency(cost)
          }</span>
        </td>
        <td class="py-2.5 pl-1 pr-3">
          <div class="flex items-center justify-center gap-0.5">${
            actionButtons(index, position, total, reorderEnabled)
          }</div>
        </td>
      </tr>`;
  }

  function renderMobileCard(entry, position, total, reorderEnabled, recipesList) {
    const { item, index } = entry;
    const errors = getItemErrors(item);
    const cost = itemCost(item);
    const usageCount = store
      ? store.countPantryUsage(item, recipesList)
      : 0;
    const usageBadge = usageCount > 0
      ? `<span class="text-[10px] font-mono text-[#d0bcff] bg-[#4f378b]/30 border border-[#7c3aed]/40 px-1.5 py-0.5 rounded-md">${usageCount} rec.</span>`
      : "";

    return `
      <article data-index="${index}" class="p-4 space-y-3">
        <div class="flex items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            <span class="text-[10px] font-mono uppercase tracking-wider text-[#938f99]">Insumo ${
              position + 1
            }</span>
            ${usageBadge}
          </div>
          <div class="flex items-center gap-0.5">${
            actionButtons(index, position, total, reorderEnabled)
          }</div>
        </div>
        <div class="grid grid-cols-1 gap-2.5">
          <div>
            <label class="block text-[10px] font-bold text-[#938f99] uppercase tracking-wider mb-1">Categoría</label>
            <input type="text" list="categoryOptions" data-field="categoria" value="${
              escapeHtml(item.categoria)
            }" placeholder="Categoría" class="${
              inputClasses("px-3 py-2.5 text-sm", Boolean(errors.categoria))
            }">
          </div>
          <div>
            <label class="block text-[10px] font-bold text-[#938f99] uppercase tracking-wider mb-1">Insumo / Producto</label>
            <input type="text" data-field="name" value="${
              escapeHtml(item.name)
            }" placeholder="Nombre del insumo" class="${
              inputClasses("px-3 py-2.5 text-sm font-semibold", Boolean(errors.name))
            }">
          </div>
        </div>
        <div class="grid grid-cols-2 gap-2.5">
          <div>
            <label class="block text-[10px] font-bold text-[#938f99] uppercase tracking-wider mb-1">Unidad</label>
            <select data-field="unit" class="${
              inputClasses(
                "px-3 py-2.5 text-sm text-center font-mono font-semibold",
                Boolean(errors.unit),
              )
            }">
              ${unitOptions(item.unit)}
            </select>
          </div>
          <div>
            <label class="block text-[10px] font-bold text-[#938f99] uppercase tracking-wider mb-1">Cant. Bruta</label>
            <input type="text" inputmode="decimal" data-field="grossQty" value="${
              escapeHtml(displayFieldValue("grossQty", item.grossQty))
            }" class="${
              inputClasses(
                "px-3 py-2.5 text-sm text-right font-mono",
                Boolean(errors.grossQty),
              )
            }">
          </div>
          <div>
            <label class="block text-[10px] font-bold text-[#938f99] uppercase tracking-wider mb-1">Merma %</label>
            <input type="text" inputmode="decimal" data-field="wastePct" value="${
              escapeHtml(displayFieldValue("wastePct", item.wastePct))
            }" class="${
              inputClasses(
                "px-3 py-2.5 text-sm text-right font-mono",
                Boolean(errors.wastePct),
              )
            }">
          </div>
          <div>
            <label class="block text-[10px] font-bold text-[#938f99] uppercase tracking-wider mb-1">Precio / Ud</label>
            <input type="text" inputmode="decimal" data-field="unitPrice" value="${
              escapeHtml(displayFieldValue("unitPrice", item.unitPrice))
            }" class="${
              inputClasses(
                "px-3 py-2.5 text-sm text-right font-mono",
                Boolean(errors.unitPrice),
              )
            }">
          </div>
        </div>
        <div class="flex items-center justify-between pt-2 border-t border-[#2d2b35]">
          <span class="text-[10px] font-bold text-[#938f99] uppercase tracking-wider">Coste de referencia</span>
          <span data-cost class="font-mono text-sm font-bold text-amber-300">${
            formatCurrency(cost)
          }</span>
        </div>
      </article>`;
  }

  function emptyTableRow() {
    return `
      <tr>
        <td colspan="9" class="px-6 py-12 text-center">
          <div class="flex flex-col items-center gap-3 text-[#938f99]">
            <svg class="w-10 h-10 text-[#49454f]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M20 13V6a2 2 0 00-2-2H6a2 2 0 00-2 2v7m16 0v5a2 2 0 01-2 2H6a2 2 0 01-2-2v-5m16 0h-2.586a1 1 0 00-.707.293l-2.414 2.414a1 1 0 01-.707.293h-3.172a1 1 0 01-.707-.293l-2.414-2.414A1 1 0 006.586 13H4"/>
            </svg>
            <p class="text-sm font-medium text-[#cac4d0]">No hay insumos que coincidan</p>
            <p class="text-xs">Ajusta la búsqueda o los filtros, o crea un insumo nuevo.</p>
            <button type="button" data-action="add" class="mt-1 bg-amber-500 hover:bg-amber-400 text-[#2a1700] text-xs font-bold px-4 py-2.5 rounded-xl transition">Nuevo insumo</button>
          </div>
        </td>
      </tr>`;
  }

  function emptyMobileCard() {
    return `
      <div class="px-6 py-12 text-center">
        <div class="flex flex-col items-center gap-3 text-[#938f99]">
          <svg class="w-10 h-10 text-[#49454f]" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M20 13V6a2 2 0 00-2-2H6a2 2 0 00-2 2v7m16 0v5a2 2 0 01-2 2H6a2 2 0 01-2-2v-5m16 0h-2.586a1 1 0 00-.707.293l-2.414 2.414a1 1 0 01-.707.293h-3.172a1 1 0 01-.707-.293l-2.414-2.414A1 1 0 006.586 13H4"/>
          </svg>
          <p class="text-sm font-medium text-[#cac4d0]">No hay insumos que coincidan</p>
          <p class="text-xs">Ajusta la búsqueda o los filtros, o crea un insumo nuevo.</p>
          <button type="button" data-action="add" class="mt-1 bg-amber-500 hover:bg-amber-400 text-[#2a1700] text-xs font-bold px-4 py-2.5 rounded-xl transition">Nuevo insumo</button>
        </div>
      </div>`;
  }

  function renderGrid() {
    visibleEntries = getVisibleEntries();
    const reorderEnabled = canReorderItems();
    const tableBody = byId("pantryTableBody");
    const mobileList = byId("pantryMobileList");
    const recipesList = store ? store.listRecipes() : [];

    if (tableBody) {
      tableBody.innerHTML = visibleEntries.length
        ? visibleEntries
          .map((entry, position) =>
            renderTableRow(
              entry,
              position,
              visibleEntries.length,
              reorderEnabled,
              recipesList,
            )
          )
          .join("")
        : emptyTableRow();
    }

    if (mobileList) {
      mobileList.innerHTML = visibleEntries.length
        ? visibleEntries
          .map((entry, position) =>
            renderMobileCard(
              entry,
              position,
              visibleEntries.length,
              reorderEnabled,
              recipesList,
            )
          )
          .join("")
        : emptyMobileCard();
    }
  }

  function updateSourceBadge() {
    const badge = byId("sourceBadge");
    if (!badge) return;
    let label = "Local";
    let title = "Despensa guardada en localStorage del navegador.";
    if (source === "server") {
      label = "Catálogo base";
      title = "Sincronizada desde ./despensa.json y guardada en este dispositivo.";
    } else if (source === "embedded") {
      label = "Incluida";
      title = "Cargada desde la semilla incluida y guardada en este dispositivo.";
    } else if (source === "file") {
      label = "Archivo";
      title = sourceName
        ? `Importada desde ${sourceName} y guardada en este dispositivo.`
        : "Importada desde archivo local.";
    }
    badge.textContent = label;
    badge.title = title;
  }

  function updateSourceBanner() {
    const banner = byId("sourceBanner");
    if (!banner) return;
    if (
      bannerDismissed ||
      typeof window === "undefined" ||
      window.location.protocol !== "file:" ||
      source !== "embedded"
    ) {
      banner.classList.add("hidden");
      return;
    }
    banner.classList.remove("hidden");
    const textEl = byId("sourceBannerText");
    if (textEl) {
      textEl.textContent =
        "Modo sin servidor (file://): tus cambios se guardan automáticamente en este navegador. Si deseas actualizar el repositorio, exporta despensa.json.";
    }
  }

  function updateDerived() {
    const stats = computeStats(items);
    const validation = validateItems(items);
    const json = serializeItems(items);
    const search = byId("searchInput")?.value.trim() || "";
    const category = byId("categoryFilter")?.value || "";
    const sort = byId("sortSelect")?.value || "custom";

    if (!byId("kpiTotalItems")) return;

    byId("kpiTotalItems").textContent = String(stats.total);
    byId("kpiCategories").textContent = String(stats.categories);
    byId("kpiAvgWaste").textContent = `${formatNumber(stats.avgWaste, 1)}%`;
    byId("kpiWasteHint").textContent = `${stats.withWaste} insumo${
      stats.withWaste === 1 ? "" : "s"
    } con merma`;
    byId("kpiAvgPrice").textContent = formatCurrency(stats.avgPrice);

    byId("footerVisibleCount").textContent =
      `${visibleEntries.length} / ${items.length}`;
    byId("footerTotalCost").textContent = formatCurrency(stats.totalCost);

    const errorEl = byId("footerErrorCount");
    errorEl.textContent = validation.count === 0
      ? "0 errores"
      : `${validation.count} error${validation.count === 1 ? "" : "es"}`;
    errorEl.classList.toggle("text-emerald-400", validation.count === 0);
    errorEl.classList.toggle("bg-emerald-950/50", validation.count === 0);
    errorEl.classList.toggle("border-emerald-700/30", validation.count === 0);
    errorEl.classList.toggle("text-rose-300", validation.count > 0);
    errorEl.classList.toggle("bg-rose-950/50", validation.count > 0);
    errorEl.classList.toggle("border-rose-700/30", validation.count > 0);

    const dirtyBadge = byId("dirtyBadge");
    if (dirtyBadge) {
      dirtyBadge.textContent = "Guardado local";
    }

    byId("btnClearFilters")?.classList.toggle(
      "hidden",
      !(search || category || sort !== "custom"),
    );

    byId("jsonPreview").textContent = json;
    const bytes = new Blob([json]).size;
    byId("jsonMeta").textContent = `${items.length} insumo${
      items.length === 1 ? "" : "s"
    } · ${(bytes / 1024).toFixed(1)} KB`;

    updateSourceBadge();
    updateSourceBanner();
  }

  function setFieldValidity(el, invalid, message) {
    if (!el) return;
    el.classList.toggle("border-rose-500/70", invalid);
    el.classList.toggle("ring-1", invalid);
    el.classList.toggle("ring-rose-500/20", invalid);
    el.classList.toggle("border-[#3e3c46]", !invalid);
    el.setAttribute("aria-invalid", invalid ? "true" : "false");
    if (invalid && message) el.title = message;
    else el.removeAttribute("title");
  }

  function refreshRowValidity(index) {
    const item = items[index];
    if (!item) return;
    const errors = getItemErrors(item);
    document.querySelectorAll(`#view-despensa [data-index="${index}"]`).forEach(
      (row) => {
        row.querySelectorAll("[data-field]").forEach((el) => {
          const field = el.dataset.field;
          setFieldValidity(el, Boolean(errors[field]), errors[field]);
        });
      },
    );
  }

  function refreshRowCost(index) {
    const item = items[index];
    if (!item) return;
    const cost = formatCurrency(itemCost(item));
    document
      .querySelectorAll(`#view-despensa [data-index="${index}"] [data-cost]`)
      .forEach((el) => {
        el.textContent = cost;
      });
  }

  function persistPantry({ immediate = false, meta = {} } = {}) {
    if (!store) return;
    const write = () => {
      isSavingOwnPantry = true;
      try {
        items = store.setPantry(items, {
          source: meta.source || source || "local",
          sourceName: meta.sourceName !== undefined
            ? meta.sourceName
            : sourceName,
        });
      } finally {
        isSavingOwnPantry = false;
      }
    };

    if (immediate) {
      clearTimeout(saveTimer);
      saveTimer = null;
      write();
      return;
    }
    clearTimeout(saveTimer);
    saveTimer = setTimeout(write, 160);
  }

  function renderAll() {
    refreshCategoryFilterOptions();
    refreshCategoryDatalist();
    renderGrid();
    updateDerived();
  }

  async function reloadFromSeedCatalog() {
    if (!store) return;
    let seedData = null;
    let fromServer = false;

    try {
      const response = await fetch("./despensa.json", { cache: "no-cache" });
      if (response.ok) {
        const parsed = await response.json();
        if (Array.isArray(parsed)) {
          seedData = parsed;
          fromServer = true;
        }
      }
    } catch (_err) {
      // Fallback to embedded seed
    }

    if (!seedData) {
      seedData = Array.isArray(window.__PANTRY_SEED__)
        ? window.__PANTRY_SEED__
        : [];
    }

    const applyReload = (mode) => {
      isSavingOwnPantry = true;
      let result;
      try {
        result = store.mergeSeedPantry(
          seedData,
          mode,
          fromServer ? "server" : "embedded",
        );
      } finally {
        isSavingOwnPantry = false;
      }
      items = store.getPantry();
      source = fromServer ? "server" : "embedded";
      sourceName = "";
      currentFileHandle = null;
      bannerDismissed = false;
      if (byId("searchInput")) byId("searchInput").value = "";
      if (byId("categoryFilter")) byId("categoryFilter").value = "";
      if (byId("sortSelect")) byId("sortSelect").value = "custom";
      renderAll();

      if (mode === "merge") {
        showToast(
          result.added > 0
            ? `Se añadieron ${result.added} insumos nuevos del catálogo base.`
            : "Tu despensa ya incluye todos los insumos del catálogo base.",
        );
      } else {
        showToast(
          `Catálogo restablecido (${result.total} insumos).`,
          fromServer ? "success" : "warning",
        );
      }
    };

    const ui = getUi();
    if (ui) {
      ui.askChoice(
        {
          title: "Recargar catálogo base (despensa.json)",
          message:
            "Puedes añadir solo los insumos nuevos conservando tus precios editados, o reemplazar toda la despensa por el catálogo base.",
          primaryLabel: "Combinar novedades",
          secondaryLabel: "Reemplazar todo",
          secondaryDanger: true,
        },
        (choice) => {
          applyReload(choice === "primary" ? "merge" : "replace");
        },
      );
    } else {
      applyReload("replace");
    }
  }

  function importJsonText(text, filename) {
    let parsed;
    try {
      parsed = JSON.parse(text);
    } catch (_err) {
      showToast("El archivo no contiene un JSON válido.", "warning");
      return false;
    }

    if (!Array.isArray(parsed)) {
      showToast("El JSON debe ser un array de insumos.", "warning");
      return false;
    }

    items = parsed.map(toInternalItem);
    source = "file";
    sourceName = filename || "";
    bannerDismissed = true;

    if (byId("searchInput")) byId("searchInput").value = "";
    if (byId("categoryFilter")) byId("categoryFilter").value = "";
    if (byId("sortSelect")) byId("sortSelect").value = "custom";

    persistPantry({
      immediate: true,
      meta: { source: "file", sourceName: filename || "" },
    });
    renderAll();

    const invalidCount = countInvalidItems(items);
    if (invalidCount > 0) {
      showToast(
        `Se importaron ${items.length} insumo${
          items.length === 1 ? "" : "s"
        } (${invalidCount} con campos por revisar).`,
        "warning",
      );
    } else {
      showToast(
        `Se importaron ${items.length} insumo${
          items.length === 1 ? "" : "s"
        } desde "${filename || "el archivo"}".`,
        "success",
      );
    }
    return true;
  }

  async function openJsonFile() {
    const isFileOrigin = typeof window !== "undefined" &&
      window.location.protocol === "file:";

    if (
      !isFileOrigin &&
      typeof window.showOpenFilePicker === "function" &&
      window.isSecureContext
    ) {
      try {
        const [handle] = await window.showOpenFilePicker({
          multiple: false,
          types: [
            {
              description: "Despensa EscandalloPro (*.json)",
              accept: { "application/json": [".json"] },
            },
          ],
        });
        if (!handle) return;
        const file = await handle.getFile();
        const text = await file.text();
        if (importJsonText(text, file.name)) {
          currentFileHandle = handle;
        }
        return;
      } catch (err) {
        if (err.name === "AbortError") return;
      }
    }

    byId("jsonFileInput")?.click();
  }

  async function onFileInputChange(event) {
    const file = event.target.files && event.target.files[0];
    event.target.value = "";
    if (!file) return;
    try {
      const text = await file.text();
      if (importJsonText(text, file.name)) {
        currentFileHandle = null;
      }
    } catch (_err) {
      showToast("No se pudo leer el archivo seleccionado.", "warning");
    }
  }

  function focusFirstError(first) {
    if (!first) return;
    const isDesktop = typeof window !== "undefined" && window.innerWidth >= 768;
    const rootSelector = isDesktop ? "#pantryTableBody" : "#pantryMobileList";
    let el = document.querySelector(
      `${rootSelector} [data-index="${first.index}"] [data-field="${first.field}"]`,
    );
    if (!el) {
      clearFilters();
      el = document.querySelector(
        `${rootSelector} [data-index="${first.index}"] [data-field="${first.field}"]`,
      );
    }
    if (el) {
      el.focus();
      el.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }

  async function saveJsonFile() {
    const { valid, content, count, first } = buildValidatedJson(items);

    if (!valid) {
      showToast(
        `Hay ${count} campo${
          count === 1 ? "" : "s"
        } por corregir antes de exportar.`,
        "warning",
      );
      focusFirstError(first);
      return;
    }

    const res = await utils.saveTextFile({
      content,
      filename: "despensa.json",
      mime: "application/json",
      description: "Despensa EscandalloPro (*.json)",
      extensions: [".json"],
      existingHandle: currentFileHandle,
    });

    if (!res.saved) return;
    if (res.handle) currentFileHandle = res.handle;

    if (res.method === "overwrite" || res.method === "picker") {
      source = "file";
      sourceName = res.name;
      updateDerived();
      showToast(`"${res.name}" guardado correctamente.`, "success");
    } else {
      updateDerived();
      showToast(
        "despensa.json descargado. Sustitúyelo en src/ si quieres publicarlo en GitHub Pages.",
        "success",
      );
    }
  }

  async function copyJson() {
    const { valid, content, count, first } = buildValidatedJson(items);

    if (!valid) {
      showToast(
        `Hay ${count} campo${
          count === 1 ? "" : "s"
        } por corregir antes de copiar.`,
        "warning",
      );
      focusFirstError(first);
      return;
    }

    const ok = await utils.copyTextToClipboard(content);
    if (ok) {
      showToast("JSON copiado al portapapeles.", "success");
    } else {
      showToast(
        "No se pudo copiar automáticamente. Usa la vista previa para copiarlo manualmente.",
        "warning",
      );
    }
  }

  function focusItem(index, field = "name") {
    requestAnimationFrame(() => {
      const isDesktop = typeof window !== "undefined" &&
        window.innerWidth >= 768;
      const rootSelector = isDesktop ? "#pantryTableBody" : "#pantryMobileList";
      const el = document.querySelector(
        `${rootSelector} [data-index="${index}"] [data-field="${field}"]`,
      );
      if (el) {
        el.focus();
        el.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    });
  }

  function addItem() {
    items.push({
      id: utils.generateId(),
      categoria: "",
      name: "",
      unit: "kg",
      grossQty: 0.1,
      wastePct: 0,
      unitPrice: 0,
    });
    source = "local";

    if (byId("searchInput")) byId("searchInput").value = "";
    if (byId("categoryFilter")) byId("categoryFilter").value = "";
    if (byId("sortSelect")) byId("sortSelect").value = "custom";

    persistPantry({ immediate: true, meta: { source: "local" } });
    renderAll();
    focusItem(items.length - 1, "categoria");
    showToast(
      "Nuevo insumo añadido. Indica su categoría, nombre y datos.",
      "success",
    );
  }

  function duplicateItem(index) {
    const original = items[index];
    if (!original) return;
    items.splice(index + 1, 0, {
      id: utils.generateId(),
      categoria: original.categoria,
      name: original.name ? `${original.name} (copia)` : "",
      unit: original.unit,
      grossQty: original.grossQty,
      wastePct: original.wastePct,
      unitPrice: original.unitPrice,
    });
    source = "local";
    persistPantry({ immediate: true, meta: { source: "local" } });
    renderAll();
    focusItem(index + 1, "name");
    showToast("Insumo duplicado.", "success");
  }

  function deleteItem(index) {
    const item = items[index];
    if (!item) return;
    items.splice(index, 1);
    source = "local";
    persistPantry({ immediate: true, meta: { source: "local" } });
    renderAll();
    showToast(`Insumo "${item.name || "sin nombre"}" eliminado.`, "success");
  }

  function moveItem(index, direction) {
    const target = index + direction;
    if (target < 0 || target >= items.length) return;
    const tmp = items[index];
    items[index] = items[target];
    items[target] = tmp;
    source = "local";
    persistPantry({ immediate: true, meta: { source: "local" } });
    renderAll();
  }

  function clearFilters() {
    if (byId("searchInput")) byId("searchInput").value = "";
    if (byId("categoryFilter")) byId("categoryFilter").value = "";
    if (byId("sortSelect")) byId("sortSelect").value = "custom";
    renderGrid();
    updateDerived();
  }

  function updateItemFromElement(el, immediate = false) {
    const row = el.closest("[data-index]");
    if (!row) return;
    const index = Number(row.dataset.index);
    const item = items[index];
    if (!item) return;

    const field = el.dataset.field;
    if (!field) return;

    item[field] = NUMERIC_FIELDS[field] !== undefined
      ? parseLocaleFloat(el.value)
      : el.value;

    source = "local";
    refreshRowValidity(index);
    refreshRowCost(index);
    updateDerived();
    persistPantry({ immediate, meta: { source: "local" } });
  }

  function onGridInput(event) {
    const el = event.target.closest("[data-field]");
    if (!el) return;
    updateItemFromElement(el, false);
  }

  function onGridChange(event) {
    const el = event.target.closest("[data-field]");
    if (!el) return;
    const field = el.dataset.field;
    if (field === "name" || field === "categoria") {
      el.value = formatTitleCase(el.value);
    }
    updateItemFromElement(el, true);
    if (field === "categoria") {
      refreshCategoryDatalist();
      refreshCategoryFilterOptions();
    } else if (NUMERIC_FIELDS[field] !== undefined) {
      const row = el.closest("[data-index]");
      const item = row ? items[Number(row.dataset.index)] : null;
      if (item) el.value = displayFieldValue(field, item[field]);
    }
  }

  function onGridFocusOut(event) {
    const el = event.target.closest("[data-field]");
    if (!el) return;
    const row = el.closest("[data-index]");
    if (!row) return;
    const index = Number(row.dataset.index);
    const item = items[index];
    if (!item) return;
    const field = el.dataset.field;

    if (NUMERIC_FIELDS[field] !== undefined) {
      const value = roundTo(parseLocaleFloat(el.value), NUMERIC_FIELDS[field]);
      item[field] = value;
      el.value = displayFieldValue(field, value);
    } else if (field === "name" || field === "categoria") {
      const value = formatTitleCase(el.value);
      item[field] = value;
      el.value = value;
      if (field === "categoria") {
        refreshCategoryDatalist();
        refreshCategoryFilterOptions();
      }
    }

    refreshRowValidity(index);
    refreshRowCost(index);
    updateDerived();
    persistPantry({ immediate: true, meta: { source: "local" } });
  }

  function onGridClick(event) {
    const button = event.target.closest("button[data-action]");
    if (!button) return;

    const action = button.dataset.action;
    const row = button.closest("[data-index]");
    const index = row ? Number(row.dataset.index) : -1;

    if (action === "add") {
      addItem();
      return;
    }
    if (action === "clear-filters") {
      clearFilters();
      return;
    }
    if (index < 0 || !items[index]) return;

    if (action === "up") moveItem(index, -1);
    else if (action === "down") moveItem(index, 1);
    else if (action === "duplicate") duplicateItem(index);
    else if (action === "delete") deleteItem(index);
  }

  function toggleJsonPanel() {
    jsonPanelOpen = !jsonPanelOpen;
    const panel = byId("jsonPanel");
    const chevron = byId("jsonChevron");
    const button = byId("btnToggleJson");
    const label = byId("jsonToggleLabel");
    if (jsonPanelOpen) {
      panel?.classList.remove("hidden");
      chevron?.classList.add("rotate-180");
      if (label) label.textContent = "Ocultar";
      button?.setAttribute("aria-expanded", "true");
    } else {
      panel?.classList.add("hidden");
      chevron?.classList.remove("rotate-180");
      if (label) label.textContent = "Mostrar";
      button?.setAttribute("aria-expanded", "false");
    }
  }

  function bindGridEvents(container) {
    if (!container) return;
    container.addEventListener("input", onGridInput);
    container.addEventListener("change", onGridChange);
    container.addEventListener("focusout", onGridFocusOut);
    container.addEventListener("click", onGridClick);
  }

  function mount() {
    if (isMounted) return;
    isMounted = true;

    bindGridEvents(byId("pantryTableBody"));
    bindGridEvents(byId("pantryMobileList"));

    ["btnAddItem", "btnMobileAdd"].forEach((id) =>
      byId(id)?.addEventListener("click", addItem)
    );
    ["btnOpenJsonHeader", "btnMobileOpen"].forEach((id) =>
      byId(id)?.addEventListener("click", openJsonFile)
    );
    ["btnSaveJsonHeader", "btnMobileSave"].forEach((id) =>
      byId(id)?.addEventListener("click", saveJsonFile)
    );
    ["btnCopyJsonHeader", "btnCopyJsonPanel", "btnMobileCopy"].forEach((id) =>
      byId(id)?.addEventListener("click", copyJson)
    );
    byId("btnReloadSourceHeader")?.addEventListener(
      "click",
      reloadFromSeedCatalog,
    );

    byId("searchInput")?.addEventListener("input", () => {
      renderGrid();
      updateDerived();
    });
    byId("categoryFilter")?.addEventListener("change", () => {
      renderGrid();
      updateDerived();
    });
    byId("sortSelect")?.addEventListener("change", () => {
      renderGrid();
      updateDerived();
    });
    byId("btnClearFilters")?.addEventListener("click", clearFilters);
    byId("btnToggleJson")?.addEventListener("click", toggleJsonPanel);
    byId("btnDismissBanner")?.addEventListener("click", () => {
      bannerDismissed = true;
      updateSourceBanner();
    });
    byId("jsonFileInput")?.addEventListener("change", onFileInputChange);

    document.addEventListener("keydown", (event) => {
      const ui = getUi();
      if (ui && ui.getActiveView() !== "despensa") return;
      const isMod = event.metaKey || event.ctrlKey;
      if (isMod && event.key.toLowerCase() === "s") {
        event.preventDefault();
        saveJsonFile();
      } else if (isMod && event.key.toLowerCase() === "k") {
        event.preventDefault();
        byId("searchInput")?.focus();
      }
    });

    if (store) {
      const meta = store.getPantryMeta();
      source = meta.source || "local";
      sourceName = meta.sourceName || "";
      items = store.getPantry();

      store.subscribe("pantry", (nextItems) => {
        if (isSavingOwnPantry) return;
        const pMeta = store.getPantryMeta();
        source = pMeta.source || "local";
        sourceName = pMeta.sourceName || "";
        items = nextItems;
        renderAll();
      });

      store.subscribe("recipes", () => {
        const ui = getUi();
        if (!ui || ui.getActiveView() === "despensa") {
          renderGrid();
        }
      });
    }

    renderAll();
  }

  function onActivate() {
    if (!store) return;
    items = store.getPantry();
    const meta = store.getPantryMeta();
    source = meta.source || "local";
    sourceName = meta.sourceName || "";
    renderAll();
  }

  function onDeactivate() {
    if (saveTimer) {
      persistPantry({ immediate: true });
    }
  }

  root.EP_VIEWS = root.EP_VIEWS || {};
  root.EP_VIEWS.despensa = {
    mount,
    onActivate,
    onDeactivate,
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = {
      UNITS,
      SUGGESTED_CATEGORIES,
      parseLocaleFloat,
      foldText,
      normalizeUnit,
      normalizeItem,
      toExportItem,
      serializeItems,
      getItemErrors,
      countFieldErrors,
      countInvalidItems,
      validateItems,
      buildValidatedJson,
      computeStats,
      roundTo,
      formatNumber,
      displayFieldValue,
      formatTitleCase,
    };
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
