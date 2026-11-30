const test = require("node:test");
const assert = require("node:assert/strict");
const Model = require("../js/model.js");
const Pdf = require("../js/pdf.js");

test("expone constantes públicas DAYS, DAY_MODES y SUGGESTED_SIDES", () => {
  assert.equal(Array.isArray(Model.DAYS), true);
  assert.equal(Model.DAYS.length, 7);
  assert.equal(Model.DAYS[0].key, "lunes");
  assert.equal(Model.DAYS[6].key, "domingo");
  assert.deepEqual(Model.DAY_MODES, {
    MENU: "menu",
    NO_MENU: "no_menu",
    CLOSED: "closed",
  });
  assert.equal(Array.isArray(Model.SUGGESTED_SIDES), true);
  assert.ok(Model.SUGGESTED_SIDES.length > 0);
});

test("getMondayISO normaliza lunes, miércoles, domingo y cambios de mes/año", () => {
  assert.equal(Model.getMondayISO("2026-12-07"), "2026-12-07"); // Lunes
  assert.equal(Model.getMondayISO("2026-12-09"), "2026-12-07"); // Miércoles
  assert.equal(Model.getMondayISO("2026-12-13"), "2026-12-07"); // Domingo
  // Cambio de mes (domingo 1 marzo 2026 -> lunes 23 febrero 2026)
  assert.equal(Model.getMondayISO("2026-03-01"), "2026-02-23");
  // Cambio de año (jueves 1 enero 2026 -> lunes 29 diciembre 2025)
  assert.equal(Model.getMondayISO("2026-01-01"), "2025-12-29");
});

test("getWeekDateRange calcula rango de lunes a domingo y los 7 días", () => {
  const range = Model.getWeekDateRange("2026-12-30"); // Miércoles -> lunes 28 dic
  assert.equal(range.startIso, "2026-12-28");
  assert.equal(range.endIso, "2027-01-03");
  assert.equal(range.label, "Lun 28/12 – Dom 03/01");
  assert.equal(range.longLabel, "Semana del lunes 28/12 al domingo 03/01");
  assert.equal(range.days.length, 7);
  assert.equal(range.days[0].key, "lunes");
  assert.equal(range.days[0].shortDate, "28/12");
  assert.equal(range.days[6].key, "domingo");
  assert.equal(range.days[6].shortDate, "03/01");
});

test("createEmptyWeek genera estructura válida con 7 días vacíos", () => {
  const week = Model.createEmptyWeek("2026-12-09");
  assert.equal(week.schemaVersion, 1);
  assert.equal(week.meta.weekStart, "2026-12-07");
  assert.equal(week.meta.restaurantName, "");
  assert.equal(week.meta.menuPrice, "14,50");
  assert.equal(week.meta.firstOnlyPrice, "8,50");
  assert.equal(week.meta.comboPrice, "11,50");
  assert.equal(Object.keys(week.days).length, 7);
  assert.deepEqual(week.days.lunes, {
    mode: "menu",
    primeros: ["", "", ""],
    segundos: ["", "", ""],
    combinados: ["", "", ""],
    acompanamientos: [],
  });
});

test("getDayStatus evalúa vacío, parcial, completo, sin menú y cerrado", () => {
  const emptyDay = Model.createEmptyDay();
  assert.equal(Model.getDayStatus(emptyDay).state, "empty");

  // Solo acompañamientos -> parcial
  const onlySides = {
    ...Model.createEmptyDay(),
    acompanamientos: ["Patatas"],
  };
  assert.equal(Model.getDayStatus(onlySides).state, "partial");

  // Los 9 platos rellenos pero sin acompañamientos -> parcial
  const noSides = {
    mode: "menu",
    primeros: ["P1", "P2", "P3"],
    segundos: ["S1", "S2", "S3"],
    combinados: ["C1", "C2", "C3"],
    acompanamientos: [],
  };
  assert.equal(Model.getDayStatus(noSides).state, "partial");

  // 9 platos + al menos 1 acompañamiento -> completo
  const complete = {
    ...noSides,
    acompanamientos: ["Ensalada mixta"],
  };
  const completeStatus = Model.getDayStatus(complete);
  assert.equal(completeStatus.state, "complete");
  assert.equal(completeStatus.filledDishes, 9);
  assert.equal(completeStatus.totalDishes, 9);
  assert.equal(completeStatus.sidesCount, 1);

  // Sin menú prevalece aunque tenga datos guardados
  const noMenu = { ...complete, mode: "no_menu" };
  assert.equal(Model.getDayStatus(noMenu).state, "no_menu");

  // Cerrado prevalece aunque tenga datos guardados
  const closed = { ...complete, mode: "closed" };
  assert.equal(Model.getDayStatus(closed).state, "closed");
});

