const { describe, it } = require("node:test");
const assert = require("node:assert/strict");

const h = require("../src/horarios.js");

const t = (value) => h.parseTime(value);

describe("Horarios: formato y parseo de horas", () => {
  it("formatea minutos como HH:MM, incluida la medianoche como 24:00", () => {
    assert.equal(h.formatTime(600), "10:00");
    assert.equal(h.formatTime(1035), "17:15");
    assert.equal(h.formatTime(1440), "24:00");
  });

  it("parsea horas válidas y rechaza valores vacíos o fuera de rango", () => {
    assert.equal(t("10:00"), 600);
    assert.equal(t("9:30"), 570);
    assert.equal(t("24:00"), 1440);
    assert.equal(t(""), null);
    assert.equal(t(null), null);
    assert.equal(t("24:15"), null);
    assert.equal(t("12:75"), null);
  });

  it("formatea duraciones en horas y minutos", () => {
    assert.equal(h.formatDuration(0), "0 h 00 min");
    assert.equal(h.formatDuration(450), "7 h 30 min");
    assert.equal(h.formatDuration(2445), "40 h 45 min");
  });
});

describe("Horarios: rangos de los comboboxes", () => {
  it("ofrece todo el rango del turno de mañana sin restricciones", () => {
    const starts = h.getStartOptions("morning");
    const ends = h.getEndOptions("morning");
    assert.equal(h.formatTime(starts[0]), "10:00");
    assert.equal(h.formatTime(starts.at(-1)), "16:45");
    assert.equal(h.formatTime(ends[0]), "10:15");
    assert.equal(h.formatTime(ends.at(-1)), "17:00");
  });

  it("ofrece el rango de tarde hasta las 24:00", () => {
    const starts = h.getStartOptions("evening");
    const ends = h.getEndOptions("evening");
    assert.equal(h.formatTime(starts[0]), "17:00");
    assert.equal(h.formatTime(starts.at(-1)), "23:45");
    assert.equal(h.formatTime(ends[0]), "17:15");
    assert.equal(h.formatTime(ends.at(-1)), "24:00");
  });

  it("al fijar el inicio, el fin solo ofrece horas posteriores", () => {
    const ends = h.getEndOptions("morning", t("13:00"));
    assert.equal(h.formatTime(ends[0]), "13:15");
    assert.equal(h.formatTime(ends.at(-1)), "17:00");
  });

  it("al fijar el fin, el inicio solo ofrece horas anteriores", () => {
    const starts = h.getStartOptions("evening", t("20:00"));
    assert.equal(h.formatTime(starts[0]), "17:00");
    assert.equal(h.formatTime(starts.at(-1)), "19:45");
  });
});

describe("Horarios: totales", () => {
  it("suma ambos turnos por día y por semana, ignorando turnos incompletos", () => {
    let schedule = h.createEmptySchedule();
    schedule = h.updateShiftTime(schedule, 0, "morning", "start", "10:00");
    schedule = h.updateShiftTime(schedule, 0, "morning", "end", "14:30");
    schedule = h.updateShiftTime(schedule, 0, "evening", "start", "20:00");
    schedule = h.updateShiftTime(schedule, 0, "evening", "end", "24:00");
    schedule = h.updateShiftTime(schedule, 1, "evening", "start", "18:00");

    assert.equal(h.dayMinutes(schedule[0]), 510);
    assert.equal(h.dayMinutes(schedule[1]), 0);
    assert.equal(h.isShiftIncomplete(schedule[1].evening), true);
    assert.equal(h.weekMinutes(schedule), 510);
    assert.equal(h.formatDuration(h.weekMinutes(schedule)), "8 h 30 min");
  });

  it("no muta el horario original al actualizar una hora", () => {
    const schedule = h.createEmptySchedule();
    const next = h.updateShiftTime(schedule, 2, "morning", "start", "11:00");
    assert.equal(schedule[2].morning.start, null);
    assert.equal(next[2].morning.start, 660);
  });

  it("permite borrar una hora con un valor vacío", () => {
    let schedule = h.createEmptySchedule();
    schedule = h.updateShiftTime(schedule, 0, "morning", "start", "10:00");
    schedule = h.updateShiftTime(schedule, 0, "morning", "start", "");
    assert.equal(schedule[0].morning.start, null);
    assert.equal(h.hasAnyValue(schedule), false);
  });
});

