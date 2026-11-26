/**
 * HorarioPro - Planificador de horarios semanales para múltiples empleados.
 * Turno de mañana (10:00-17:00) y turno de tarde (17:00-24:00) por día.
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

  const { byId, escapeHtml } = utils;

  const STEP_MINUTES = 15;

  const DAYS = [
    "Lunes",
    "Martes",
    "Miércoles",
    "Jueves",
    "Viernes",
    "Sábado",
    "Domingo",
  ];

  const SHIFTS = {
    morning: { label: "Mañana", min: 10 * 60, max: 17 * 60 },
    evening: { label: "Tarde", min: 17 * 60, max: 24 * 60 },
  };

  const SHIFT_KEYS = Object.keys(SHIFTS);

  function formatTime(minutes) {
    const h = Math.floor(minutes / 60);
    const m = minutes % 60;
    return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
  }

  function parseTime(value) {
    if (typeof value === "number") {
      return Number.isInteger(value) && value >= 0 && value <= 1440
        ? value
        : null;
    }
    const match = /^(\d{1,2}):(\d{2})$/.exec(String(value ?? "").trim());
    if (!match) return null;
    const h = Number(match[1]);
    const m = Number(match[2]);
    if (m > 59 || h > 24 || (h === 24 && m !== 0)) return null;
    return h * 60 + m;
  }

  function range(from, to, step = STEP_MINUTES) {
    const values = [];
    for (let t = from; t <= to; t += step) values.push(t);
    return values;
  }

  function getStartOptions(shiftKey, end = null) {
    const { min, max } = SHIFTS[shiftKey];
    const upper = end === null ? max : Math.min(end, max);
    return range(min, upper - STEP_MINUTES);
  }

  function getEndOptions(shiftKey, start = null) {
    const { min, max } = SHIFTS[shiftKey];
    const lower = start === null ? min : Math.max(start, min);
    return range(lower + STEP_MINUTES, max);
  }

  function shiftMinutes(shift) {
    if (!shift || shift.start === null || shift.end === null) return 0;
    return Math.max(0, shift.end - shift.start);
  }

  function isShiftIncomplete(shift) {
    return Boolean(shift) && (shift.start === null) !== (shift.end === null);
  }

  function dayMinutes(day) {
    return SHIFT_KEYS.reduce((acc, key) => acc + shiftMinutes(day[key]), 0);
  }

  function weekMinutes(schedule) {
    return schedule.reduce((acc, day) => acc + dayMinutes(day), 0);
  }

  function formatDuration(minutes) {
    const total = Math.max(0, Math.round(minutes));
    const h = Math.floor(total / 60);
    const m = total % 60;
    return `${h} h ${String(m).padStart(2, "0")} min`;
  }

  function createEmptyShift() {
    return { start: null, end: null };
  }

  function createEmptySchedule() {
    return DAYS.map(() => ({
      morning: createEmptyShift(),
      evening: createEmptyShift(),
    }));
  }

  function normalizeShift(shiftKey, raw) {
    const { min, max } = SHIFTS[shiftKey];
    const valid = (t) =>
      t !== null && t >= min && t <= max && (t - min) % STEP_MINUTES === 0;

    let start = parseTime(raw?.start);
    let end = parseTime(raw?.end);
    if (!valid(start) || start === max) start = null;
    if (!valid(end) || end === min) end = null;
    if (start !== null && end !== null && start >= end) end = null;
    return { start, end };
  }

  function normalizeSchedule(raw) {
    const source = Array.isArray(raw) ? raw : [];
    return DAYS.map((_, i) => ({
      morning: normalizeShift("morning", source[i]?.morning),
      evening: normalizeShift("evening", source[i]?.evening),
    }));
  }

  function updateShiftTime(schedule, dayIndex, shiftKey, field, value) {
    const next = schedule.map((day) => ({
      morning: { ...day.morning },
      evening: { ...day.evening },
    }));
    const shift = { ...next[dayIndex][shiftKey], [field]: parseTime(value) };
    next[dayIndex][shiftKey] = normalizeShift(shiftKey, {
      start: shift.start === null ? null : formatTime(shift.start),
      end: shift.end === null ? null : formatTime(shift.end),
    });
    return next;
  }

  function serializeSchedule(schedule) {
    return schedule.map((day, i) => {
      const out = { day: DAYS[i] };
      for (const key of SHIFT_KEYS) {
        out[key] = {
          start: day[key].start === null ? null : formatTime(day[key].start),
          end: day[key].end === null ? null : formatTime(day[key].end),
        };
      }
      return out;
    });
  }

  const MAX_EMPLOYEE_LENGTH = 80;

  function normalizeEmployeeName(name) {
    return String(name ?? "")
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, MAX_EMPLOYEE_LENGTH);
  }

  function buildScheduleFilename(name) {
    const safe = normalizeEmployeeName(name)
      .replace(/[\\/:*?"<>|\u0000-\u001f\u007f]/g, "")
      .replace(/\s+/g, "_")
      .replace(/_+/g, "_")
      .replace(/^[._]+|[._]+$/g, "");
    return `horario_${safe || "sin_nombre"}.json`;
  }

  function buildScheduleDocument(employee, schedule) {
    return {
      empleado: normalizeEmployeeName(employee),
      horario: serializeSchedule(schedule),
      totalSemanal: formatDuration(weekMinutes(schedule)),
    };
  }

  function parseScheduleDocument(input) {
    const data = typeof input === "string" ? JSON.parse(input) : input;
    if (Array.isArray(data)) {
      return { employee: "", schedule: normalizeSchedule(data) };
    }
    if (data && typeof data === "object" && Array.isArray(data.horario)) {
      return {
        employee: normalizeEmployeeName(data.empleado ?? data.employee),
        schedule: normalizeSchedule(data.horario),
      };
    }
    throw new Error("El archivo no contiene un horario válido.");
  }

  function hasAnyValue(data) {
    return data.some((day) =>
      SHIFT_KEYS.some((key) =>
        day[key].start !== null || day[key].end !== null
      )
    );
  }

  let activeScheduleId = null;
  let schedule = createEmptySchedule();
  let employee = "";
  let printMode = "individual";
  let teamSummaryOpen = true;
  let isMounted = false;
  let isSavingOwnSchedule = false;

  function showToast(message, type = "success") {
    const ui = getUi();
    if (ui && typeof ui.showToast === "function") {
      ui.showToast(message, type);
    }
  }

  function loadActiveFromStore() {
    if (!store) return;
    const record = store.getActiveSchedule();
    activeScheduleId = record.id;
    employee = normalizeEmployeeName(record.employee);
    schedule = normalizeSchedule(record.horario);
    const input = byId("employeeName");
    if (input) input.value = employee;
  }

  function saveState() {
    if (!store || !activeScheduleId) return;
    isSavingOwnSchedule = true;
    try {
      store.saveSchedule({
        id: activeScheduleId,
        employee,
        horario: serializeSchedule(schedule),
      });
    } finally {
      isSavingOwnSchedule = false;
    }
    renderEmployeeTabs();
    renderTeamSummary();
  }

  const SELECT_CLASS =
    "w-full min-w-0 font-mono text-xs sm:text-sm bg-[#141218] border border-[#3e3c46] rounded-xl px-2.5 py-2 text-[#e6e1e5] focus:outline-none focus:border-amber-400 transition disabled:opacity-40";

  function fillSelect(select, options, selected) {
    const current = selected === null ? "" : formatTime(selected);
    const fragment = document.createDocumentFragment();
    const empty = document.createElement("option");
    empty.value = "";
    empty.textContent = "--:--";
    fragment.appendChild(empty);
    for (const t of options) {
      const opt = document.createElement("option");
      opt.value = formatTime(t);
      opt.textContent = formatTime(t);
      fragment.appendChild(opt);
    }
    select.replaceChildren(fragment);
    select.value = current;
  }

  function createTimeSelect(dayIndex, shiftKey, field) {
    const select = document.createElement("select");
    select.className = SELECT_CLASS;
    select.dataset.day = String(dayIndex);
    select.dataset.shift = shiftKey;
    select.dataset.field = field;
    const label = field === "start" ? "inicio" : "fin";
    select.setAttribute(
      "aria-label",
      `${DAYS[dayIndex]}, turno de ${
        SHIFTS[shiftKey].label.toLowerCase()
      }: hora de ${label}`,
    );
    return select;
  }

  function createShiftCell(dayIndex, shiftKey) {
    const td = document.createElement("td");
    td.className = "md:py-3 md:px-3 align-middle";
    td.dataset.shiftCell = shiftKey;

    const accent = shiftKey === "morning" ? "text-amber-300" : "text-[#d0bcff]";
    td.innerHTML = `
      <p class="md:hidden text-[11px] font-bold uppercase tracking-wider ${accent} mb-1.5">
        Turno de ${SHIFTS[shiftKey].label.toLowerCase()}
      </p>
      <div class="flex items-center gap-2">
        <div data-slot="start" class="flex-1 min-w-0"></div>
        <span class="text-[#79747e] text-xs" aria-hidden="true">→</span>
        <div data-slot="end" class="flex-1 min-w-0"></div>
      </div>
      <p data-shift-subtotal class="text-[11px] font-mono mt-1 text-[#938f99]"></p>
    `;
    td.querySelector('[data-slot="start"]').appendChild(
      createTimeSelect(dayIndex, shiftKey, "start"),
    );
    td.querySelector('[data-slot="end"]').appendChild(
      createTimeSelect(dayIndex, shiftKey, "end"),
    );
    return td;
  }

  function buildTable() {
    const body = byId("scheduleBody");
    if (!body) return;
    body.replaceChildren();

    DAYS.forEach((dayName, dayIndex) => {
      const tr = document.createElement("tr");
      tr.dataset.dayRow = String(dayIndex);
      tr.className =
        "grid grid-cols-1 gap-3 p-4 md:table-row md:p-0 hover:bg-[#24222a]/60 transition-colors";

      const dayCell = document.createElement("th");
      dayCell.scope = "row";
      dayCell.className =
        "flex items-center justify-between md:table-cell md:py-3 md:pl-5 md:pr-3 text-left align-middle";
      dayCell.innerHTML = `
        <span class="font-semibold text-sm text-[#f3eff4]">${dayName}</span>
        <span class="md:hidden font-mono font-bold text-sm text-emerald-300" data-day-total-mobile></span>
      `;

      const totalCell = document.createElement("td");
      totalCell.className =
        "hidden md:table-cell md:py-3 md:px-3 text-right align-middle";
      totalCell.innerHTML =
        `<span data-day-total class="font-mono font-bold text-sm"></span>`;

      const actionsCell = document.createElement("td");
      actionsCell.className =
        "flex justify-end md:table-cell md:py-3 md:pl-1 md:pr-5 text-center align-middle no-print";
      actionsCell.innerHTML = `
        <button type="button" data-clear-day="${dayIndex}" class="text-xs text-[#cac4d0] hover:text-rose-200 hover:bg-rose-950/60 border border-transparent hover:border-rose-700/60 px-2.5 py-1.5 rounded-lg transition" title="Vaciar los turnos del ${dayName.toLowerCase()}" aria-label="Vaciar los turnos del ${dayName.toLowerCase()}">
          Vaciar
        </button>
      `;

      tr.append(
        dayCell,
        createShiftCell(dayIndex, "morning"),
        createShiftCell(dayIndex, "evening"),
        totalCell,
        actionsCell,
      );
      body.appendChild(tr);
    });
  }

  function renderShift(row, dayIndex, shiftKey) {
    const shift = schedule[dayIndex][shiftKey];
    const cell = row.querySelector(`[data-shift-cell="${shiftKey}"]`);
    const startSelect = cell.querySelector('select[data-field="start"]');
    const endSelect = cell.querySelector('select[data-field="end"]');

    fillSelect(startSelect, getStartOptions(shiftKey, shift.end), shift.start);
    fillSelect(endSelect, getEndOptions(shiftKey, shift.start), shift.end);

    const subtotal = cell.querySelector("[data-shift-subtotal]");
    const incomplete = isShiftIncomplete(shift);
    const minutes = shiftMinutes(shift);
    for (const select of [startSelect, endSelect]) {
      const missing = incomplete && shift[select.dataset.field] === null;
      select.classList.toggle("border-amber-500", missing);
      select.classList.toggle("border-[#3e3c46]", !missing);
    }
    if (incomplete) {
      subtotal.textContent = shift.start === null
        ? "Falta la hora de inicio"
        : "Falta la hora de fin";
      subtotal.className = "text-[11px] mt-1 text-amber-400";
    } else {
      subtotal.textContent = minutes > 0 ? formatDuration(minutes) : "\u00a0";
      subtotal.className = "text-[11px] font-mono mt-1 text-[#938f99]";
    }
  }

  function renderDay(dayIndex) {
    const row = document.querySelector(`[data-day-row="${dayIndex}"]`);
    if (!row) return;
    for (const key of SHIFT_KEYS) renderShift(row, dayIndex, key);

    const minutes = dayMinutes(schedule[dayIndex]);
    const text = minutes > 0 ? formatDuration(minutes) : "—";
    const total = row.querySelector("[data-day-total]");
    total.textContent = text;
    total.className = `font-mono font-bold text-sm ${
      minutes > 0 ? "text-emerald-300" : "text-[#79747e]"
    }`;
    row.querySelector("[data-day-total-mobile]").textContent = text;
  }

  function renderSummary() {
    if (!byId("weekTotal")) return;
    const total = weekMinutes(schedule);
    const workedDays = schedule.filter((day) => dayMinutes(day) > 0).length;
    const incomplete = schedule.reduce(
      (acc, day) =>
        acc + SHIFT_KEYS.filter((key) => isShiftIncomplete(day[key])).length,
      0,
    );

    byId("weekTotal").textContent = formatDuration(total);
    byId("weekTotalDecimal").textContent = `${
      (total / 60).toLocaleString("es-ES", { maximumFractionDigits: 2 })
    } horas semanales`;
    byId("kpiWeekTotal").textContent = formatDuration(total);
    byId("kpiWorkedDays").textContent = `${workedDays} / ${DAYS.length}`;
    byId("kpiAverage").textContent = workedDays > 0
      ? formatDuration(total / workedDays)
      : "—";

    const warning = byId("incompleteWarning");
    warning.classList.toggle("hidden", incomplete === 0);
    byId("incompleteWarningText").textContent = incomplete === 1
      ? "Hay 1 turno incompleto: no computa hasta fijar sus dos horas."
      : `Hay ${incomplete} turnos incompletos: no computan hasta fijar sus dos horas.`;
  }

  function renderEmployeeTabs() {
    const container = byId("employeeTabsList");
    const deleteBtn = byId("btnDeleteEmployee");
    if (!container || !store) return;

    const list = store.listSchedules();
    if (deleteBtn) deleteBtn.disabled = list.length <= 1;

    container.innerHTML = list
      .map((rec) => {
        const isCurrent = rec.id === activeScheduleId;
        const norm = normalizeSchedule(rec.horario);
        const total = weekMinutes(norm);
        const displayName = rec.employee || "Sin nombre";
        return `
          <button type="button" data-select-employee="${escapeHtml(rec.id)}" class="flex items-center gap-2 px-3 py-1.5 rounded-xl text-xs font-medium border transition shrink-0 ${
            isCurrent
              ? "bg-[#4f378b] text-[#eaddff] border-[#7c3aed]/60 shadow-sm"
              : "bg-[#141218] text-[#cac4d0] border-[#3e3c46] hover:bg-[#2b2930]"
          }">
            <span class="truncate max-w-[140px]">${
              escapeHtml(displayName)
            }</span>
            <span class="font-mono text-[10px] px-1.5 py-0.5 rounded-md ${
              isCurrent
                ? "bg-[#381e72] text-[#eaddff]"
                : "bg-[#26242c] text-amber-300"
            }">${escapeHtml(formatDuration(total))}</span>
          </button>`;
      })
      .join("");
  }

  function renderTeamSummary() {
    const body = byId("teamSummaryBody");
    const totalEl = byId("teamSummaryTotal");
    const countEl = byId("teamSummaryCount");
    if (!body || !store) return;

    const list = store.listSchedules();
    let teamTotalMinutes = 0;

    body.innerHTML = list
      .map((rec) => {
        const norm = normalizeSchedule(rec.horario);
        const morningMin = norm.reduce(
          (acc, d) => acc + shiftMinutes(d.morning),
          0,
        );
        const eveningMin = norm.reduce(
          (acc, d) => acc + shiftMinutes(d.evening),
          0,
        );
        const totalMin = morningMin + eveningMin;
        const workedDays = norm.filter((d) => dayMinutes(d) > 0).length;
        teamTotalMinutes += totalMin;
        const isCurrent = rec.id === activeScheduleId;
        const name = rec.employee || "Sin nombre";

        return `
          <tr data-summary-employee="${escapeHtml(rec.id)}" class="cursor-pointer transition ${
            isCurrent ? "bg-[#29223a]/50" : "hover:bg-[#24222a]/60"
          }">
            <td class="py-2.5 pl-5 pr-3 font-semibold text-[#f3eff4]">${
              escapeHtml(name)
            }</td>
            <td class="py-2.5 px-3 text-center font-mono text-xs text-[#cac4d0]">${workedDays} / 7</td>
            <td class="py-2.5 px-3 text-right font-mono text-xs text-amber-300">${
              formatDuration(morningMin)
            }</td>
            <td class="py-2.5 px-3 text-right font-mono text-xs text-[#d0bcff]">${
              formatDuration(eveningMin)
            }</td>
            <td class="py-2.5 pl-3 pr-5 text-right font-mono font-bold text-emerald-300">${
              formatDuration(totalMin)
            }</td>
          </tr>`;
      })
      .join("");

    if (totalEl) totalEl.textContent = formatDuration(teamTotalMinutes);
    if (countEl) {
      countEl.textContent = `${list.length} empleado${
        list.length === 1 ? "" : "s"
      } · ${formatDuration(teamTotalMinutes)}`;
    }
  }

  function printTime(minutes) {
    return minutes === null ? "—" : formatTime(minutes);
  }

  function renderIndividualPrintSheet() {
    const sheet = byId("printSheet");
    if (!sheet) return;

    const total = weekMinutes(schedule);
    const printedAt = new Date().toLocaleDateString("es-ES", {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
    });
    const employeeHtml = employee
      ? `<span class="font-bold text-[16pt]">${escapeHtml(employee)}</span>`
      : `<span class="inline-block w-[90mm] border-b border-black">&nbsp;</span>`;

    const rows = schedule
      .map((day, i) => {
        const minutes = dayMinutes(day);
        const cells = SHIFT_KEYS.map(
          (key) =>
            `<td class="ps-cell text-center">${printTime(day[key].start)}</td>
             <td class="ps-cell text-center">${printTime(day[key].end)}</td>`,
        ).join("");
        return `
          <tr>
            <th scope="row" class="ps-cell text-left font-sans font-semibold">${
              DAYS[i]
            }</th>
            ${cells}
            <td class="ps-cell text-right font-bold">${
              minutes > 0 ? formatDuration(minutes) : "—"
            }</td>
          </tr>`;
      })
      .join("");

    sheet.innerHTML = `
      <div class="flex items-end justify-between border-b-2 border-black pb-[3mm] mb-[6mm]">
        <div>
          <p class="text-[9pt] uppercase tracking-[0.2em] text-neutral-600">Horario semanal</p>
          <p class="mt-[2mm] text-[11pt]">Empleado: ${employeeHtml}</p>
        </div>
        <p class="text-[9pt] text-neutral-600">Impreso el ${printedAt}</p>
      </div>

      <table class="ps-table w-full table-fixed border-collapse text-[11.5pt] font-mono">
        <colgroup>
          <col style="width: 19%">
          <col style="width: 14%"><col style="width: 14%">
          <col style="width: 14%"><col style="width: 14%">
          <col style="width: 25%">
        </colgroup>
        <thead>
          <tr>
            <th rowspan="2" scope="col" class="ps-cell ps-head text-left">Día</th>
            <th colspan="2" scope="colgroup" class="ps-cell ps-head">Turno de mañana</th>
            <th colspan="2" scope="colgroup" class="ps-cell ps-head">Turno de tarde</th>
            <th rowspan="2" scope="col" class="ps-cell ps-head text-right">Total día</th>
          </tr>
          <tr>
            <th scope="col" class="ps-cell ps-sub">Inicio</th>
            <th scope="col" class="ps-cell ps-sub">Fin</th>
            <th scope="col" class="ps-cell ps-sub">Inicio</th>
            <th scope="col" class="ps-cell ps-sub">Fin</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
        <tfoot>
          <tr>
            <th scope="row" colspan="5" class="ps-cell ps-head text-right uppercase">Total horas semanales</th>
            <td class="ps-cell ps-head text-right font-mono font-bold text-[13pt]">${
              formatDuration(total)
            }</td>
          </tr>
        </tfoot>
      </table>

      <p class="mt-[4mm] text-[8.5pt] text-neutral-600">
        Turno de mañana: 10:00–17:00 · Turno de tarde: 17:00–24:00 ·
        Total en horas decimales: ${
          (total / 60).toLocaleString("es-ES", { maximumFractionDigits: 2 })
        } h
      </p>
    `;
  }

  function renderTeamPrintSheet() {
    const sheet = byId("printSheet");
    if (!sheet || !store) return;

    const list = store.listSchedules();
    const printedAt = new Date().toLocaleDateString("es-ES", {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
    });

    let teamTotal = 0;
    const rows = list
      .map((rec) => {
        const norm = normalizeSchedule(rec.horario);
        const total = weekMinutes(norm);
        teamTotal += total;
        const dayCells = norm
          .map((d) => {
            const parts = [];
            if (d.morning.start !== null && d.morning.end !== null) {
              parts.push(`${formatTime(d.morning.start)}-${formatTime(d.morning.end)}`);
            }
            if (d.evening.start !== null && d.evening.end !== null) {
              parts.push(`${formatTime(d.evening.start)}-${formatTime(d.evening.end)}`);
            }
            return `<td class="ps-cell text-center text-[7.5pt] leading-tight">${
              parts.length > 0 ? parts.join("<br>") : "—"
            }</td>`;
          })
          .join("");

        return `
          <tr>
            <th scope="row" class="ps-cell text-left font-sans font-semibold text-[9pt]">${
              escapeHtml(rec.employee || "Sin nombre")
            }</th>
            ${dayCells}
            <td class="ps-cell text-right font-bold text-[9pt]">${
              formatDuration(total)
            }</td>
          </tr>`;
      })
      .join("");

    sheet.innerHTML = `
      <div class="flex items-end justify-between border-b-2 border-black pb-[3mm] mb-[6mm]">
        <div>
          <p class="text-[9pt] uppercase tracking-[0.2em] text-neutral-600">Cuadrante semanal del equipo</p>
          <p class="mt-[1mm] text-[14pt] font-bold">Resumen de turnos (${list.length} empleados)</p>
        </div>
        <p class="text-[9pt] text-neutral-600">Impreso el ${printedAt}</p>
      </div>
      <table class="ps-table w-full table-fixed border-collapse font-mono">
        <thead>
          <tr>
            <th scope="col" class="ps-cell ps-head text-left" style="width:18%">Empleado</th>
            ${DAYS.map((d) => `<th scope="col" class="ps-cell ps-head text-center">${d.slice(0, 3)}</th>`).join("")}
            <th scope="col" class="ps-cell ps-head text-right" style="width:14%">Total</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
        <tfoot>
          <tr>
            <th scope="row" colspan="8" class="ps-cell ps-head text-right uppercase">Total equipo</th>
            <td class="ps-cell ps-head text-right font-bold">${
              formatDuration(teamTotal)
            }</td>
          </tr>
        </tfoot>
      </table>
    `;
  }

  function renderPrintSheet() {
    if (printMode === "team") {
      renderTeamPrintSheet();
    } else {
      renderIndividualPrintSheet();
    }
  }

  function renderAll() {
    DAYS.forEach((_, i) => renderDay(i));
    renderSummary();
    renderEmployeeTabs();
    renderTeamSummary();
    renderPrintSheet();
    renderFilenameHint();
  }

  function commit(dayIndex = null) {
    if (dayIndex === null) {
      DAYS.forEach((_, i) => renderDay(i));
    } else {
      renderDay(dayIndex);
    }
    renderSummary();
    saveState();
    renderPrintSheet();
  }

  async function saveScheduleFile() {
    if (!employee) {
      showToast(
        "Introduce el nombre del empleado antes de guardar el horario.",
        "warning",
      );
      byId("employeeName")?.focus();
      return;
    }

    const filename = buildScheduleFilename(employee);
    const content = `${
      JSON.stringify(buildScheduleDocument(employee, schedule), null, 2)
    }\n`;

    const res = await utils.saveTextFile({
      content,
      filename,
      mime: "application/json",
      description: "Horario semanal (*.json)",
      extensions: [".json"],
    });

    if (!res.saved) return;
    showToast(
      res.method === "picker" || res.method === "overwrite"
        ? `"${res.name}" guardado correctamente.`
        : `"${filename}" descargado.`,
    );
  }

  function applyLoadedDocument(text, sourceName) {
    try {
      const loaded = parseScheduleDocument(text);
      if (store) {
        const isCurrentBlank = !employee && !hasAnyValue(schedule);
        if (isCurrentBlank) {
          employee = loaded.employee;
          schedule = loaded.schedule;
          byId("employeeName").value = employee;
          commit();
        } else {
          const existing = loaded.employee
            ? store.listSchedules().find(
              (s) =>
                utils.foldText(s.employee) ===
                  utils.foldText(loaded.employee),
            )
            : null;
          if (existing) {
            activeScheduleId = existing.id;
            employee = loaded.employee;
            schedule = loaded.schedule;
            byId("employeeName").value = employee;
            commit();
          } else {
            const created = store.createSchedule(
              loaded.employee,
              serializeSchedule(loaded.schedule),
            );
            activeScheduleId = created.id;
            employee = created.employee;
            schedule = normalizeSchedule(created.horario);
            byId("employeeName").value = employee;
            renderAll();
          }
        }
      } else {
        employee = loaded.employee;
        schedule = loaded.schedule;
        byId("employeeName").value = employee;
        renderAll();
      }
      showToast(`Horario cargado desde "${sourceName}".`);
    } catch (err) {
      showToast(`No se pudo abrir "${sourceName}": ${err.message}`, "warning");
    }
  }

  function renderFilenameHint() {
    const hint = byId("filenameHint");
    if (hint) hint.textContent = buildScheduleFilename(employee);
  }

  function switchEmployee(id) {
    if (!store || !id || id === activeScheduleId) return;
    const found = store.setActiveSchedule(id);
    if (!found) return;
    loadActiveFromStore();
    renderAll();
  }

  function bindEvents() {
    const body = byId("scheduleBody");
    body?.addEventListener("change", (event) => {
      const select = event.target.closest("select[data-field]");
      if (!select) return;
      const dayIndex = Number(select.dataset.day);
      schedule = updateShiftTime(
        schedule,
        dayIndex,
        select.dataset.shift,
        select.dataset.field,
        select.value,
      );
      commit(dayIndex);
    });

    body?.addEventListener("click", (event) => {
      const button = event.target.closest("[data-clear-day]");
      if (!button) return;
      const dayIndex = Number(button.dataset.clearDay);
      schedule = schedule.map((day, i) =>
        i === dayIndex
          ? { morning: createEmptyShift(), evening: createEmptyShift() }
          : day
      );
      commit(dayIndex);
    });

    const nameInput = byId("employeeName");
    nameInput?.addEventListener("input", () => {
      employee = normalizeEmployeeName(nameInput.value);
      renderPrintSheet();
      renderFilenameHint();
      saveState();
    });
    nameInput?.addEventListener("blur", () => {
      nameInput.value = employee;
    });

    byId("employeeTabsList")?.addEventListener("click", (event) => {
      const btn = event.target.closest("[data-select-employee]");
      if (!btn) return;
      switchEmployee(btn.dataset.selectEmployee);
    });

    byId("teamSummaryBody")?.addEventListener("click", (event) => {
      const row = event.target.closest("[data-summary-employee]");
      if (!row) return;
      switchEmployee(row.dataset.summaryEmployee);
    });

    byId("btnToggleTeamSummary")?.addEventListener("click", () => {
      teamSummaryOpen = !teamSummaryOpen;
      byId("teamSummaryPanel")?.classList.toggle("hidden", !teamSummaryOpen);
      byId("teamSummaryChevron")?.classList.toggle("rotate-180", teamSummaryOpen);
    });

    byId("btnNewEmployee")?.addEventListener("click", () => {
      if (!store) return;
      const created = store.createSchedule("");
      activeScheduleId = created.id;
      employee = "";
      schedule = createEmptySchedule();
      byId("employeeName").value = "";
      renderAll();
      byId("employeeName")?.focus();
      showToast("Nuevo empleado añadido a la plantilla.");
    });

    byId("btnDuplicateEmployee")?.addEventListener("click", () => {
      if (!store || !activeScheduleId) return;
      const copy = store.duplicateSchedule(activeScheduleId);
      if (copy) {
        loadActiveFromStore();
        renderAll();
        byId("employeeName")?.focus();
        showToast("Horario duplicado.");
      }
    });

    byId("btnDeleteEmployee")?.addEventListener("click", () => {
      if (!store || !activeScheduleId) return;
      if (store.listSchedules().length <= 1) {
        showToast("Debe quedar al menos un horario.", "warning");
        return;
      }
      const ui = getUi();
      const label = employee || "este empleado";
      const doDelete = () => {
        store.deleteSchedule(activeScheduleId);
        loadActiveFromStore();
        renderAll();
        showToast(`Horario de «${label}» eliminado.`);
      };
      if (ui) {
        ui.askConfirm(
          {
            title: "¿Eliminar horario?",
            message:
              `Se eliminará el horario de «${label}» del almacenamiento local.`,
            confirmLabel: "Sí, eliminar",
            danger: true,
          },
          doDelete,
        );
      } else {
        doDelete();
      }
    });

    byId("btnClearWeek")?.addEventListener("click", () => {
      if (!hasAnyValue(schedule)) return;
      const ui = getUi();
      const doClear = () => {
        schedule = createEmptySchedule();
        commit();
        showToast("Turnos de la semana vaciados.");
      };
      if (ui) {
        ui.askConfirm(
          {
            title: "¿Vaciar todos los turnos de la semana?",
            message:
              "Se limpiarán los turnos de mañana y tarde de los 7 días para el empleado actual.",
            confirmLabel: "Sí, vaciar semana",
            danger: true,
          },
          doClear,
        );
      } else {
        doClear();
      }
    });

    byId("btnSave")?.addEventListener("click", saveScheduleFile);

    const fileInput = byId("scheduleFileInput");
    byId("btnOpen")?.addEventListener("click", () => fileInput?.click());
    fileInput?.addEventListener("change", async () => {
      const file = fileInput.files?.[0];
      fileInput.value = "";
      if (!file) return;
      applyLoadedDocument(await file.text(), file.name);
    });

    byId("btnPrint")?.addEventListener("click", () => {
      printMode = "individual";
      renderPrintSheet();
      window.print();
    });

    byId("btnPrintTeam")?.addEventListener("click", () => {
      printMode = "team";
      renderPrintSheet();
      window.print();
    });

    let screenTitle = document.title;
    window.addEventListener("beforeprint", () => {
      const ui = getUi();
      if (ui && ui.getActiveView() !== "horarios") return;
      renderPrintSheet();
      screenTitle = document.title;
      document.title = printMode === "team"
        ? "horario_equipo"
        : buildScheduleFilename(employee).replace(/\.json$/, "");
    });
    window.addEventListener("afterprint", () => {
      const ui = getUi();
      if (ui && ui.getActiveView() !== "horarios") return;
      document.title = screenTitle;
    });

    document.addEventListener("keydown", (event) => {
      const ui = getUi();
      if (ui && ui.getActiveView() !== "horarios") return;
      const isMod = event.metaKey || event.ctrlKey;
      if (isMod && event.key.toLowerCase() === "s") {
        event.preventDefault();
        saveScheduleFile();
      }
    });
  }

  function mount() {
    if (isMounted) return;
    isMounted = true;

    loadActiveFromStore();
    buildTable();
    bindEvents();
    renderAll();

    if (store) {
      store.subscribe("schedules", () => {
        if (isSavingOwnSchedule) return;
        loadActiveFromStore();
        renderAll();
      });
    }
  }

  function onActivate() {
    if (!store) return;
    loadActiveFromStore();
    renderAll();
  }

  function onDeactivate() {}

  root.EP_VIEWS = root.EP_VIEWS || {};
  root.EP_VIEWS.horarios = {
    mount,
    onActivate,
    onDeactivate,
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = {
      STEP_MINUTES,
      DAYS,
      SHIFTS,
      formatTime,
      parseTime,
      getStartOptions,
      getEndOptions,
      shiftMinutes,
      isShiftIncomplete,
      dayMinutes,
      weekMinutes,
      formatDuration,
      createEmptySchedule,
      normalizeShift,
      normalizeSchedule,
      updateShiftTime,
      serializeSchedule,
      hasAnyValue,
      normalizeEmployeeName,
      buildScheduleFilename,
      buildScheduleDocument,
      parseScheduleDocument,
    };
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
