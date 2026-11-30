(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  root.MenuSuite = root.MenuSuite || {};
  root.MenuSuite.Model = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const SCHEMA_VERSION = 1;
  const PRIMEROS_COUNT = 3;
  const SEGUNDOS_COUNT = 3;
  const COMBINADOS_COUNT = 3;

  const DAY_MODES = {
    MENU: "menu",
    NO_MENU: "no_menu",
    CLOSED: "closed",
  };

  const DAYS = [
    { key: "lunes", label: "Lunes", short: "Lun", offset: 0 },
    { key: "martes", label: "Martes", short: "Mar", offset: 1 },
    { key: "miercoles", label: "Miércoles", short: "Mié", offset: 2 },
    { key: "jueves", label: "Jueves", short: "Jue", offset: 3 },
    { key: "viernes", label: "Viernes", short: "Vie", offset: 4 },
    { key: "sabado", label: "Sábado", short: "Sáb", offset: 5 },
    { key: "domingo", label: "Domingo", short: "Dom", offset: 6 },
  ];

  const MONTHS_SHORT = [
    "ene",
    "feb",
    "mar",
    "abr",
    "may",
    "jun",
    "jul",
    "ago",
    "sep",
    "oct",
    "nov",
    "dic",
  ];

  const SUGGESTED_SIDES = [
    "Patatas fritas caseras",
    "Ensalada mixta",
    "Verduras a la plancha",
    "Arroz blanco",
    "Puré de patata",
    "Patatas a lo pobre",
    "Pimientos asados",
  ];

  const DEFAULT_META = {
    restaurantName: "",
    title: "Menú Semanal",
    menuPrice: "14,50",
    firstOnlyPrice: "8,50",
    comboPrice: "11,50",
    currency: "€",
    includesNote: "Incluye pan, bebida y postre o café",
  };

  function pad2(num) {
    return String(num).padStart(2, "0");
  }

  /**
   * Parsea una fecha YYYY-MM-DD en hora local validando desbordamientos de calendario.
   */
  function parseISODate(isoStr) {
    if (typeof isoStr !== "string") return null;
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoStr.trim());
    if (!match) return null;

    const year = Number(match[1]);
    const month = Number(match[2]);
    const day = Number(match[3]);
    const date = new Date(year, month - 1, day);

    if (
      date.getFullYear() !== year ||
      date.getMonth() !== month - 1 ||
      date.getDate() !== day
    ) {
      return null;
    }
    return date;
  }

  function formatISODate(date) {
    if (!(date instanceof Date) || Number.isNaN(date.getTime())) {
      return "";
    }
    return `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}`;
  }

  /**
   * Devuelve el lunes (YYYY-MM-DD) de la semana correspondiente a la fecha dada.
   */
  function getMondayISO(dateOrIso) {
    let baseDate = null;
    if (dateOrIso instanceof Date && !Number.isNaN(dateOrIso.getTime())) {
      baseDate = new Date(
        dateOrIso.getFullYear(),
        dateOrIso.getMonth(),
        dateOrIso.getDate(),
      );
    } else if (typeof dateOrIso === "string") {
      baseDate = parseISODate(dateOrIso);
    }

    if (!baseDate) {
      const now = new Date();
      baseDate = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    }

    // getDay(): 0 = domingo, 1 = lunes ... 6 = sábado
    const dayOfWeek = baseDate.getDay();
    const diffToMonday = dayOfWeek === 0 ? -6 : 1 - dayOfWeek;
    baseDate.setDate(baseDate.getDate() + diffToMonday);
    return formatISODate(baseDate);
  }

  function addDaysISO(isoDate, days) {
    const base = parseISODate(isoDate);
    if (!base) return "";
    const shifted = new Date(base.getFullYear(), base.getMonth(), base.getDate() + days);
    return formatISODate(shifted);
  }

  function formatShortDate(isoDate) {
    const date = parseISODate(isoDate);
    if (!date) return "";
    return `${pad2(date.getDate())}/${pad2(date.getMonth() + 1)}`;
  }

  function formatLongDayDate(isoDate) {
    const date = parseISODate(isoDate);
    if (!date) return "";
    return `${date.getDate()} ${MONTHS_SHORT[date.getMonth()]}`;
  }

  function getWeekDateRange(weekStartIso) {
    const startIso = getMondayISO(weekStartIso);
    const endIso = addDaysISO(startIso, 6);
    const days = DAYS.map((day) => {
      const iso = addDaysISO(startIso, day.offset);
      return {
        ...day,
        iso,
        shortDate: formatShortDate(iso),
        longDate: formatLongDayDate(iso),
      };
    });

    return {
      startIso,
      endIso,
      label: `Lun ${formatShortDate(startIso)} – Dom ${formatShortDate(endIso)}`,
      longLabel: `Semana del lunes ${formatShortDate(startIso)} al domingo ${formatShortDate(endIso)}`,
      days,
    };
  }

  function normalizeSide(text) {
    if (typeof text !== "string") return "";
    return text.trim().replace(/\s+/g, " ");
  }

  function deduplicateSides(rawList) {
    if (!Array.isArray(rawList)) return [];
    const seen = new Set();
    const result = [];
    for (const item of rawList) {
      const cleaned = normalizeSide(typeof item === "string" ? item : "");
      if (!cleaned) continue;
      const key = cleaned.toLocaleLowerCase("es");
      if (seen.has(key)) continue;
      seen.add(key);
      result.push(cleaned);
    }
    return result;
  }

  function normalizeDishArray(rawList, expectedLength) {
    const result = [];
    for (let i = 0; i < expectedLength; i++) {
      const value = Array.isArray(rawList) && typeof rawList[i] === "string"
        ? rawList[i]
        : "";
      result.push(value);
    }
    return result;
  }

  function createEmptyDay() {
    return {
      mode: DAY_MODES.MENU,
      primeros: Array(PRIMEROS_COUNT).fill(""),
      segundos: Array(SEGUNDOS_COUNT).fill(""),
      combinados: Array(COMBINADOS_COUNT).fill(""),
      acompanamientos: [],
    };
  }

  function normalizeDayMode(src) {
    if (
      src.mode === DAY_MODES.MENU ||
      src.mode === DAY_MODES.NO_MENU ||
      src.mode === DAY_MODES.CLOSED
    ) {
      return src.mode;
    }
    if (src.closed === true) {
      return DAY_MODES.CLOSED;
    }
    return DAY_MODES.MENU;
  }

  function normalizeCombinados(src) {
    if (Array.isArray(src.combinados)) {
      return normalizeDishArray(src.combinados, COMBINADOS_COUNT);
    }
    if (typeof src.combinado === "string" && src.combinado !== "") {
      return normalizeDishArray([src.combinado], COMBINADOS_COUNT);
    }
    return Array(COMBINADOS_COUNT).fill("");
  }

  function copyDayData(sourceDay) {
    const src = sourceDay && typeof sourceDay === "object" ? sourceDay : {};
    return {
      mode: normalizeDayMode(src),
      primeros: normalizeDishArray(src.primeros, PRIMEROS_COUNT),
      segundos: normalizeDishArray(src.segundos, SEGUNDOS_COUNT),
      combinados: normalizeCombinados(src),
      acompanamientos: deduplicateSides(src.acompanamientos),
    };
  }

  function createEmptyWeek(weekStartIso) {
    const weekStart = getMondayISO(weekStartIso);
    const days = {};
    for (const day of DAYS) {
      days[day.key] = createEmptyDay();
    }
    return {
      schemaVersion: SCHEMA_VERSION,
      meta: {
        weekStart,
        restaurantName: DEFAULT_META.restaurantName,
        title: DEFAULT_META.title,
        menuPrice: DEFAULT_META.menuPrice,
        firstOnlyPrice: DEFAULT_META.firstOnlyPrice,
        comboPrice: DEFAULT_META.comboPrice,
        currency: DEFAULT_META.currency,
        includesNote: DEFAULT_META.includesNote,
      },
      days,
    };
  }

  function addSideToDay(day, sideText) {
    const current = deduplicateSides(day && day.acompanamientos);
    const cleaned = normalizeSide(sideText);
    if (!cleaned) {
      return { sides: current, added: false };
    }
    const lower = cleaned.toLocaleLowerCase("es");
    if (current.some((item) => item.toLocaleLowerCase("es") === lower)) {
      return { sides: current, added: false };
    }
    return { sides: [...current, cleaned], added: true };
  }

  function applySidesToAllDays(week, sides, options) {
    const opts = options && typeof options === "object" ? options : {};
    const includeAll = Boolean(opts.includeAll);
    const normalizedSides = deduplicateSides(sides);
    const nextDays = {};

    for (const day of DAYS) {
      const existing = copyDayData(week && week.days && week.days[day.key]);
      if (existing.mode === DAY_MODES.MENU || includeAll) {
        existing.acompanamientos = [...normalizedSides];
      }
      nextDays[day.key] = existing;
    }

    return {
      ...week,
      meta: { ...(week && week.meta ? week.meta : DEFAULT_META) },
      days: nextDays,
    };
  }

  function normalizeWeek(raw) {
    if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
      return {
        ok: false,
        error: "El archivo JSON no contiene un objeto de menú válido.",
      };
    }

    if (!raw.days || typeof raw.days !== "object" || Array.isArray(raw.days)) {
      return {
        ok: false,
        error: "Falta la propiedad 'days' con los días de la semana.",
      };
    }

    const hasRecognizedDay = DAYS.some((d) =>
      Object.prototype.hasOwnProperty.call(raw.days, d.key)
    );
    if (!hasRecognizedDay) {
      return {
        ok: false,
        error: "El objeto 'days' no contiene días válidos (lunes a domingo).",
      };
    }

    const rawMeta = raw.meta && typeof raw.meta === "object" ? raw.meta : {};
    const weekStart = getMondayISO(
      typeof rawMeta.weekStart === "string" ? rawMeta.weekStart : undefined,
    );

    const meta = {
      weekStart,
      restaurantName: typeof rawMeta.restaurantName === "string"
        ? rawMeta.restaurantName
        : DEFAULT_META.restaurantName,
      title: typeof rawMeta.title === "string" && rawMeta.title.trim() !== ""
        ? rawMeta.title
        : DEFAULT_META.title,
      menuPrice: typeof rawMeta.menuPrice === "string"
        ? rawMeta.menuPrice
        : DEFAULT_META.menuPrice,
      firstOnlyPrice: typeof rawMeta.firstOnlyPrice === "string"
        ? rawMeta.firstOnlyPrice
        : DEFAULT_META.firstOnlyPrice,
      comboPrice: typeof rawMeta.comboPrice === "string"
        ? rawMeta.comboPrice
        : DEFAULT_META.comboPrice,
      currency: typeof rawMeta.currency === "string" && rawMeta.currency.trim() !== ""
        ? rawMeta.currency.trim()
        : DEFAULT_META.currency,
      includesNote: typeof rawMeta.includesNote === "string"
        ? rawMeta.includesNote
        : DEFAULT_META.includesNote,
    };

    const days = {};
    for (const day of DAYS) {
      days[day.key] = copyDayData(raw.days[day.key]);
    }

    return {
      ok: true,
      data: {
        schemaVersion: SCHEMA_VERSION,
        meta,
        days,
      },
    };
  }

  function getDayStatus(day) {
    const d = copyDayData(day);
    const totalDishes = PRIMEROS_COUNT + SEGUNDOS_COUNT + COMBINADOS_COUNT;
    if (d.mode === DAY_MODES.CLOSED) {
      return {
        state: "closed",
        mode: DAY_MODES.CLOSED,
        filledDishes: 0,
        totalDishes,
        sidesCount: d.acompanamientos.length,
        label: "Cerrado",
      };
    }

    if (d.mode === DAY_MODES.NO_MENU) {
      return {
        state: "no_menu",
        mode: DAY_MODES.NO_MENU,
        filledDishes: 0,
        totalDishes,
        sidesCount: d.acompanamientos.length,
        label: "Sin menú",
      };
    }

    const filledPrimeros = d.primeros.filter((p) => p.trim() !== "").length;
    const filledSegundos = d.segundos.filter((s) => s.trim() !== "").length;
    const filledCombinados = d.combinados.filter((c) => c.trim() !== "").length;
    const filledDishes = filledPrimeros + filledSegundos + filledCombinados;
    const sidesCount = d.acompanamientos.length;

    if (filledDishes === 0 && sidesCount === 0) {
      return {
        state: "empty",
        mode: DAY_MODES.MENU,
        filledDishes,
        totalDishes,
        sidesCount,
        label: "Sin rellenar",
      };
    }

    if (filledDishes === totalDishes && sidesCount > 0) {
      return {
        state: "complete",
        mode: DAY_MODES.MENU,
        filledDishes,
        totalDishes,
        sidesCount,
        label: "Completo",
      };
    }

    return {
      state: "partial",
      mode: DAY_MODES.MENU,
      filledDishes,
      totalDishes,
      sidesCount,
      label: "En curso",
    };
  }

  function getWeekMetrics(week) {
    const byDay = {};
    let menuDays = 0;
    let noMenuDays = 0;
    let closedDays = 0;
    let completeDays = 0;
    let filledDishes = 0;
    let totalDishes = 0;
    let daysWithSides = 0;

    for (const day of DAYS) {
      const dayData = week && week.days ? week.days[day.key] : null;
      const status = getDayStatus(dayData);
      byDay[day.key] = status;

      if (status.mode === DAY_MODES.CLOSED) {
        closedDays += 1;
      } else if (status.mode === DAY_MODES.NO_MENU) {
        noMenuDays += 1;
      } else {
        menuDays += 1;
        filledDishes += status.filledDishes;
        totalDishes += status.totalDishes;
        if (status.state === "complete") {
          completeDays += 1;
        }
        if (status.sidesCount > 0) {
          daysWithSides += 1;
        }
      }
    }

    return {
      menuDays,
      noMenuDays,
      closedDays,
      openDays: menuDays + noMenuDays,
      completeDays,
      filledDishes,
      totalDishes,
      daysWithSides,
      byDay,
    };
  }

  function buildExportFilename(week) {
    const weekStart = getMondayISO(
      week && week.meta ? week.meta.weekStart : undefined,
    );
    return `menu-semanal-${weekStart}.json`;
  }

  function buildPdfDocumentTitle(week) {
    const weekStart = getMondayISO(
      week && week.meta ? week.meta.weekStart : undefined,
    );
    return `menu-semanal-${weekStart}`;
  }

  function createDemoWeek(weekStartIso) {
    const base = createEmptyWeek(weekStartIso);
    base.meta.restaurantName = "Restaurante La Mesa";
    base.meta.title = "Menú de Temporada";
    base.meta.menuPrice = "14,50";
    base.meta.firstOnlyPrice = "8,50";
    base.meta.comboPrice = "11,50";
    base.meta.includesNote = "Incluye pan de masa madre, bebida y postre casero o café";

    base.days = {
      lunes: {
        mode: DAY_MODES.MENU,
        primeros: [
          "Salmorejo cordobés con jamón ibérico y huevo duro",
          "Lentejas estofadas con chorizo y verduras de huerta",
          "Ensalada templada de queso de cabra, nueces y miel",
        ],
        segundos: [
          "Pechuga de pollo de corral a la plancha al limón",
          "Merluza a la romana con salsa tártara casera",
          "Carrillera ibérica estofada al vino tinto",
        ],
        combinados: [
          "Escalope de ternera, dos huevos fritos y pimientos del piquillo",
          "Lomo adobado a la plancha, croquetas caseras y huevo frito",
          "Pechuga de pollo a la plancha, bacon crujiente y queso fundido",
        ],
        acompanamientos: ["Patatas fritas caseras", "Ensalada mixta", "Arroz blanco"],
      },
      martes: {
        mode: DAY_MODES.MENU,
        primeros: [
          "Crema de calabaza asada con pipas tostadas",
          "Macarrones a la boloñesa tradicional con albahaca",
          "Pisto manchego con huevo poché",
        ],
        segundos: [
          "Lomo de cerdo adobado a la brasa",
          "Bacalao con tomate y cebolla confitada",
          "Albóndigas caseras en salsa de almendras",
        ],
        combinados: [
          "Filete de lomo, croquetas de jamón y huevo a la plancha",
          "San Jacobo casero, pimientos verdes fritos y huevo frito",
          "Hamburguesa de vaca 180 g, cebolla caramelizada y queso cheddar",
        ],
        acompanamientos: ["Patatas a lo pobre", "Verduras a la plancha"],
      },
      miercoles: {
        mode: DAY_MODES.MENU,
        primeros: [
          "Cocido madrileño (sopa de fideos)",
          "Ensaladilla rusa clásica con ventresca",
          "Arroz caldoso de verduras de temporada",
        ],
        segundos: [
          "Entrecot de vaca a la parrilla",
          "Dorada a la espalda con refrito de ajos",
          "Pollo al chilindrón tradicional",
        ],
        combinados: [
          "Pechuga empanada, jamón serrano a la plancha y huevo frito",
          "Filete de ternera a la plancha, champiñones al ajillo y huevo",
          "Calamares a la romana, ensaladilla rusa y pimientos del piquillo",
        ],
        acompanamientos: ["Patatas fritas caseras", "Pimientos asados", "Ensalada mixta"],
      },
      jueves: {
        mode: DAY_MODES.MENU,
        primeros: [
          "Paella mixta de la casa",
          "Gazpacho andaluz con guarnición",
          "Judías verdes salteadas con jamón y ajo",
        ],
        segundos: [
          "Secreto ibérico a la brasa",
          "Chipirones a la plancha con alioli suave",
          "Rabo de ternera guisado a fuego lento",
        ],
        combinados: [
          "Longaniza de pueblo, bacon crujiente y dos huevos fritos",
          "Pechuga empanada, croquetas de pollo y huevo a la plancha",
          "Lomo de sajonia a la brasa, queso a la plancha y tomate asado",
        ],
        acompanamientos: ["Patatas fritas caseras", "Puré de patata", "Ensalada mixta"],
      },
      viernes: {
        mode: DAY_MODES.MENU,
        primeros: [
          "Fideuá marinera con alioli",
          "Crema fría de puerros (Vichyssoise)",
          "Alubias blancas con almejas",
        ],
        segundos: [
          "Lubina al horno con limón y hierbas",
          "Cachopo de ternera relleno de jamón y queso",
          "Solomillo de cerdo a la pimienta verde",
        ],
        combinados: [
          "Calamares a la romana, filete ruso y huevo frito",
          "Merluza a la romana, gambas a la gabardina y alioli suave",
          "Filete de pollo empanado, aros de cebolla y dos huevos fritos",
        ],
        acompanamientos: ["Patatas fritas caseras", "Ensalada mixta", "Verduras a la plancha"],
      },
      sabado: {
        mode: DAY_MODES.MENU,
        primeros: [
          "Risotto de boletus y parmesano curado",
          "Sopa de pescado y marisco",
          "Timbal de escalivada con anchoas del Cantábrico",
        ],
        segundos: [
          "Paletilla de cordero asada en su jugo",
          "Salmón al horno con salsa de eneldo",
          "Chuletillas de lechal a la brasa",
        ],
        combinados: [
          "Hamburguesa de ternera 180 g, queso cheddar y aro de cebolla",
          "Entrecot laminado a la parrilla, trigueros y huevo poché",
          "Pechuga villaroy, jamón ibérico a la plancha y pimiento asado",
        ],
        acompanamientos: ["Patatas a lo pobre", "Verduras a la plancha", "Pimientos asados"],
      },
      domingo: {
        mode: DAY_MODES.MENU,
        primeros: [
          "Arroz del señoret en paella",
          "Consomé al Jerez con huevo picado",
          "Ensalada de burrata, tomate rosa y pesto",
        ],
        segundos: [
          "Cochinillo asado al estilo tradicional",
          "Rape a la marinera con gambas",
          "Canelones de carne asada gratinados",
        ],
        combinados: [
          "Churrasco de ternera a la brasa, chorizo criollo y huevo frito",
          "Solomillo de cerdo a la plancha, huevo frito y croquetas ibéricas",
          "Sepia a la plancha, rabas de calamar y salsa verde",
        ],
        acompanamientos: ["Patatas fritas caseras", "Ensalada mixta"],
      },
    };

    return base;
  }

  return {
    SCHEMA_VERSION,
    PRIMEROS_COUNT,
    SEGUNDOS_COUNT,
    COMBINADOS_COUNT,
    DAY_MODES,
    DAYS,
    SUGGESTED_SIDES,
    parseISODate,
    formatISODate,
    getMondayISO,
    addDaysISO,
    formatShortDate,
    formatLongDayDate,
    getWeekDateRange,
    normalizeSide,
    createEmptyDay,
    copyDayData,
    createEmptyWeek,
    createDemoWeek,
    addSideToDay,
    applySidesToAllDays,
    normalizeWeek,
    getDayStatus,
    getWeekMetrics,
    buildExportFilename,
    buildPdfDocumentTitle,
  };
});