describe("Horarios: normalización de datos guardados", () => {
  it("descarta horas fuera del turno, desalineadas o con inicio >= fin", () => {
    const schedule = h.normalizeSchedule([
      { morning: { start: "09:00", end: "12:00" } },
      { morning: { start: "12:10", end: "13:00" } },
      { evening: { start: "22:00", end: "21:00" } },
      { evening: { start: "24:00", end: "17:00" } },
    ]);
    assert.deepEqual(schedule[0].morning, { start: null, end: 720 });
    assert.deepEqual(schedule[1].morning, { start: null, end: 780 });
    assert.deepEqual(schedule[2].evening, { start: 1320, end: null });
    assert.deepEqual(schedule[3].evening, { start: null, end: null });
    assert.equal(schedule.length, 7);
  });

  it("serializa y vuelve a cargar el mismo horario", () => {
    let schedule = h.createEmptySchedule();
    schedule = h.updateShiftTime(schedule, 6, "evening", "start", "17:00");
    schedule = h.updateShiftTime(schedule, 6, "evening", "end", "24:00");
    const json = JSON.parse(JSON.stringify(h.serializeSchedule(schedule)));
    assert.equal(json[6].day, "Domingo");
    assert.deepEqual(json[6].evening, { start: "17:00", end: "24:00" });
    assert.deepEqual(h.normalizeSchedule(json), schedule);
  });
});

describe("Horarios: empleado y fichero JSON", () => {
  it("normaliza el nombre del empleado", () => {
    assert.equal(h.normalizeEmployeeName("  Ana   García\n "), "Ana García");
    assert.equal(h.normalizeEmployeeName(null), "");
    assert.equal(h.normalizeEmployeeName("x".repeat(120)).length, 80);
  });

  it("construye el nombre de fichero horario_<empleado>.json", () => {
    assert.equal(
      h.buildScheduleFilename("Ana García"),
      "horario_Ana_García.json",
    );
    assert.equal(
      h.buildScheduleFilename(' José / "Pepe" : López? '),
      "horario_José_Pepe_López.json",
    );
    assert.equal(h.buildScheduleFilename("..."), "horario_sin_nombre.json");
    assert.equal(h.buildScheduleFilename(""), "horario_sin_nombre.json");
  });

  it("genera un documento con empleado, horario y total semanal", () => {
    let schedule = h.createEmptySchedule();
    schedule = h.updateShiftTime(schedule, 0, "morning", "start", "10:00");
    schedule = h.updateShiftTime(schedule, 0, "morning", "end", "15:15");
    const doc = h.buildScheduleDocument(" Ana ", schedule);
    assert.equal(doc.empleado, "Ana");
    assert.equal(doc.horario.length, 7);
    assert.deepEqual(doc.horario[0].morning, { start: "10:00", end: "15:15" });
    assert.equal(doc.totalSemanal, "5 h 15 min");
  });

  it("vuelve a cargar un documento guardado (ida y vuelta)", () => {
    let schedule = h.createEmptySchedule();
    schedule = h.updateShiftTime(schedule, 4, "evening", "start", "19:30");
    schedule = h.updateShiftTime(schedule, 4, "evening", "end", "23:45");
    const text = JSON.stringify(h.buildScheduleDocument("Luis", schedule));
    const loaded = h.parseScheduleDocument(text);
    assert.equal(loaded.employee, "Luis");
    assert.deepEqual(loaded.schedule, schedule);
  });

  it("acepta un array de días sin empleado y rechaza contenido no válido", () => {
    const loaded = h.parseScheduleDocument([{ morning: { start: "10:00" } }]);
    assert.equal(loaded.employee, "");
    assert.equal(loaded.schedule[0].morning.start, 600);
    assert.throws(() => h.parseScheduleDocument({ foo: 1 }), /horario válido/);
    assert.throws(() => h.parseScheduleDocument("no es json"));
  });
});