test("getWeekMetrics resume días con menú, sin menú, cerrados, completos y platos cubiertos", () => {
  const week = Model.createEmptyWeek("2026-12-07");
  week.days.lunes = {
    mode: "menu",
    primeros: ["P1", "P2", "P3"],
    segundos: ["S1", "S2", "S3"],
    combinados: ["C1", "C2", "C3"],
    acompanamientos: ["Patatas"],
  };
  week.days.martes.primeros[0] = "Crema";
  week.days.sabado.mode = "no_menu";
  week.days.domingo.mode = "closed";

  const metrics = Model.getWeekMetrics(week);
  assert.equal(metrics.menuDays, 5);
  assert.equal(metrics.noMenuDays, 1);
  assert.equal(metrics.closedDays, 1);
  assert.equal(metrics.openDays, 6);
  assert.equal(metrics.completeDays, 1);
  assert.equal(metrics.filledDishes, 10);
  assert.equal(metrics.totalDishes, 45);
  assert.equal(metrics.daysWithSides, 1);
});

test("addSideToDay normaliza espacios, ignora vacíos y evita duplicados case-insensitive", () => {
  const day = Model.createEmptyDay();

  const r1 = Model.addSideToDay(day, "   ");
  assert.equal(r1.added, false);
  assert.deepEqual(r1.sides, []);

  const r2 = Model.addSideToDay(day, "  Patatas   fritas   caseras ");
  assert.equal(r2.added, true);
  assert.deepEqual(r2.sides, ["Patatas fritas caseras"]);

  const r3 = Model.addSideToDay({ ...day, acompanamientos: r2.sides }, "patatas FRITAS caseras");
  assert.equal(r3.added, false);
  assert.deepEqual(r3.sides, ["Patatas fritas caseras"]);
});

test("copyDayData realiza una copia profunda independiente", () => {
  const source = {
    mode: "menu",
    primeros: ["P1", "P2", "P3"],
    segundos: ["S1", "S2", "S3"],
    combinados: ["C1", "C2", "C3"],
    acompanamientos: ["Arroz blanco"],
  };
  const cloned = Model.copyDayData(source);
  cloned.primeros[0] = "Modificado";
  cloned.combinados[1] = "Otro";
  cloned.acompanamientos.push("Ensalada");

  assert.equal(source.primeros[0], "P1");
  assert.equal(source.combinados[1], "C2");
  assert.deepEqual(source.acompanamientos, ["Arroz blanco"]);
});

test("applySidesToAllDays aplica solo a días con menú respetando sin menú y cerrados", () => {
  const week = Model.createEmptyWeek("2026-12-07");
  week.days.sabado.mode = "no_menu";
  week.days.sabado.acompanamientos = ["Previo sabado"];
  week.days.domingo.mode = "closed";
  week.days.domingo.acompanamientos = ["Previo domingo"];

  const updated = Model.applySidesToAllDays(week, [
    "  Patatas fritas ",
    "Ensalada mixta",
    "ensalada MIXTA",
  ]);

  assert.deepEqual(updated.days.lunes.acompanamientos, [
    "Patatas fritas",
    "Ensalada mixta",
  ]);
  assert.deepEqual(updated.days.viernes.acompanamientos, [
    "Patatas fritas",
    "Ensalada mixta",
  ]);
  assert.deepEqual(updated.days.sabado.acompanamientos, ["Previo sabado"]);
  assert.deepEqual(updated.days.domingo.acompanamientos, ["Previo domingo"]);
});

