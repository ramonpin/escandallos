(function (root, factory) {
  let Model = root.MenuSuite && root.MenuSuite.Model;
  if (!Model && typeof require === "function") {
    Model = require("./model.js");
  }
  const api = factory(Model);
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  root.MenuSuite = root.MenuSuite || {};
  root.MenuSuite.Pdf = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function (Model) {
  "use strict";

  function formatOptionPrice(rawPrice, currency) {
    const cur = (currency || "€").trim() || "€";
    const trimmed = typeof rawPrice === "string" ? rawPrice.trim() : "";
    if (!trimmed) return "Consultar";
    return `${trimmed} ${cur}`;
  }

  function buildCustomerOptions(week) {
    const meta = week && week.meta ? week.meta : {};
    const currency = meta.currency || "€";
    return [
      {
        id: "menu",
        title: "Menú completo",
        price: formatOptionPrice(meta.menuPrice, currency),
        description: "1 primer plato + 1 segundo plato a elegir",
      },
      {
        id: "first_only",
        title: "Solo primer plato",
        price: formatOptionPrice(meta.firstOnlyPrice, currency),
        description: "1 primer plato a elegir",
      },
      {
        id: "combo",
        title: "Plato combinado",
        price: formatOptionPrice(meta.comboPrice, currency),
        description: "1 plato combinado + acompañamiento del día",
      },
    ];
  }

  function createEl(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (typeof text === "string") node.textContent = text;
    return node;
  }

  function buildDishColumn(title, dishes) {
    const col = createEl("div", "pdf-dish-col");
    const heading = createEl("h4", "pdf-dish-col-title", title);
    col.appendChild(heading);

    const filled = (Array.isArray(dishes) ? dishes : [])
      .map((item) => (typeof item === "string" ? item.trim() : ""))
      .filter(Boolean);

    if (filled.length === 0) {
      col.appendChild(createEl("p", "pdf-dish-empty", "Por confirmar"));
      return col;
    }

    const ul = createEl("ul", "pdf-dish-list");
    for (const item of filled) {
      ul.appendChild(createEl("li", "pdf-dish-item", item));
    }
    col.appendChild(ul);
    return col;
  }

  function buildDayBlock(dayInfo, dayData) {
    const card = createEl("article", "pdf-day");
    const mode = dayData && dayData.mode ? dayData.mode : Model.DAY_MODES.MENU;

    const head = createEl("header", "pdf-day-head");
    head.appendChild(createEl("h3", "pdf-day-name", dayInfo.label));
    head.appendChild(
      createEl("span", "pdf-day-date", `${dayInfo.longDate} · ${dayInfo.shortDate}`),
    );
    card.appendChild(head);

    if (mode === Model.DAY_MODES.CLOSED) {
      const status = createEl("div", "pdf-day-status pdf-day-status--closed");
      status.appendChild(createEl("span", "pdf-status-pill", "Cerrado"));
      status.appendChild(
        createEl("span", "pdf-status-text", "Cerrado por descanso semanal"),
      );
      card.appendChild(status);
      return card;
    }

    if (mode === Model.DAY_MODES.NO_MENU) {
      const status = createEl("div", "pdf-day-status pdf-day-status--no-menu");
      status.appendChild(createEl("span", "pdf-status-pill", "Sin menú"));
      status.appendChild(
        createEl("span", "pdf-status-text", "Abierto — Servicio a la carta"),
      );
      card.appendChild(status);
      return card;
    }

    const cols = createEl("div", "pdf-day-columns");
    cols.appendChild(buildDishColumn("Primeros platos", dayData.primeros));
    cols.appendChild(buildDishColumn("Segundos platos", dayData.segundos));
    cols.appendChild(buildDishColumn("Platos combinados", dayData.combinados));
    card.appendChild(cols);

    const sides = Array.isArray(dayData.acompanamientos)
      ? dayData.acompanamientos.filter((s) => typeof s === "string" && s.trim() !== "")
      : [];

    if (sides.length > 0) {
      const sidesRow = createEl("div", "pdf-day-sides");
      sidesRow.appendChild(
        createEl("span", "pdf-day-sides-label", "Acompañamientos para platos combinados:"),
      );
      sidesRow.appendChild(createEl("span", "pdf-day-sides-list", sides.join(" · ")));
      card.appendChild(sidesRow);
    }

    return card;
  }

  function renderSheet(container, week) {
    if (!container || !week) return null;
    container.innerHTML = "";

    const meta = week.meta || {};
    const range = Model.getWeekDateRange(meta.weekStart);

    const sheet = createEl("article", "pdf-sheet");

    // 1. Cabecera editorial
    const header = createEl("header", "pdf-header");
    const restaurant = typeof meta.restaurantName === "string"
      ? meta.restaurantName.trim()
      : "";
    if (restaurant) {
      header.appendChild(createEl("p", "pdf-restaurant", restaurant));
    }
    const title = typeof meta.title === "string" && meta.title.trim() !== ""
      ? meta.title.trim()
      : "Menú Semanal";
    header.appendChild(createEl("h1", "pdf-title", title));

    const ornament = createEl("div", "pdf-ornament");
    ornament.setAttribute("aria-hidden", "true");
    ornament.appendChild(createEl("span", "pdf-ornament-line"));
    ornament.appendChild(createEl("span", "pdf-ornament-diamond"));
    ornament.appendChild(createEl("span", "pdf-ornament-line"));
    header.appendChild(ornament);

    header.appendChild(createEl("p", "pdf-range", range.longLabel));
    sheet.appendChild(header);

    // 2. Cuadro de opciones y precios para el cliente
    const pricing = createEl("section", "pdf-pricing");
    pricing.setAttribute("aria-label", "Opciones y precios del menú");
    const pricingHeading = createEl("h2", "pdf-section-kicker", "Opciones y precios");
    pricing.appendChild(pricingHeading);

    const grid = createEl("div", "pdf-pricing-grid");
    for (const opt of buildCustomerOptions(week)) {
      const card = createEl("div", "pdf-option-card");
      const top = createEl("div", "pdf-option-top");
      top.appendChild(createEl("span", "pdf-option-title", opt.title));
      top.appendChild(createEl("strong", "pdf-option-price", opt.price));
      card.appendChild(top);
      card.appendChild(createEl("p", "pdf-option-desc", opt.description));
      grid.appendChild(card);
    }
    pricing.appendChild(grid);

    const includesNote = typeof meta.includesNote === "string"
      ? meta.includesNote.trim()
      : "";
    if (includesNote) {
      pricing.appendChild(createEl("p", "pdf-includes-note", includesNote));
    }
    sheet.appendChild(pricing);

    // 3. Días de la semana (Lunes a Domingo)
    const daysSection = createEl("section", "pdf-days");
    daysSection.setAttribute("aria-label", "Propuesta diaria de lunes a domingo");
    for (const dayInfo of range.days) {
      const dayData = week.days && week.days[dayInfo.key]
        ? week.days[dayInfo.key]
        : Model.createEmptyDay();
      daysSection.appendChild(buildDayBlock(dayInfo, dayData));
    }
    sheet.appendChild(daysSection);

    // 4. Pie informativo
    const footer = createEl("footer", "pdf-footer");
    footer.appendChild(
      createEl(
        "p",
        "pdf-footer-note",
        "Consulte con nuestro personal cualquier alergia o intolerancia alimentaria.",
      ),
    );
    sheet.appendChild(footer);

    container.appendChild(sheet);
    return sheet;
  }

  function printWeek(week, printRoot) {
    if (printRoot) {
      renderSheet(printRoot, week);
    }

    const previousTitle = document.title;
    const targetTitle = Model.buildPdfDocumentTitle(week);
    let restored = false;

    const restoreTitle = () => {
      if (restored) return;
      restored = true;
      document.title = previousTitle;
    };

    document.title = targetTitle;
    if (typeof window.addEventListener === "function") {
      window.addEventListener("afterprint", restoreTitle, { once: true });
    }
    setTimeout(restoreTitle, 2000);
    window.print();
  }

  return {
    buildCustomerOptions,
    renderSheet,
    printWeek,
  };
});
