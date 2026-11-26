"""DOM view controller for Horarios (weekly staff schedules)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import js

from escandallopro.domain.horarios import (
    DAYS,
    SHIFT_KEYS,
    SHIFTS,
    ShiftKey,
    build_schedule_document,
    build_schedule_filename,
    create_empty_schedule,
    create_empty_shift,
    day_minutes,
    format_decimal_hours,
    format_duration,
    format_time,
    get_end_options,
    get_start_options,
    has_any_value,
    is_shift_incomplete,
    normalize_employee_name,
    normalize_schedule,
    parse_schedule_document,
    serialize_schedule,
    shift_minutes,
    update_shift_time,
    week_minutes,
)
from escandallopro.domain.models import DaySchedule
from escandallopro.domain.store import Store
from escandallopro.domain.utils import escape_html, fold_text

from .bridge import EventRegistry, by_id, closest, first_file, qs, save_text_file
from .ui import AppUI

SELECT_CLASS = (
    "w-full min-w-0 font-mono text-xs sm:text-sm bg-[#141218] border border-[#3e3c46] "
    "rounded-xl px-2.5 py-2 text-[#e6e1e5] focus:outline-none focus:border-amber-400 "
    "transition disabled:opacity-40"
)


class HorariosView:
    """View controller for #horarios."""

    def __init__(self, store: Store, ui: AppUI) -> None:
        self._store = store
        self._ui = ui
        self._events = EventRegistry()
        self._active_schedule_id: str | None = None
        self._schedule: list[DaySchedule] = create_empty_schedule()
        self._employee = ""
        self._print_mode = "individual"
        self._team_summary_open = True
        self._is_mounted = False
        self._is_saving_own_schedule = False
        self._screen_title = ""

    def _show_toast(self, message: str, toast_type: str = "success") -> None:
        self._ui.show_toast(message, toast_type)

    def _load_active_from_store(self) -> None:
        record = self._store.get_active_schedule()
        self._active_schedule_id = record["id"]
        self._employee = normalize_employee_name(record["employee"])
        self._schedule = normalize_schedule(record["horario"])
        name_input = by_id("employeeName")
        if name_input is not None:
            name_input.value = self._employee

    def _save_state(self) -> None:
        if not self._active_schedule_id:
            return
        self._is_saving_own_schedule = True
        try:
            self._store.save_schedule(
                {
                    "id": self._active_schedule_id,
                    "employee": self._employee,
                    "horario": serialize_schedule(self._schedule),
                }
            )
        finally:
            self._is_saving_own_schedule = False
        self._render_employee_tabs()
        self._render_team_summary()

    @staticmethod
    def _fill_select(select: Any, options: list[int], selected: int | None) -> None:
        current = "" if selected is None else format_time(selected)
        fragment = js.document.createDocumentFragment()
        empty = js.document.createElement("option")
        empty.value = ""
        empty.textContent = "--:--"
        fragment.appendChild(empty)
        for t in options:
            opt = js.document.createElement("option")
            formatted = format_time(t)
            opt.value = formatted
            opt.textContent = formatted
            fragment.appendChild(opt)
        select.replaceChildren(fragment)
        select.value = current

    @staticmethod
    def _create_time_select(day_index: int, shift_key: str, field: str) -> Any:
        select = js.document.createElement("select")
        select.className = SELECT_CLASS
        select.dataset.day = str(day_index)
        select.dataset.shift = shift_key
        select.dataset.field = field
        label = "inicio" if field == "start" else "fin"
        select.setAttribute(
            "aria-label",
            f"{DAYS[day_index]}, turno de {SHIFTS[shift_key]['label'].lower()}: hora de {label}",
        )
        return select

    def _create_shift_cell(self, day_index: int, shift_key: str) -> Any:
        td = js.document.createElement("td")
        td.className = "md:py-3 md:px-3 align-middle"
        td.dataset.shiftCell = shift_key

        accent = "text-amber-300" if shift_key == "morning" else "text-[#d0bcff]"
        td.innerHTML = (
            f'<p class="md:hidden text-[11px] font-bold uppercase tracking-wider {accent} mb-1.5">'
            f"Turno de {SHIFTS[shift_key]['label'].lower()}</p>"
            '<div class="flex items-center gap-2">'
            '<div data-slot="start" class="flex-1 min-w-0"></div>'
            '<span class="text-[#79747e] text-xs" aria-hidden="true">→</span>'
            '<div data-slot="end" class="flex-1 min-w-0"></div>'
            "</div>"
            '<p data-shift-subtotal class="text-[11px] font-mono mt-1 text-[#938f99]"></p>'
        )
        qs('[data-slot="start"]', td).appendChild(
            self._create_time_select(day_index, shift_key, "start")
        )
        qs('[data-slot="end"]', td).appendChild(
            self._create_time_select(day_index, shift_key, "end")
        )
        return td

    def _build_table(self) -> None:
        body = by_id("scheduleBody")
        if body is None:
            return
        body.replaceChildren()

        for day_index, day_name in enumerate(DAYS):
            tr = js.document.createElement("tr")
            tr.dataset.dayRow = str(day_index)
            tr.className = (
                "grid grid-cols-1 gap-3 p-4 md:table-row md:p-0 "
                "hover:bg-[#24222a]/60 transition-colors"
            )

            day_cell = js.document.createElement("th")
            day_cell.scope = "row"
            day_cell.className = (
                "flex items-center justify-between md:table-cell md:py-3 "
                "md:pl-5 md:pr-3 text-left align-middle"
            )
            day_cell.innerHTML = (
                f'<span class="font-semibold text-sm text-[#f3eff4]">{day_name}</span>'
                '<span class="md:hidden font-mono font-bold text-sm text-emerald-300" data-day-total-mobile></span>'
            )

            total_cell = js.document.createElement("td")
            total_cell.className = (
                "hidden md:table-cell md:py-3 md:px-3 text-right align-middle"
            )
            total_cell.innerHTML = (
                '<span data-day-total class="font-mono font-bold text-sm"></span>'
            )

            actions_cell = js.document.createElement("td")
            actions_cell.className = (
                "flex justify-end md:table-cell md:py-3 md:pl-1 md:pr-5 "
                "text-center align-middle no-print"
            )
            actions_cell.innerHTML = (
                f'<button type="button" data-clear-day="{day_index}" '
                'class="text-xs text-[#cac4d0] hover:text-rose-200 hover:bg-rose-950/60 '
                'border border-transparent hover:border-rose-700/60 px-2.5 py-1.5 rounded-lg transition" '
                f'title="Vaciar los turnos del {day_name.lower()}" '
                f'aria-label="Vaciar los turnos del {day_name.lower()}">Vaciar</button>'
            )

            tr.append(
                day_cell,
                self._create_shift_cell(day_index, "morning"),
                self._create_shift_cell(day_index, "evening"),
                total_cell,
                actions_cell,
            )
            body.appendChild(tr)

    def _render_shift(self, row: Any, day_index: int, shift_key: ShiftKey) -> None:
        shift = self._schedule[day_index][shift_key]
        cell = qs(f'[data-shift-cell="{shift_key}"]', row)
        start_select = qs('select[data-field="start"]', cell)
        end_select = qs('select[data-field="end"]', cell)

        self._fill_select(
            start_select, get_start_options(shift_key, shift["end"]), shift["start"]
        )
        self._fill_select(
            end_select, get_end_options(shift_key, shift["start"]), shift["end"]
        )

        subtotal = qs("[data-shift-subtotal]", cell)
        incomplete = is_shift_incomplete(shift)
        minutes = shift_minutes(shift)

        for sel in (start_select, end_select):
            missing = incomplete and shift[sel.dataset.field] is None
            sel.classList.toggle("border-amber-500", missing)
            sel.classList.toggle("border-[#3e3c46]", not missing)

        if incomplete:
            subtotal.textContent = (
                "Falta la hora de inicio"
                if shift["start"] is None
                else "Falta la hora de fin"
            )
            subtotal.className = "text-[11px] mt-1 text-amber-400"
        else:
            subtotal.textContent = format_duration(minutes) if minutes > 0 else "\u00a0"
            subtotal.className = "text-[11px] font-mono mt-1 text-[#938f99]"

    def _render_day(self, day_index: int) -> None:
        row = qs(f'[data-day-row="{day_index}"]')
        if row is None:
            return
        for key in SHIFT_KEYS:
            self._render_shift(row, day_index, key)

        minutes = day_minutes(self._schedule[day_index])
        text = format_duration(minutes) if minutes > 0 else "—"
        total = qs("[data-day-total]", row)
        total.textContent = text
        color = "text-emerald-300" if minutes > 0 else "text-[#79747e]"
        total.className = f"font-mono font-bold text-sm {color}"
        qs("[data-day-total-mobile]", row).textContent = text

    def _render_summary(self) -> None:
        week_total_el = by_id("weekTotal")
        if week_total_el is None:
            return
        total = week_minutes(self._schedule)
        worked_days = sum(1 for day in self._schedule if day_minutes(day) > 0)
        incomplete = sum(
            1
            for day in self._schedule
            for key in SHIFT_KEYS
            if is_shift_incomplete(day[key])
        )

        week_total_el.textContent = format_duration(total)
        by_id(
            "weekTotalDecimal"
        ).textContent = f"{format_decimal_hours(total)} horas semanales"
        by_id("kpiWeekTotal").textContent = format_duration(total)
        by_id("kpiWorkedDays").textContent = f"{worked_days} / {len(DAYS)}"
        by_id("kpiAverage").textContent = (
            format_duration(total / worked_days) if worked_days > 0 else "—"
        )

        warning = by_id("incompleteWarning")
        warning.classList.toggle("hidden", incomplete == 0)
        by_id("incompleteWarningText").textContent = (
            "Hay 1 turno incompleto: no computa hasta fijar sus dos horas."
            if incomplete == 1
            else f"Hay {incomplete} turnos incompletos: no computan hasta fijar sus dos horas."
        )

    def _render_employee_tabs(self) -> None:
        container = by_id("employeeTabsList")
        delete_btn = by_id("btnDeleteEmployee")
        if container is None:
            return

        schedules_list = self._store.list_schedules()
        if delete_btn is not None:
            delete_btn.disabled = len(schedules_list) <= 1

        parts: list[str] = []
        for rec in schedules_list:
            is_current = rec["id"] == self._active_schedule_id
            norm = normalize_schedule(rec["horario"])
            total = week_minutes(norm)
            display_name = rec["employee"] or "Sin nombre"
            btn_cls = (
                "bg-[#4f378b] text-[#eaddff] border-[#7c3aed]/60 shadow-sm"
                if is_current
                else "bg-[#141218] text-[#cac4d0] border-[#3e3c46] hover:bg-[#2b2930]"
            )
            badge_cls = (
                "bg-[#381e72] text-[#eaddff]"
                if is_current
                else "bg-[#26242c] text-amber-300"
            )
            parts.append(
                f'<button type="button" data-select-employee="{escape_html(rec["id"])}" '
                f'class="flex items-center gap-2 px-3 py-1.5 rounded-xl text-xs font-medium border transition shrink-0 {btn_cls}">'
                f'<span class="truncate max-w-[140px]">{escape_html(display_name)}</span>'
                f'<span class="font-mono text-[10px] px-1.5 py-0.5 rounded-md {badge_cls}">'
                f"{escape_html(format_duration(total))}</span></button>"
            )
        container.innerHTML = "".join(parts)

    def _render_team_summary(self) -> None:
        body = by_id("teamSummaryBody")
        total_el = by_id("teamSummaryTotal")
        count_el = by_id("teamSummaryCount")
        if body is None:
            return

        schedules_list = self._store.list_schedules()
        team_total_minutes = 0
        rows: list[str] = []

        for rec in schedules_list:
            norm = normalize_schedule(rec["horario"])
            morning_min = sum(shift_minutes(d["morning"]) for d in norm)
            evening_min = sum(shift_minutes(d["evening"]) for d in norm)
            total_min = morning_min + evening_min
            worked_days = sum(1 for d in norm if day_minutes(d) > 0)
            team_total_minutes += total_min
            is_current = rec["id"] == self._active_schedule_id
            name = rec["employee"] or "Sin nombre"
            row_cls = "bg-[#29223a]/50" if is_current else "hover:bg-[#24222a]/60"
            rows.append(
                f'<tr data-summary-employee="{escape_html(rec["id"])}" class="cursor-pointer transition {row_cls}">'
                f'<td class="py-2.5 pl-5 pr-3 font-semibold text-[#f3eff4]">{escape_html(name)}</td>'
                f'<td class="py-2.5 px-3 text-center font-mono text-xs text-[#cac4d0]">{worked_days} / 7</td>'
                f'<td class="py-2.5 px-3 text-right font-mono text-xs text-amber-300">{format_duration(morning_min)}</td>'
                f'<td class="py-2.5 px-3 text-right font-mono text-xs text-[#d0bcff]">{format_duration(evening_min)}</td>'
                f'<td class="py-2.5 pl-3 pr-5 text-right font-mono font-bold text-emerald-300">{format_duration(total_min)}</td>'
                "</tr>"
            )

        body.innerHTML = "".join(rows)
        if total_el is not None:
            total_el.textContent = format_duration(team_total_minutes)
        if count_el is not None:
            n = len(schedules_list)
            count_el.textContent = (
                f"{n} empleado{'' if n == 1 else 's'} · "
                f"{format_duration(team_total_minutes)}"
            )

    @staticmethod
    def _print_time(minutes: int | None) -> str:
        return "—" if minutes is None else format_time(minutes)

    def _render_individual_print_sheet(self) -> None:
        sheet = by_id("printSheet")
        if sheet is None:
            return

        total = week_minutes(self._schedule)
        printed_at = datetime.now().strftime("%d/%m/%Y")
        employee_html = (
            f'<span class="font-bold text-[16pt]">{escape_html(self._employee)}</span>'
            if self._employee
            else '<span class="inline-block w-[90mm] border-b border-black">&nbsp;</span>'
        )

        rows_html: list[str] = []
        for i, day in enumerate(self._schedule):
            minutes = day_minutes(day)
            cells = "".join(
                f'<td class="ps-cell text-center">{self._print_time(day[key]["start"])}</td>'
                f'<td class="ps-cell text-center">{self._print_time(day[key]["end"])}</td>'
                for key in SHIFT_KEYS
            )
            total_label = format_duration(minutes) if minutes > 0 else "—"
            rows_html.append(
                "<tr>"
                f'<th scope="row" class="ps-cell text-left font-sans font-semibold">{DAYS[i]}</th>'
                f"{cells}"
                f'<td class="ps-cell text-right font-bold">{total_label}</td>'
                "</tr>"
            )

        sheet.innerHTML = (
            '<div class="flex items-end justify-between border-b-2 border-black pb-[3mm] mb-[6mm]">'
            "<div>"
            '<p class="text-[9pt] uppercase tracking-[0.2em] text-neutral-600">Horario semanal</p>'
            f'<p class="mt-[2mm] text-[11pt]">Empleado: {employee_html}</p>'
            "</div>"
            f'<p class="text-[9pt] text-neutral-600">Impreso el {printed_at}</p>'
            "</div>"
            '<table class="ps-table w-full table-fixed border-collapse text-[11.5pt] font-mono">'
            "<colgroup>"
            '<col style="width: 19%">'
            '<col style="width: 14%"><col style="width: 14%">'
            '<col style="width: 14%"><col style="width: 14%">'
            '<col style="width: 25%">'
            "</colgroup>"
            "<thead>"
            "<tr>"
            '<th rowspan="2" scope="col" class="ps-cell ps-head text-left">Día</th>'
            '<th colspan="2" scope="colgroup" class="ps-cell ps-head">Turno de mañana</th>'
            '<th colspan="2" scope="colgroup" class="ps-cell ps-head">Turno de tarde</th>'
            '<th rowspan="2" scope="col" class="ps-cell ps-head text-right">Total día</th>'
            "</tr>"
            "<tr>"
            '<th scope="col" class="ps-cell ps-sub">Inicio</th>'
            '<th scope="col" class="ps-cell ps-sub">Fin</th>'
            '<th scope="col" class="ps-cell ps-sub">Inicio</th>'
            '<th scope="col" class="ps-cell ps-sub">Fin</th>'
            "</tr>"
            "</thead>"
            f"<tbody>{''.join(rows_html)}</tbody>"
            "<tfoot>"
            "<tr>"
            '<th scope="row" colspan="5" class="ps-cell ps-head text-right uppercase">Total horas semanales</th>'
            f'<td class="ps-cell ps-head text-right font-mono font-bold text-[13pt]">{format_duration(total)}</td>'
            "</tr>"
            "</tfoot>"
            "</table>"
            '<p class="mt-[4mm] text-[8.5pt] text-neutral-600">'
            "Turno de mañana: 10:00–17:00 · Turno de tarde: 17:00–24:00 · "
            f"Total en horas decimales: {format_decimal_hours(total)} h"
            "</p>"
        )

    def _render_team_print_sheet(self) -> None:
        sheet = by_id("printSheet")
        if sheet is None:
            return

        schedules_list = self._store.list_schedules()
        printed_at = datetime.now().strftime("%d/%m/%Y")
        team_total = 0
        rows_html: list[str] = []

        for rec in schedules_list:
            norm = normalize_schedule(rec["horario"])
            total = week_minutes(norm)
            team_total += total
            day_cells: list[str] = []
            for d in norm:
                parts: list[str] = []
                if (
                    d["morning"]["start"] is not None
                    and d["morning"]["end"] is not None
                ):
                    parts.append(
                        f"{format_time(d['morning']['start'])}-{format_time(d['morning']['end'])}"
                    )
                if (
                    d["evening"]["start"] is not None
                    and d["evening"]["end"] is not None
                ):
                    parts.append(
                        f"{format_time(d['evening']['start'])}-{format_time(d['evening']['end'])}"
                    )
                cell_body = "<br>".join(parts) if parts else "—"
                day_cells.append(
                    f'<td class="ps-cell text-center text-[7.5pt] leading-tight">{cell_body}</td>'
                )

            rows_html.append(
                "<tr>"
                f'<th scope="row" class="ps-cell text-left font-sans font-semibold text-[9pt]">{escape_html(rec["employee"] or "Sin nombre")}</th>'
                f"{''.join(day_cells)}"
                f'<td class="ps-cell text-right font-bold text-[9pt]">{format_duration(total)}</td>'
                "</tr>"
            )

        day_headers = "".join(
            f'<th scope="col" class="ps-cell ps-head text-center">{d[:3]}</th>'
            for d in DAYS
        )

        sheet.innerHTML = (
            '<div class="flex items-end justify-between border-b-2 border-black pb-[3mm] mb-[6mm]">'
            "<div>"
            '<p class="text-[9pt] uppercase tracking-[0.2em] text-neutral-600">Cuadrante semanal del equipo</p>'
            f'<p class="mt-[1mm] text-[14pt] font-bold">Resumen de turnos ({len(schedules_list)} empleados)</p>'
            "</div>"
            f'<p class="text-[9pt] text-neutral-600">Impreso el {printed_at}</p>'
            "</div>"
            '<table class="ps-table w-full table-fixed border-collapse font-mono">'
            "<thead><tr>"
            '<th scope="col" class="ps-cell ps-head text-left" style="width:18%">Empleado</th>'
            f"{day_headers}"
            '<th scope="col" class="ps-cell ps-head text-right" style="width:14%">Total</th>'
            "</tr></thead>"
            f"<tbody>{''.join(rows_html)}</tbody>"
            "<tfoot><tr>"
            '<th scope="row" colspan="8" class="ps-cell ps-head text-right uppercase">Total equipo</th>'
            f'<td class="ps-cell ps-head text-right font-bold">{format_duration(team_total)}</td>'
            "</tr></tfoot>"
            "</table>"
        )

    def _render_print_sheet(self) -> None:
        if self._print_mode == "team":
            self._render_team_print_sheet()
        else:
            self._render_individual_print_sheet()

    def _render_filename_hint(self) -> None:
        hint = by_id("filenameHint")
        if hint is not None:
            hint.textContent = build_schedule_filename(self._employee)

    def _render_all(self) -> None:
        for i in range(len(DAYS)):
            self._render_day(i)
        self._render_summary()
        self._render_employee_tabs()
        self._render_team_summary()
        self._render_print_sheet()
        self._render_filename_hint()

    def _commit(self, day_index: int | None = None) -> None:
        if day_index is None:
            for i in range(len(DAYS)):
                self._render_day(i)
        else:
            self._render_day(day_index)
        self._render_summary()
        self._save_state()
        self._render_print_sheet()

    async def _save_schedule_file(self, _event: Any = None) -> None:
        if not self._employee:
            self._show_toast(
                "Introduce el nombre del empleado antes de guardar el horario.",
                "warning",
            )
            name_el = by_id("employeeName")
            if name_el is not None:
                name_el.focus()
            return

        filename = build_schedule_filename(self._employee)
        import json

        content = f"{json.dumps(build_schedule_document(self._employee, self._schedule), ensure_ascii=False, indent=2)}\n"
        res = await save_text_file(
            content=content,
            filename=filename,
            mime="application/json",
            description="Horario semanal (*.json)",
            extensions=[".json"],
        )
        if not res.get("saved"):
            return
        if res.get("method") in ("picker", "overwrite"):
            self._show_toast(f'"{res["name"]}" guardado correctamente.')
        else:
            self._show_toast(f'"{filename}" descargado.')

    def _apply_loaded_document(self, text: str, source_name: str) -> None:
        try:
            loaded = parse_schedule_document(text)
            is_current_blank = not self._employee and not has_any_value(self._schedule)
            if is_current_blank:
                self._employee = loaded["employee"]
                self._schedule = loaded["schedule"]
                by_id("employeeName").value = self._employee
                self._commit()
            else:
                existing = (
                    next(
                        (
                            s
                            for s in self._store.list_schedules()
                            if fold_text(s["employee"]) == fold_text(loaded["employee"])
                        ),
                        None,
                    )
                    if loaded["employee"]
                    else None
                )
                if existing is not None:
                    self._active_schedule_id = existing["id"]
                    self._employee = loaded["employee"]
                    self._schedule = loaded["schedule"]
                    by_id("employeeName").value = self._employee
                    self._commit()
                else:
                    created = self._store.create_schedule(
                        loaded["employee"],
                        serialize_schedule(loaded["schedule"]),
                    )
                    self._active_schedule_id = created["id"]
                    self._employee = created["employee"]
                    self._schedule = normalize_schedule(created["horario"])
                    by_id("employeeName").value = self._employee
                    self._render_all()
            self._show_toast(f'Horario cargado desde "{source_name}".')
        except Exception as err:  # noqa: BLE001
            self._show_toast(f'No se pudo abrir "{source_name}": {err}', "warning")

    def _switch_employee(self, sched_id: str) -> None:
        if not sched_id or sched_id == self._active_schedule_id:
            return
        found = self._store.set_active_schedule(sched_id)
        if found is None:
            return
        self._load_active_from_store()
        self._render_all()

    def _bind_events(self) -> None:
        body = by_id("scheduleBody")

        def _on_body_change(event: Any) -> None:
            select = closest(event.target, "select[data-field]")
            if select is None:
                return
            day_index = int(select.dataset.day)
            self._schedule = update_shift_time(
                self._schedule,
                day_index,
                str(select.dataset.shift),
                str(select.dataset.field),
                str(select.value),
            )
            self._commit(day_index)

        def _on_body_click(event: Any) -> None:
            button = closest(event.target, "[data-clear-day]")
            if button is None:
                return
            day_index = int(button.dataset.clearDay)
            self._schedule = [
                {"morning": create_empty_shift(), "evening": create_empty_shift()}
                if i == day_index
                else day
                for i, day in enumerate(self._schedule)
            ]
            self._commit(day_index)

        self._events.add(body, "change", _on_body_change)
        self._events.add(body, "click", _on_body_click)

        name_input = by_id("employeeName")

        def _on_name_input(_e: Any) -> None:
            self._employee = normalize_employee_name(str(name_input.value))
            self._render_print_sheet()
            self._render_filename_hint()
            self._save_state()

        def _on_name_blur(_e: Any) -> None:
            name_input.value = self._employee

        self._events.add(name_input, "input", _on_name_input)
        self._events.add(name_input, "blur", _on_name_blur)

        def _on_tabs_click(event: Any) -> None:
            btn = closest(event.target, "[data-select-employee]")
            if btn is not None:
                self._switch_employee(str(btn.dataset.selectEmployee))

        def _on_summary_click(event: Any) -> None:
            row = closest(event.target, "[data-summary-employee]")
            if row is not None:
                self._switch_employee(str(row.dataset.summaryEmployee))

        self._events.add(by_id("employeeTabsList"), "click", _on_tabs_click)
        self._events.add(by_id("teamSummaryBody"), "click", _on_summary_click)

        def _on_toggle_team(_e: Any) -> None:
            self._team_summary_open = not self._team_summary_open
            panel = by_id("teamSummaryPanel")
            if panel is not None:
                panel.classList.toggle("hidden", not self._team_summary_open)
            chev = by_id("teamSummaryChevron")
            if chev is not None:
                chev.classList.toggle("rotate-180", self._team_summary_open)

        self._events.add(by_id("btnToggleTeamSummary"), "click", _on_toggle_team)

        def _on_new_employee(_e: Any) -> None:
            created = self._store.create_schedule("")
            self._active_schedule_id = created["id"]
            self._employee = ""
            self._schedule = create_empty_schedule()
            el = by_id("employeeName")
            if el is not None:
                el.value = ""
            self._render_all()
            if el is not None:
                el.focus()
            self._show_toast("Nuevo empleado añadido a la plantilla.")

        def _on_duplicate_employee(_e: Any) -> None:
            if not self._active_schedule_id:
                return
            copied = self._store.duplicate_schedule(self._active_schedule_id)
            if copied is not None:
                self._load_active_from_store()
                self._render_all()
                el = by_id("employeeName")
                if el is not None:
                    el.focus()
                self._show_toast("Horario duplicado.")

        def _on_delete_employee(_e: Any) -> None:
            if not self._active_schedule_id:
                return
            if len(self._store.list_schedules()) <= 1:
                self._show_toast("Debe quedar al menos un horario.", "warning")
                return
            label = self._employee or "este empleado"
            sched_id = self._active_schedule_id

            def _do_delete() -> None:
                self._store.delete_schedule(sched_id)
                self._load_active_from_store()
                self._render_all()
                self._show_toast(f"Horario de «{label}» eliminado.")

            self._ui.ask_confirm(
                title="¿Eliminar horario?",
                message=f"Se eliminará el horario de «{label}» del almacenamiento local.",
                confirm_label="Sí, eliminar",
                danger=True,
                on_confirm=_do_delete,
            )

        def _on_clear_week(_e: Any) -> None:
            if not has_any_value(self._schedule):
                return

            def _do_clear() -> None:
                self._schedule = create_empty_schedule()
                self._commit()
                self._show_toast("Turnos de la semana vaciados.")

            self._ui.ask_confirm(
                title="¿Vaciar todos los turnos de la semana?",
                message="Se limpiarán los turnos de mañana y tarde de los 7 días para el empleado actual.",
                confirm_label="Sí, vaciar semana",
                danger=True,
                on_confirm=_do_clear,
            )

        self._events.add(by_id("btnNewEmployee"), "click", _on_new_employee)
        self._events.add(by_id("btnDuplicateEmployee"), "click", _on_duplicate_employee)
        self._events.add(by_id("btnDeleteEmployee"), "click", _on_delete_employee)
        self._events.add(by_id("btnClearWeek"), "click", _on_clear_week)
        self._events.add(by_id("btnSave"), "click", self._save_schedule_file)

        file_input = by_id("scheduleFileInput")
        self._events.add(
            by_id("btnOpen"),
            "click",
            lambda _e: file_input.click() if file_input is not None else None,
        )

        async def _on_file_change(_e: Any) -> None:
            file_obj = first_file(file_input.files if file_input is not None else None)
            if file_input is not None:
                file_input.value = ""
            if file_obj is None:
                return
            text = str(await file_obj.text())
            self._apply_loaded_document(text, str(file_obj.name))

        self._events.add(file_input, "change", _on_file_change)

        def _on_print(_e: Any) -> None:
            self._print_mode = "individual"
            self._render_print_sheet()
            js.window.print()

        def _on_print_team(_e: Any) -> None:
            self._print_mode = "team"
            self._render_print_sheet()
            js.window.print()

        self._events.add(by_id("btnPrint"), "click", _on_print)
        self._events.add(by_id("btnPrintTeam"), "click", _on_print_team)

        self._screen_title = str(js.document.title)

        def _on_beforeprint(_e: Any) -> None:
            if self._ui.get_active_view() != "horarios":
                return
            self._render_print_sheet()
            self._screen_title = str(js.document.title)
            js.document.title = (
                "horario_equipo"
                if self._print_mode == "team"
                else build_schedule_filename(self._employee).removesuffix(".json")
            )

        def _on_afterprint(_e: Any) -> None:
            if self._ui.get_active_view() != "horarios":
                return
            js.document.title = self._screen_title

        self._events.add(js.window, "beforeprint", _on_beforeprint)
        self._events.add(js.window, "afterprint", _on_afterprint)

        async def _on_keydown(event: Any) -> None:
            if self._ui.get_active_view() != "horarios":
                return
            if (event.metaKey or event.ctrlKey) and str(event.key).lower() == "s":
                event.preventDefault()
                await self._save_schedule_file()

        self._events.add(js.document, "keydown", _on_keydown)

    def mount(self) -> None:
        if self._is_mounted:
            return
        self._is_mounted = True

        self._load_active_from_store()
        self._build_table()
        self._bind_events()
        self._render_all()

        def _on_schedules_change(_payload: Any, _domain: str) -> None:
            if self._is_saving_own_schedule:
                return
            self._load_active_from_store()
            self._render_all()

        self._store.subscribe("schedules", _on_schedules_change)

    def on_activate(self) -> None:
        self._load_active_from_store()
        self._render_all()

    def on_deactivate(self) -> None:
        pass
