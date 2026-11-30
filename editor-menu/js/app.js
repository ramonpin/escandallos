(function (root) {
  "use strict";

  const Model = root.MenuSuite.Model;
  const Storage = root.MenuSuite.Storage;
  const Pdf = root.MenuSuite.Pdf;

  const state = {
    week: Storage.loadWeek(),
    activeDayKey: "lunes",
    viewMode: "editor", // "editor" | "summary"
  };

  function el(id) {
    return document.getElementById(id);
  }

  function showToast(message, type = "success") {
    const container = el("toastContainer");
    const toast = document.createElement("div");
    toast.className = type === "warning" ? "toast toast--warning" : "toast";

    const icon = document.createElement("span");
    icon.textContent = type === "warning" ? "⚠️" : "✨";
    icon.setAttribute("aria-hidden", "true");

    const text = document.createElement("span");
    text.textContent = message;

    toast.append(icon, text);
    container.appendChild(toast);

    setTimeout(() => {
      toast.classList.add("toast--leaving");
      setTimeout(() => toast.remove(), 300);
    }, 3200);
  }

  function persist() {
    Storage.saveWeek(state.week);
  }

  function getActiveDay() {
    return state.week.days[state.activeDayKey];
  }

  function formatPriceDisplay(rawValue, currency) {
    const trimmed = (rawValue || "").trim();
    if (!trimmed) return `— ${currency}`;
    return `${trimmed} ${currency}`;
  }

  function renderMetaInputs() {
    const meta = state.week.meta;
    const range = Model.getWeekDateRange(meta.weekStart);

    el("weekStartInput").value = meta.weekStart;
    el("restaurantNameInput").value = meta.restaurantName || "";
    el("menuTitleInput").value = meta.title;
    el("menuIncludesInput").value = meta.includesNote;
    el("menuPriceInput").value = meta.menuPrice;
    el("firstOnlyPriceInput").value = meta.firstOnlyPrice;
    el("comboPriceInput").value = meta.comboPrice;
    el("currencySelect").value = meta.currency;
    el("weekRangeBadge").textContent = range.label;
  }

  function renderKPIs() {
    const metrics = Model.getWeekMetrics(state.week);
    const meta = state.week.meta;

    el("kpiCompleteDays").textContent = `${metrics.completeDays} / ${metrics.menuDays}`;
    const parts = [];
    if (metrics.menuDays > 0) parts.push(`${metrics.menuDays} con menú`);
    if (metrics.noMenuDays > 0) parts.push(`${metrics.noMenuDays} sin menú`);
    if (metrics.closedDays > 0) parts.push(`${metrics.closedDays} cerrados`);
    el("kpiOpenDaysHint").textContent =
      parts.length === 1 && metrics.menuDays === 7
        ? "7 días con menú esta semana"
        : parts.join(" · ");

    el("kpiFilledDishes").textContent = `${metrics.filledDishes} / ${metrics.totalDishes}`;
    el("kpiSidesHint").textContent =
      `${metrics.daysWithSides} de ${metrics.menuDays} días con acompañamiento`;

    el("kpiCurrencyBadge").textContent = meta.currency;
    el("kpiMenuPrice").textContent = formatPriceDisplay(meta.menuPrice, meta.currency);
    el("kpiFirstOnlyPrice").textContent = formatPriceDisplay(
      meta.firstOnlyPrice,
      meta.currency,
    );
    el("kpiComboPrice").textContent = formatPriceDisplay(meta.comboPrice, meta.currency);
    el("kpiComboNote").textContent =
      (meta.includesNote || "").trim() || "Con acompañamiento del día";
  }

  function renderDayTabs() {
    const container = el("dayTabsList");
    const range = Model.getWeekDateRange(state.week.meta.weekStart);
    const metrics = Model.getWeekMetrics(state.week);

    container.innerHTML = "";

    for (const dayInfo of range.days) {
      const status = metrics.byDay[dayInfo.key];
      const isActive = dayInfo.key === state.activeDayKey;

      const btn = document.createElement("button");
      btn.type = "button";
      btn.setAttribute("role", "tab");
      btn.setAttribute("aria-selected", String(isActive));
      btn.dataset.dayKey = dayInfo.key;
      btn.className = "day-tab";
      if (isActive) btn.classList.add("is-active");
      if (status.state === "closed") btn.classList.add("is-closed");
      if (status.state === "no_menu") btn.classList.add("is-no-menu");

      const top = document.createElement("div");
      top.className = "day-tab-top";

      const name = document.createElement("span");
      name.className = "day-tab-name";
      name.textContent = dayInfo.short;

      const dot = document.createElement("span");
      dot.className = `status-dot status-dot--${status.state}`;
      dot.title = status.label;

      top.append(name, dot);

      const dateSpan = document.createElement("span");
      dateSpan.className = "day-tab-date";
      dateSpan.textContent = dayInfo.shortDate;

      const metaSpan = document.createElement("span");
      metaSpan.className = "day-tab-meta";
      if (status.state === "closed") {
        metaSpan.textContent = "Cerrado";
      } else if (status.state === "no_menu") {
        metaSpan.textContent = "Sin menú";
      } else {
        metaSpan.textContent =
          `${status.filledDishes}/${status.totalDishes} · ${status.sidesCount} ac.`;
      }

      btn.append(top, dateSpan, metaSpan);
      container.appendChild(btn);
    }
  }

  function renderCopySelect() {
    const select = el("copyFromDaySelect");
    const prevValue = select.value;
    select.innerHTML = "";

    for (const day of Model.DAYS) {
      if (day.key === state.activeDayKey) continue;
      const dayData = state.week.days[day.key];
      const option = document.createElement("option");
      option.value = day.key;
      const suffix = dayData.mode === Model.DAY_MODES.CLOSED
        ? " (Cerrado)"
        : dayData.mode === Model.DAY_MODES.NO_MENU
        ? " (Sin menú)"
        : "";
      option.textContent = `Copiar desde ${day.label}${suffix}`;
      select.appendChild(option);
    }

    if (prevValue && prevValue !== state.activeDayKey) {
      select.value = prevValue;
    }
  }

  function renderSidesSection() {
    const day = getActiveDay();
    const list = el("sidesChipsList");
    const emptyText = el("sidesEmptyText");
    const suggestions = el("sidesSuggestionsList");

    list.innerHTML = "";
    if (day.acompanamientos.length === 0) {
      emptyText.classList.remove("hidden");
    } else {
      emptyText.classList.add("hidden");
      for (let i = 0; i < day.acompanamientos.length; i++) {
        const side = day.acompanamientos[i];
        const chip = document.createElement("span");
        chip.className = "side-chip";

        const label = document.createElement("span");
        label.textContent = side;

        const removeBtn = document.createElement("button");
        removeBtn.type = "button";
        removeBtn.className = "side-chip-remove";
        removeBtn.dataset.sideIndex = String(i);
        removeBtn.setAttribute("aria-label", `Quitar acompañamiento ${side}`);
        removeBtn.textContent = "×";

        chip.append(label, removeBtn);
        list.appendChild(chip);
      }
    }

    const activeLower = new Set(
      day.acompanamientos.map((s) => s.toLocaleLowerCase("es")),
    );
    suggestions.innerHTML = "";
    for (const suggestion of Model.SUGGESTED_SIDES) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "suggestion-chip";
      btn.dataset.suggestion = suggestion;
      btn.textContent = `+ ${suggestion}`;
      if (activeLower.has(suggestion.toLocaleLowerCase("es"))) {
        btn.disabled = true;
      }
      suggestions.appendChild(btn);
    }
  }

  function renderActiveDayEditor() {
    const day = getActiveDay();
    const range = Model.getWeekDateRange(state.week.meta.weekStart);
    const dayInfo = range.days.find((d) => d.key === state.activeDayKey);

    el("activeDayTitle").textContent = dayInfo.label;
    el("activeDayDateBadge").textContent = `${dayInfo.shortDate} (${dayInfo.longDate})`;

    const mode = day.mode || Model.DAY_MODES.MENU;
    const modeButtons = [
      ["btnModeMenu", Model.DAY_MODES.MENU],
      ["btnModeNoMenu", Model.DAY_MODES.NO_MENU],
      ["btnModeClosed", Model.DAY_MODES.CLOSED],
    ];
    for (const [btnId, btnMode] of modeButtons) {
      const btn = el(btnId);
      const isSelected = mode === btnMode;
      btn.classList.toggle("is-active", isSelected);
      btn.setAttribute("aria-pressed", String(isSelected));
    }

    const banner = el("dayStatusBanner");
    const isMenu = mode === Model.DAY_MODES.MENU;
    banner.classList.toggle("hidden", isMenu);
    banner.classList.toggle("status-banner--no-menu", mode === Model.DAY_MODES.NO_MENU);

    if (mode === Model.DAY_MODES.CLOSED) {
      el("dayStatusBannerTitle").textContent = "Día marcado como cerrado / descanso";
      el("dayStatusBannerText").textContent =
        "Los platos guardados se conservan ocultos sin perderse. Selecciona «Con menú» para volver a editarlos.";
    } else if (mode === Model.DAY_MODES.NO_MENU) {
      el("dayStatusBannerTitle").textContent = "Día abierto sin menú del día";
      el("dayStatusBannerText").textContent =
        "El restaurante permanece abierto sin servicio de menú. Los platos previos se conservan ocultos por si vuelves a activarlo.";
    }

    el("dayEditorFields").classList.toggle("is-muted", !isMenu);

    el("primero1").value = day.primeros[0] || "";
    el("primero2").value = day.primeros[1] || "";
    el("primero3").value = day.primeros[2] || "";
    el("segundo1").value = day.segundos[0] || "";
    el("segundo2").value = day.segundos[1] || "";
    el("segundo3").value = day.segundos[2] || "";
    el("combinado1").value = day.combinados[0] || "";
    el("combinado2").value = day.combinados[1] || "";
    el("combinado3").value = day.combinados[2] || "";

    renderCopySelect();
    renderSidesSection();
  }

  function createSummaryListSection(title, items) {
    const wrapper = document.createElement("div");

    const heading = document.createElement("p");
    heading.className = "summary-section-label";
    heading.textContent = title;
    wrapper.appendChild(heading);

    const ul = document.createElement("ul");
    ul.className = "summary-list";
    for (const item of items) {
      const li = document.createElement("li");
      if (item && item.trim() !== "") {
        li.textContent = item;
      } else {
        li.className = "summary-empty-item";
        li.textContent = "Sin definir";
      }
      ul.appendChild(li);
    }
    wrapper.appendChild(ul);
    return wrapper;
  }

  function renderSummaryView() {
    const meta = state.week.meta;
    const range = Model.getWeekDateRange(meta.weekStart);

    el("summaryTitle").textContent = (meta.title || "").trim() || "Menú Semanal";
    el("summaryRange").textContent = range.label;
    el("summaryNote").textContent = (meta.includesNote || "").trim();
    el("summaryMenuPrice").textContent = formatPriceDisplay(meta.menuPrice, meta.currency);
    el("summaryFirstOnlyPrice").textContent = formatPriceDisplay(
      meta.firstOnlyPrice,
      meta.currency,
    );
    el("summaryComboPrice").textContent = formatPriceDisplay(meta.comboPrice, meta.currency);

    const grid = el("summaryDaysGrid");
    grid.innerHTML = "";

    for (const dayInfo of range.days) {
      const day = state.week.days[dayInfo.key];
      const status = Model.getDayStatus(day);

      const card = document.createElement("article");
      card.className = "summary-day-card";
      card.dataset.dayKey = dayInfo.key;
      card.tabIndex = 0;
      card.setAttribute("role", "button");
      card.setAttribute("aria-label", `Editar ${dayInfo.label}`);

      const head = document.createElement("div");
      head.className = "summary-day-head";

      const title = document.createElement("h4");
      title.className = "summary-day-title";
      title.textContent = dayInfo.label;

      const rightHead = document.createElement("div");
      rightHead.style.display = "flex";
      rightHead.style.alignItems = "center";
      rightHead.style.gap = "0.45rem";

      const dateText = document.createElement("span");
      dateText.className = "summary-day-date";
      dateText.textContent = dayInfo.shortDate;

      const dot = document.createElement("span");
      dot.className = `status-dot status-dot--${status.state}`;
      dot.title = status.label;

      rightHead.append(dateText, dot);
      head.append(title, rightHead);
      card.appendChild(head);

      if (day.mode === Model.DAY_MODES.CLOSED) {
        const closedMsg = document.createElement("p");
        closedMsg.className = "summary-closed-text";
        closedMsg.textContent = "Cerrado por descanso semanal";
        card.appendChild(closedMsg);
      } else if (day.mode === Model.DAY_MODES.NO_MENU) {
        const noMenuMsg = document.createElement("p");
        noMenuMsg.className = "summary-nomenu-text";
        noMenuMsg.textContent = "Abierto — Sin servicio de menú del día";
        card.appendChild(noMenuMsg);
      } else {
        card.appendChild(createSummaryListSection("Primeros", day.primeros));
        card.appendChild(createSummaryListSection("Segundos", day.segundos));
        card.appendChild(createSummaryListSection("Platos combinados", day.combinados));

        const sidesBlock = document.createElement("div");
        const sidesLabel = document.createElement("p");
        sidesLabel.className = "summary-section-label";
        sidesLabel.textContent = "Acompañamientos (platos combinados)";
        const sidesText = document.createElement("p");
        sidesText.className = "summary-sides";
        if (day.acompanamientos.length > 0) {
          sidesText.textContent = day.acompanamientos.join(" · ");
        } else {
          sidesText.classList.add("summary-empty-item");
          sidesText.textContent = "Sin definir";
        }
        sidesBlock.append(sidesLabel, sidesText);
        card.appendChild(sidesBlock);
      }

      grid.appendChild(card);
    }
  }

  function renderViewMode() {
    const isEditor = state.viewMode === "editor";
    el("editorViewContainer").classList.toggle("hidden", !isEditor);
    el("summaryViewContainer").classList.toggle("is-hidden-screen", isEditor);

    el("btnViewEditor").classList.toggle("is-active", isEditor);
    el("btnViewEditor").setAttribute("aria-pressed", String(isEditor));

    el("btnViewSummary").classList.toggle("is-active", !isEditor);
    el("btnViewSummary").setAttribute("aria-pressed", String(!isEditor));

    el("mobileToggleViewLabel").textContent = isEditor ? "Resumen" : "Editar";
  }

  function renderPdfOutputs() {
    Pdf.renderSheet(el("pdfPrintRoot"), state.week);
    if (!el("pdfPreviewModal").classList.contains("hidden")) {
      Pdf.renderSheet(el("pdfPreviewHost"), state.week);
    }
  }

  function refreshDerivedViews() {
    renderKPIs();
    renderDayTabs();
    renderSummaryView();
    renderPdfOutputs();
  }

  function renderAll() {
    renderMetaInputs();
    renderKPIs();
    renderDayTabs();
    renderActiveDayEditor();
    renderSummaryView();
    renderViewMode();
    renderPdfOutputs();
  }

  function setViewMode(mode) {
    state.viewMode = mode;
    renderViewMode();
  }

  function selectDay(dayKey) {
    state.activeDayKey = dayKey;
    renderDayTabs();
    renderActiveDayEditor();
  }

  function handleAddSide(rawText, keepFocus) {
    const day = getActiveDay();
    const result = Model.addSideToDay(day, rawText);
    if (!result.added) {
      const cleaned = Model.normalizeSide(rawText);
      showToast(
        cleaned
          ? "Ese acompañamiento ya está incluido en este día."
          : "Escribe un acompañamiento antes de añadirlo.",
        "warning",
      );
      return;
    }

    day.acompanamientos = result.sides;
    el("newSideInput").value = "";
    persist();
    renderSidesSection();
    refreshDerivedViews();
    if (keepFocus) {
      el("newSideInput").focus();
    }
  }

  function openClearModal() {
    el("clearModal").classList.remove("hidden");
    el("btnCancelClear").focus();
  }

  function closeClearModal() {
    el("clearModal").classList.add("hidden");
  }

  function openPdfPreview() {
    Pdf.renderSheet(el("pdfPreviewHost"), state.week);
    el("pdfPreviewModal").classList.remove("hidden");
    el("btnPrintPdf").focus();
  }

  function closePdfPreview() {
    el("pdfPreviewModal").classList.add("hidden");
  }

  function bindMetaEvents() {
    el("weekStartInput").addEventListener("change", (e) => {
      const normalized = Model.getMondayISO(e.target.value);
      state.week.meta.weekStart = normalized;
      e.target.value = normalized;
      persist();
      renderMetaInputs();
      renderDayTabs();
      renderActiveDayEditor();
      renderSummaryView();
      renderPdfOutputs();
    });

    const metaTextBindings = [
      ["restaurantNameInput", "restaurantName"],
      ["menuTitleInput", "title"],
      ["menuIncludesInput", "includesNote"],
      ["menuPriceInput", "menuPrice"],
      ["firstOnlyPriceInput", "firstOnlyPrice"],
      ["comboPriceInput", "comboPrice"],
    ];

    for (const [inputId, field] of metaTextBindings) {
      el(inputId).addEventListener("input", (e) => {
        state.week.meta[field] = e.target.value;
        persist();
        renderKPIs();
        renderSummaryView();
        renderPdfOutputs();
      });
    }

    el("currencySelect").addEventListener("change", (e) => {
      state.week.meta.currency = e.target.value;
      persist();
      renderKPIs();
      renderSummaryView();
      renderPdfOutputs();
    });
  }

  function bindDishEvents() {
    const firstInputs = ["primero1", "primero2", "primero3"];
    firstInputs.forEach((id, index) => {
      el(id).addEventListener("input", (e) => {
        getActiveDay().primeros[index] = e.target.value;
        persist();
        refreshDerivedViews();
      });
    });

    const secondInputs = ["segundo1", "segundo2", "segundo3"];
    secondInputs.forEach((id, index) => {
      el(id).addEventListener("input", (e) => {
        getActiveDay().segundos[index] = e.target.value;
        persist();
        refreshDerivedViews();
      });
    });

    const comboInputs = ["combinado1", "combinado2", "combinado3"];
    comboInputs.forEach((id, index) => {
      el(id).addEventListener("input", (e) => {
        getActiveDay().combinados[index] = e.target.value;
        persist();
        refreshDerivedViews();
      });
    });
  }

  function bindDayEditorEvents() {
    el("dayTabsList").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-day-key]");
      if (!btn) return;
      selectDay(btn.dataset.dayKey);
    });

    el("dayModeSwitch").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-day-mode]");
      if (!btn) return;
      const nextMode = btn.dataset.dayMode;
      const day = getActiveDay();
      if (day.mode === nextMode) return;
      day.mode = nextMode;
      persist();
      renderActiveDayEditor();
      refreshDerivedViews();
    });

    el("btnCopyFromDay").addEventListener("click", () => {
      const sourceKey = el("copyFromDaySelect").value;
      if (!sourceKey || !state.week.days[sourceKey]) return;
      const sourceMeta = Model.DAYS.find((d) => d.key === sourceKey);
      state.week.days[state.activeDayKey] = Model.copyDayData(
        state.week.days[sourceKey],
      );
      persist();
      renderAll();
      showToast(`Contenido copiado desde ${sourceMeta ? sourceMeta.label : sourceKey}.`);
    });

    el("btnAddSide").addEventListener("click", () => {
      handleAddSide(el("newSideInput").value, true);
    });

    el("newSideInput").addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        handleAddSide(e.target.value, true);
      }
    });

    el("sidesChipsList").addEventListener("click", (e) => {
      const removeBtn = e.target.closest("[data-side-index]");
      if (!removeBtn) return;
      const index = Number(removeBtn.dataset.sideIndex);
      const day = getActiveDay();
      day.acompanamientos.splice(index, 1);
      persist();
      renderSidesSection();
      refreshDerivedViews();
    });

    el("sidesSuggestionsList").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-suggestion]");
      if (!btn || btn.disabled) return;
      handleAddSide(btn.dataset.suggestion, false);
    });

    el("btnApplySidesAll").addEventListener("click", () => {
      const currentSides = getActiveDay().acompanamientos;
      state.week = Model.applySidesToAllDays(state.week, currentSides);
      persist();
      refreshDerivedViews();
      showToast(
        currentSides.length > 0
          ? "Acompañamientos aplicados a todos los días con menú."
          : "Acompañamientos limpiados en todos los días con menú.",
      );
    });
  }

  function bindGlobalActions() {
    el("btnViewEditor").addEventListener("click", () => setViewMode("editor"));
    el("btnViewSummary").addEventListener("click", () => setViewMode("summary"));

    el("btnMobileToggleView").addEventListener("click", () => {
      setViewMode(state.viewMode === "editor" ? "summary" : "editor");
    });

    el("summaryDaysGrid").addEventListener("click", (e) => {
      const card = e.target.closest("[data-day-key]");
      if (!card) return;
      selectDay(card.dataset.dayKey);
      setViewMode("editor");
    });

    el("summaryDaysGrid").addEventListener("keydown", (e) => {
      if (e.key !== "Enter" && e.key !== " ") return;
      const card = e.target.closest("[data-day-key]");
      if (!card) return;
      e.preventDefault();
      selectDay(card.dataset.dayKey);
      setViewMode("editor");
    });

    const triggerExport = () => {
      const filename = Storage.exportJSON(state.week);
      showToast(`Exportado ${filename}`);
    };

    const triggerImport = () => {
      el("fileImportInput").click();
    };

    el("btnExportJsonHeader").addEventListener("click", triggerExport);
    el("btnMobileExport").addEventListener("click", triggerExport);
    el("btnImportJsonHeader").addEventListener("click", triggerImport);
    el("btnMobileImport").addEventListener("click", triggerImport);

    el("btnPreviewPdfHeader").addEventListener("click", openPdfPreview);
    el("btnMobilePdf").addEventListener("click", openPdfPreview);
    el("btnClosePdfPreview").addEventListener("click", closePdfPreview);
    el("btnPrintPdf").addEventListener("click", () => {
      Pdf.printWeek(state.week, el("pdfPrintRoot"));
    });

    el("pdfPreviewModal").addEventListener("click", (e) => {
      if (e.target === el("pdfPreviewModal")) {
        closePdfPreview();
      }
    });

    window.addEventListener("beforeprint", () => {
      Pdf.renderSheet(el("pdfPrintRoot"), state.week);
    });

    el("fileImportInput").addEventListener("change", async (e) => {
      const file = e.target.files && e.target.files[0];
      e.target.value = "";
      if (!file) return;

      const result = await Storage.readJSONFile(file);
      if (!result.ok) {
        showToast(result.error, "warning");
        return;
      }

      state.week = result.data;
      persist();
      renderAll();
      showToast(`Menú importado desde ${file.name}`);
    });

    el("btnClearAll").addEventListener("click", openClearModal);
    el("btnCancelClear").addEventListener("click", closeClearModal);

    el("clearModal").addEventListener("click", (e) => {
      if (e.target === el("clearModal")) {
        closeClearModal();
      }
    });

    document.addEventListener("keydown", (e) => {
      if (e.key !== "Escape") return;
      if (!el("pdfPreviewModal").classList.contains("hidden")) {
        closePdfPreview();
        return;
      }
      if (!el("clearModal").classList.contains("hidden")) {
        closeClearModal();
      }
    });

    el("btnConfirmClear").addEventListener("click", () => {
      state.week = Model.createEmptyWeek(state.week.meta.weekStart);
      persist();
      closeClearModal();
      renderAll();
      showToast("Menú semanal reiniciado.");
    });
  }

  function init() {
    bindMetaEvents();
    bindDishEvents();
    bindDayEditorEvents();
    bindGlobalActions();
    renderAll();
  }

  document.addEventListener("DOMContentLoaded", init);
})(typeof globalThis !== "undefined" ? globalThis : this);
