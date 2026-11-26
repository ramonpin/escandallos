/**
 * Cascarón UI compartido para la SPA EscandalloPro:
 * - Notificaciones toast
 * - Modal de confirmación / elección reutilizable
 * - Router por hash (#escandallos | #despensa | #horarios)
 * - Badges de navegación y modal de copia de seguridad global
 */
(function (root) {
  "use strict";

  const utils =
    typeof module !== "undefined" && module.exports && typeof require === "function"
      ? require("./utils.js")
      : root.EP_UTILS;

  const VALID_VIEWS = ["escandallos", "despensa", "horarios"];

  const VIEW_TITLES = {
    escandallos: "EscandalloPro | Gestión Culinaria & Obsidian",
    despensa: "EscandalloPro | Catálogo de Despensa",
    horarios: "EscandalloPro | Horarios Semanales del Equipo",
  };

  let activeView = "escandallos";
  let pendingPrimary = null;
  let pendingSecondary = null;
  let storeRef = null;
  let viewsRef = {};
  let pendingBackupMode = "merge";

  function byId(id) {
    return utils.byId(id);
  }

  function showToast(message, type = "success") {
    const container = byId("toastContainer");
    if (!container) return;

    const toast = document.createElement("div");
    const bgClass = type === "success"
      ? "bg-[#2b2930] text-[#f3eff4] border-[#d0bcff]"
      : "bg-[#382210] text-amber-100 border-amber-400";

    toast.className =
      `pointer-events-auto flex items-center gap-2.5 px-4 py-3 rounded-xl shadow-2xl border-l-4 text-xs sm:text-sm font-medium transition-all duration-300 ${bgClass}`;
    toast.innerHTML = `
      <span class="text-base">${type === "success" ? "✨" : "⚠️"}</span>
      <span>${utils.escapeHtml(message)}</span>
    `;
    container.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = "0";
      toast.style.transform = "translateY(8px)";
      setTimeout(() => toast.remove(), 300);
    }, 3400);
  }

  function closeConfirm() {
    const modal = byId("confirmModal");
    if (!modal) return;
    modal.classList.add("hidden");
    modal.classList.remove("flex");
    pendingPrimary = null;
    pendingSecondary = null;
  }

  function openModal({
    title,
    message,
    confirmLabel = "Continuar",
    secondaryLabel = "",
    cancelLabel = "Cancelar",
    danger = false,
    secondaryDanger = false,
  }, onPrimary, onSecondary = null) {
    const modal = byId("confirmModal");
    if (!modal) {
      if (typeof onPrimary === "function") onPrimary();
      return;
    }

    pendingPrimary = onPrimary;
    pendingSecondary = onSecondary;

    byId("confirmTitle").textContent = title;
    byId("confirmMessage").textContent = message;

    const icon = byId("confirmIcon");
    if (icon) {
      icon.className = danger
        ? "w-10 h-10 rounded-xl bg-rose-950/70 text-rose-400 flex items-center justify-center shrink-0 border border-rose-800/40"
        : "w-10 h-10 rounded-xl bg-amber-950/70 text-amber-400 flex items-center justify-center shrink-0 border border-amber-800/40";
    }

    const cancelBtn = byId("btnConfirmCancel");
    if (cancelBtn) cancelBtn.textContent = cancelLabel;

    const okBtn = byId("btnConfirmOk");
    if (okBtn) {
      okBtn.textContent = confirmLabel;
      okBtn.className = danger
        ? "px-4 py-2 rounded-xl text-xs font-bold bg-rose-600 hover:bg-rose-500 text-white shadow-sm transition"
        : "px-4 py-2 rounded-xl text-xs font-bold bg-amber-500 hover:bg-amber-400 text-[#2a1700] shadow-sm transition";
    }

    const secBtn = byId("btnConfirmSecondary");
    if (secBtn) {
      if (secondaryLabel && typeof onSecondary === "function") {
        secBtn.textContent = secondaryLabel;
        secBtn.classList.remove("hidden");
        secBtn.className = secondaryDanger
          ? "px-4 py-2 rounded-xl text-xs font-bold bg-rose-950/80 hover:bg-rose-900 text-rose-200 border border-rose-700/60 transition"
          : "px-4 py-2 rounded-xl text-xs font-semibold bg-[#2b2930] hover:bg-[#36343b] text-[#e6e1e5] border border-[#3e3c46] transition";
      } else {
        secBtn.classList.add("hidden");
      }
    }

    modal.classList.remove("hidden");
    modal.classList.add("flex");
    setTimeout(() => okBtn?.focus(), 0);
  }

  function askConfirm(options, callback) {
    openModal(options, callback, null);
  }

  function askChoice(options, onChoice) {
    openModal(
      {
        title: options.title,
        message: options.message,
        confirmLabel: options.primaryLabel || "Combinar",
        secondaryLabel: options.secondaryLabel || "Reemplazar",
        cancelLabel: options.cancelLabel || "Cancelar",
        danger: Boolean(options.primaryDanger),
        secondaryDanger: Boolean(options.secondaryDanger),
      },
      () => onChoice("primary"),
      () => onChoice("secondary"),
    );
  }

  function updateNavBadges() {
    if (!storeRef) return;
    const recipesCount = storeRef.listRecipes().length;
    const pantryCount = storeRef.getPantry().length;
    const schedulesCount = storeRef.listSchedules().length;

    const map = {
      navBadgeEscandallos: recipesCount,
      navBadgeDespensa: pantryCount,
      navBadgeHorarios: schedulesCount,
    };
    Object.entries(map).forEach(([id, count]) => {
      const el = byId(id);
      if (el) el.textContent = String(count);
    });
  }

  function updateBackupModalStats() {
    if (!storeRef) return;
    const recipes = storeRef.listRecipes();
    const pantry = storeRef.getPantry();
    const schedules = storeRef.listSchedules();
    const bytes = storeRef.estimateStorageBytes();

    const elRecipes = byId("backupStatRecipes");
    const elPantry = byId("backupStatPantry");
    const elSchedules = byId("backupStatSchedules");
    const elSize = byId("backupStatStorage");

    if (elRecipes) elRecipes.textContent = String(recipes.length);
    if (elPantry) elPantry.textContent = String(pantry.length);
    if (elSchedules) elSchedules.textContent = String(schedules.length);
    if (elSize) {
      elSize.textContent = `${utils.formatNumber(bytes / 1024, 1)} KB`;
    }
  }

  function openBackupModal() {
    const modal = byId("backupModal");
    if (!modal) return;
    updateBackupModalStats();
    modal.classList.remove("hidden");
    modal.classList.add("flex");
  }

  function closeBackupModal() {
    const modal = byId("backupModal");
    if (!modal) return;
    modal.classList.add("hidden");
    modal.classList.remove("flex");
  }

  async function handleExportBackup() {
    if (!storeRef) return;
    const backup = storeRef.exportWorkspaceBackup();
    const content = `${JSON.stringify(backup, null, 2)}\n`;
    const date = new Date().toISOString().slice(0, 10);
    const filename = `escandallopro_backup_${date}.json`;

    const res = await utils.saveTextFile({
      content,
      filename,
      mime: "application/json",
      description: "Copia de seguridad EscandalloPro (*.json)",
      extensions: [".json"],
    });
    if (res.saved) {
      showToast(`Copia de seguridad «${res.name}» guardada.`);
    }
  }

  function triggerBackupImport(mode) {
    pendingBackupMode = mode;
    const input = byId("backupFileInput");
    if (input) input.click();
  }

  async function onBackupFileSelected(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file || !storeRef) return;

    try {
      const text = await file.text();
      const applyImport = () => {
        try {
          const summary = storeRef.importWorkspaceBackup(
            text,
            pendingBackupMode,
          );
          updateBackupModalStats();
          showToast(
            `Copia restaurada: ${summary.recipesCount} escandallos, ${summary.pantryCount} insumos y ${summary.schedulesCount} horarios.`,
          );
        } catch (err) {
          showToast(
            `No se pudo importar la copia: ${err.message}`,
            "warning",
          );
        }
      };

      if (pendingBackupMode === "replace") {
        askConfirm(
          {
            title: "¿Reemplazar todos los datos locales?",
            message:
              "Se sustituirán la despensa, los escandallos y los horarios actuales por los de la copia seleccionada.",
            confirmLabel: "Sí, reemplazar todo",
            danger: true,
          },
          applyImport,
        );
      } else {
        applyImport();
      }
    } catch (_err) {
      showToast("No se pudo leer el archivo seleccionado.", "warning");
    }
  }

  async function handleExportPantryFromModal() {
    if (!storeRef) return;
    const pantry = storeRef.getPantry().map((item) => ({
      categoria: String(item.categoria ?? "").trim(),
      name: String(item.name ?? "").trim(),
      unit: utils.normalizeUnit(item.unit),
      grossQty: utils.roundTo(item.grossQty, 3),
      wastePct: utils.roundTo(item.wastePct, 2),
      unitPrice: utils.roundTo(item.unitPrice, 4),
    }));
    const content = JSON.stringify(pantry, null, 2);
    const res = await utils.saveTextFile({
      content,
      filename: "despensa.json",
      mime: "application/json",
      description: "Despensa EscandalloPro (*.json)",
      extensions: [".json"],
    });
    if (res.saved) {
      showToast(`«${res.name}» guardado.`);
    }
  }

  function parseHashView(hash) {
    const clean = String(hash ?? "").replace(/^#\/?/, "").trim().toLowerCase();
    return VALID_VIEWS.includes(clean) ? clean : null;
  }

  function applyViewState(viewName) {
    activeView = VALID_VIEWS.includes(viewName) ? viewName : "escandallos";
    if (typeof document !== "undefined") {
      document.body.dataset.activeView = activeView;
      document.title = VIEW_TITLES[activeView] || "EscandalloPro";

      document.querySelectorAll("[data-view]").forEach((el) => {
        const isCurrent = el.dataset.view === activeView;
        if (isCurrent) {
          el.removeAttribute("hidden");
        } else {
          el.setAttribute("hidden", "");
        }
      });

      document.querySelectorAll("[data-nav-view]").forEach((el) => {
        const isCurrent = el.dataset.navView === activeView;
        const variant = el.dataset.navVariant || "desktop";
        el.setAttribute("aria-current", isCurrent ? "page" : "false");

        if (variant === "desktop") {
          el.classList.toggle("bg-[#4f378b]", isCurrent);
          el.classList.toggle("text-[#eaddff]", isCurrent);
          el.classList.toggle("border-[#7c3aed]/60", isCurrent);
          el.classList.toggle("shadow-sm", isCurrent);
          el.classList.toggle("bg-[#2b2930]", !isCurrent);
          el.classList.toggle("text-[#cac4d0]", !isCurrent);
          el.classList.toggle("border-[#3e3c46]", !isCurrent);
          el.classList.toggle("hover:bg-[#36343b]", !isCurrent);
        } else {
          el.classList.toggle("bg-[#4f378b]", isCurrent);
          el.classList.toggle("text-[#eaddff]", isCurrent);
          el.classList.toggle("font-bold", isCurrent);
          el.classList.toggle("text-[#938f99]", !isCurrent);
          el.classList.toggle("hover:text-[#e6e1e5]", !isCurrent);
        }
      });
    }
  }

  function navigateTo(viewName, { updateHash = true } = {}) {
    const nextView = VALID_VIEWS.includes(viewName) ? viewName : "escandallos";
    const prevView = activeView;

    if (prevView !== nextView && viewsRef[prevView]?.onDeactivate) {
      viewsRef[prevView].onDeactivate();
    }

    applyViewState(nextView);

    if (updateHash && typeof window !== "undefined") {
      const targetHash = `#${nextView}`;
      if (window.location.hash !== targetHash) {
        try {
          window.history.replaceState(null, "", targetHash);
        } catch (_err) {
          window.location.hash = targetHash;
        }
      }
    }

    if (storeRef) {
      storeRef.setActiveView(nextView);
    }

    if (viewsRef[nextView]?.onActivate) {
      viewsRef[nextView].onActivate();
    }
  }

  function initShell(store) {
    storeRef = store;

    byId("btnConfirmCancel")?.addEventListener("click", closeConfirm);
    byId("btnConfirmOk")?.addEventListener("click", () => {
      const action = pendingPrimary;
      closeConfirm();
      if (typeof action === "function") action();
    });
    byId("btnConfirmSecondary")?.addEventListener("click", () => {
      const action = pendingSecondary;
      closeConfirm();
      if (typeof action === "function") action();
    });
    byId("confirmModal")?.addEventListener("click", (event) => {
      if (event.target === byId("confirmModal")) closeConfirm();
    });

    byId("btnOpenDataModal")?.addEventListener("click", openBackupModal);
    byId("btnCloseBackupModal")?.addEventListener("click", closeBackupModal);
    byId("backupModal")?.addEventListener("click", (event) => {
      if (event.target === byId("backupModal")) closeBackupModal();
    });

    byId("btnExportBackup")?.addEventListener("click", handleExportBackup);
    byId("btnImportBackupMerge")?.addEventListener("click", () =>
      triggerBackupImport("merge")
    );
    byId("btnImportBackupReplace")?.addEventListener("click", () =>
      triggerBackupImport("replace")
    );
    byId("btnExportPantryBackup")?.addEventListener(
      "click",
      handleExportPantryFromModal,
    );
    byId("backupFileInput")?.addEventListener("change", onBackupFileSelected);

    if (typeof document !== "undefined") {
      document.addEventListener("keydown", (event) => {
        if (event.key !== "Escape") return;
        const confirmModal = byId("confirmModal");
        if (confirmModal && !confirmModal.classList.contains("hidden")) {
          closeConfirm();
          return;
        }
        const backupModal = byId("backupModal");
        if (backupModal && !backupModal.classList.contains("hidden")) {
          closeBackupModal();
        }
      });
    }

    if (storeRef) {
      updateNavBadges();
      storeRef.subscribe("*", () => {
        updateNavBadges();
        const backupModal = byId("backupModal");
        if (backupModal && !backupModal.classList.contains("hidden")) {
          updateBackupModalStats();
        }
      });
      storeRef.subscribe("error", (err) => {
        if (err && err.message) showToast(err.message, "warning");
      });
    }
  }

  function initRouter(views, store) {
    viewsRef = views || {};
    storeRef = store || storeRef;

    if (typeof document !== "undefined") {
      document.querySelectorAll("[data-nav-view]").forEach((el) => {
        el.addEventListener("click", (event) => {
          event.preventDefault();
          const target = el.dataset.navView;
          navigateTo(target, { updateHash: true });
          window.scrollTo({ top: 0, behavior: "smooth" });
        });
      });
    }

    if (typeof window !== "undefined") {
      window.addEventListener("hashchange", () => {
        const parsed = parseHashView(window.location.hash);
        if (parsed) {
          navigateTo(parsed, { updateHash: false });
        }
      });
    }

    const fromHash = typeof window !== "undefined"
      ? parseHashView(window.location.hash)
      : null;
    const fromMeta = storeRef ? storeRef.getMeta().activeView : null;
    const initial = fromHash ||
      (VALID_VIEWS.includes(fromMeta) ? fromMeta : "escandallos");

    navigateTo(initial, { updateHash: true });
  }

  const api = {
    VALID_VIEWS,
    showToast,
    askConfirm,
    askChoice,
    closeConfirm,
    openBackupModal,
    closeBackupModal,
    initShell,
    initRouter,
    navigateTo,
    getActiveView: () => activeView,
    updateNavBadges,
  };

  root.EP_UI = api;

  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