test("normalizeWeek valida JSON válido, normaliza estructuras parciales y rechaza inválidos", () => {
  assert.equal(Model.normalizeWeek(null).ok, false);
  assert.equal(Model.normalizeWeek([]).ok, false);
  assert.equal(Model.normalizeWeek({ meta: {} }).ok, false);
  assert.equal(Model.normalizeWeek({ days: { otro: {} } }).ok, false);

  const partial = Model.normalizeWeek({
    meta: {
      weekStart: "2026-12-10",
      restaurantName: "Bistró Central",
      title: "  Carta   ",
      menuPrice: "15,00",
      firstOnlyPrice: "9,20",
    },
    days: {
      lunes: {
        primeros: ["Sopa"],
        segundos: ["Pollo", 123],
        acompanamientos: ["Patatas", "  patatas ", "Arroz"],
      },
    },
  });

  assert.equal(partial.ok, true);
  assert.equal(partial.data.meta.weekStart, "2026-12-07");
  assert.equal(partial.data.meta.restaurantName, "Bistró Central");
  assert.equal(partial.data.meta.firstOnlyPrice, "9,20");
  assert.deepEqual(partial.data.days.lunes.primeros, ["Sopa", "", ""]);
  assert.deepEqual(partial.data.days.lunes.segundos, ["Pollo", "", ""]);
  assert.deepEqual(partial.data.days.lunes.combinados, ["", "", ""]);
  assert.deepEqual(partial.data.days.lunes.acompanamientos, ["Patatas", "Arroz"]);
  assert.equal(partial.data.days.martes.mode, "menu");

  // Migración desde formato antiguo con `combinado` único, `closed` booleano y sin `firstOnlyPrice`
  const legacy = Model.normalizeWeek({
    days: {
      lunes: {
        closed: false,
        combinado: "Escalope con huevo",
      },
      martes: {
        closed: true,
      },
      miercoles: {
        mode: "no_menu",
      },
    },
  });
  assert.equal(legacy.ok, true);
  assert.equal(legacy.data.meta.restaurantName, "");
  assert.equal(legacy.data.meta.firstOnlyPrice, "8,50");
  assert.equal(legacy.data.days.lunes.mode, "menu");
  assert.deepEqual(legacy.data.days.lunes.combinados, [
    "Escalope con huevo",
    "",
    "",
  ]);
  assert.equal(legacy.data.days.martes.mode, "closed");
  assert.equal(legacy.data.days.miercoles.mode, "no_menu");
});

test("createDemoWeek genera 7 días completos y helpers de exportación/PDF", () => {
  const demo = Model.createDemoWeek("2026-12-10");
  const metrics = Model.getWeekMetrics(demo);

  assert.equal(demo.meta.restaurantName, "Restaurante La Mesa");
  assert.equal(metrics.openDays, 7);
  assert.equal(metrics.completeDays, 7);
  assert.equal(metrics.filledDishes, 63);
  assert.equal(Model.buildExportFilename(demo), "menu-semanal-2026-12-07.json");
  assert.equal(Model.buildPdfDocumentTitle(demo), "menu-semanal-2026-12-07");
});

test("Pdf.buildCustomerOptions expone las 3 opciones y sus precios", () => {
  const week = Model.createDemoWeek("2026-12-07");
  week.meta.menuPrice = "15,00";
  week.meta.firstOnlyPrice = "9,00";
  week.meta.comboPrice = "12,00";
  week.meta.currency = "€";

  const options = Pdf.buildCustomerOptions(week);
  assert.equal(options.length, 3);
  assert.deepEqual(
    options.map((o) => [o.id, o.title, o.price]),
    [
      ["menu", "Menú completo", "15,00 €"],
      ["first_only", "Solo primer plato", "9,00 €"],
      ["combo", "Plato combinado", "12,00 €"],
    ],
  );
});
