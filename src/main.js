/**
 * Punto de entrada principal de la SPA EscandalloPro.
 */
(function (root) {
  "use strict";

  async function fetchSeedPantry() {
    const response = await fetch("./despensa.json", { cache: "no-cache" });
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }
    const parsed = await response.json();
    if (!Array.isArray(parsed)) {
      throw new Error("Formato de despensa.json inválido");
    }
    return parsed;
  }

  async function boot() {
    const store = root.EP_STORE;
    const ui = root.EP_UI;
    const views = root.EP_VIEWS || {};

    if (!store || !ui) {
      console.error("Faltan módulos base EP_STORE o EP_UI.");
      return;
    }

    await store.init({
      fetchPantry: fetchSeedPantry,
      seedPantry: Array.isArray(root.__PANTRY_SEED__)
        ? root.__PANTRY_SEED__
        : [],
      defaultRecipeFactory: views.escandallos?.getDefaultRecipe || null,
    });

    store.attachStorageSync(root);
    ui.initShell(store);

    Object.values(views).forEach((view) => {
      if (view && typeof view.mount === "function") {
        view.mount();
      }
    });

    ui.initRouter(views, store);
  }

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", boot);
    } else {
      boot();
    }
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
