"""Pure weekly staff schedule calculations, normalization, and JSON serialization."""

from __future__ import annotations

import json
import re
from typing import Any, Literal, cast

from .models import DaySchedule, SerializedDaySchedule, Shift

ShiftKey = Literal["morning", "evening"]

STEP_MINUTES = 15

DAYS: tuple[str, ...] = (
    "Lunes",
    "Martes",
    "Miércoles",
    "Jueves",
    "Viernes",
    "Sábado",
    "Domingo",
)

SHIFTS: dict[str, dict[str, Any]] = {
    "morning": {"label": "Mañana", "min": 10 * 60, "max": 17 * 60},
    "evening": {"label": "Tarde", "min": 17 * 60, "max": 24 * 60},
}

SHIFT_KEYS: tuple[ShiftKey, ...] = ("morning", "evening")

MAX_EMPLOYEE_LENGTH = 80

_TIME_RE = re.compile(r"^(\d{1,2}):(\d{2})$")
_UNSAFE_FILENAME_RE = re.compile(r'[\\/:*?"<>|\x00-\x1f\x7f]')


def format_time(minutes: int) -> str:
    """Format minutes since midnight as HH:MM (including 24:00)."""
    h = minutes // 60
    m = minutes % 60
    return f"{h:02d}:{m:02d}"


def parse_time(value: Any) -> int | None:
    """Parse HH:MM or integer minutes into [0, 1440], returning None if invalid."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value if 0 <= value <= 1440 else None
    if isinstance(value, float):
        return int(value) if value.is_integer() and 0 <= value <= 1440 else None

    match = _TIME_RE.match(str(value).strip())
    if not match:
        return None
    h = int(match.group(1))
    m = int(match.group(2))
    if m > 59 or h > 24 or (h == 24 and m != 0):
        return None
    return h * 60 + m


def _minute_range(start: int, stop: int, step: int = STEP_MINUTES) -> list[int]:
    return list(range(start, stop + 1, step))


def get_start_options(shift_key: str, end: int | None = None) -> list[int]:
    """Return allowed start minute options for a shift, constrained by end."""
    cfg = SHIFTS[shift_key]
    upper = cfg["max"] if end is None else min(end, cfg["max"])
    return _minute_range(cfg["min"], upper - STEP_MINUTES)


def get_end_options(shift_key: str, start: int | None = None) -> list[int]:
    """Return allowed end minute options for a shift, constrained by start."""
    cfg = SHIFTS[shift_key]
    lower = cfg["min"] if start is None else max(start, cfg["min"])
    return _minute_range(lower + STEP_MINUTES, cfg["max"])


def shift_minutes(shift: Shift | dict[str, Any] | None) -> int:
    if not shift:
        return 0
    start = shift.get("start")
    end = shift.get("end")
    if start is None or end is None:
        return 0
    return max(0, int(end) - int(start))


def is_shift_incomplete(shift: Shift | dict[str, Any] | None) -> bool:
    if not shift:
        return False
    return (shift.get("start") is None) != (shift.get("end") is None)


def day_minutes(day: DaySchedule) -> int:
    return sum(shift_minutes(day[key]) for key in SHIFT_KEYS)


def week_minutes(schedule: list[DaySchedule]) -> int:
    return sum(day_minutes(day) for day in schedule)


def format_duration(minutes: float) -> str:
    total = max(0, round(minutes))
    h = total // 60
    m = total % 60
    return f"{h} h {m:02d} min"


def format_decimal_hours(minutes: float) -> str:
    """Format minutes as Spanish decimal hours up to 2 decimals without trailing zeros."""
    hours = round(minutes / 60.0, 2)
    text = f"{hours:.2f}".rstrip("0").rstrip(".")
    if text == "-0":
        text = "0"
    return text.replace(".", ",")


def create_empty_shift() -> Shift:
    return {"start": None, "end": None}


def create_empty_schedule() -> list[DaySchedule]:
    return [
        {"morning": create_empty_shift(), "evening": create_empty_shift()} for _ in DAYS
    ]


def normalize_shift(shift_key: str, raw: Any) -> Shift:
    cfg = SHIFTS[shift_key]
    s_min = cfg["min"]
    s_max = cfg["max"]

    def valid(t: int | None) -> bool:
        return t is not None and s_min <= t <= s_max and (t - s_min) % STEP_MINUTES == 0

    src = raw if isinstance(raw, dict) else {}
    start = parse_time(src.get("start"))
    end = parse_time(src.get("end"))

    if not valid(start) or start == s_max:
        start = None
    if not valid(end) or end == s_min:
        end = None
    if start is not None and end is not None and start >= end:
        end = None

    return {"start": start, "end": end}


def normalize_schedule(raw: Any) -> list[DaySchedule]:
    source = raw if isinstance(raw, list) else []
    result: list[DaySchedule] = []
    for i in range(len(DAYS)):
        day_raw = source[i] if i < len(source) and isinstance(source[i], dict) else {}
        result.append(
            {
                "morning": normalize_shift("morning", day_raw.get("morning")),
                "evening": normalize_shift("evening", day_raw.get("evening")),
            }
        )
    return result


def update_shift_time(
    schedule: list[DaySchedule],
    day_index: int,
    shift_key: str,
    field: str,
    value: Any,
) -> list[DaySchedule]:
    """Return a new schedule with one shift field updated and normalized."""
    next_schedule: list[DaySchedule] = [
        {
            "morning": {
                "start": day["morning"]["start"],
                "end": day["morning"]["end"],
            },
            "evening": {
                "start": day["evening"]["start"],
                "end": day["evening"]["end"],
            },
        }
        for day in schedule
    ]
    sk = cast(ShiftKey, shift_key)
    shift_obj = next_schedule[day_index][sk]
    current: dict[str, int | None] = {
        "start": shift_obj["start"],
        "end": shift_obj["end"],
    }
    current[field] = parse_time(value)
    next_schedule[day_index][sk] = normalize_shift(
        sk,
        {
            "start": None
            if current["start"] is None
            else format_time(current["start"]),
            "end": None if current["end"] is None else format_time(current["end"]),
        },
    )
    return next_schedule


def serialize_schedule(schedule: list[DaySchedule]) -> list[SerializedDaySchedule]:
    out_days: list[SerializedDaySchedule] = []
    for i, day in enumerate(schedule):
        morning = day["morning"]
        evening = day["evening"]
        out_days.append(
            {
                "day": DAYS[i],
                "morning": {
                    "start": None
                    if morning["start"] is None
                    else format_time(morning["start"]),
                    "end": None
                    if morning["end"] is None
                    else format_time(morning["end"]),
                },
                "evening": {
                    "start": None
                    if evening["start"] is None
                    else format_time(evening["start"]),
                    "end": None
                    if evening["end"] is None
                    else format_time(evening["end"]),
                },
            }
        )
    return out_days


def normalize_employee_name(name: Any) -> str:
    if name is None:
        return ""
    return " ".join(str(name).split())[:MAX_EMPLOYEE_LENGTH]


def build_schedule_filename(name: Any) -> str:
    safe = normalize_employee_name(name)
    safe = _UNSAFE_FILENAME_RE.sub("", safe)
    safe = re.sub(r"\s+", "_", safe)
    safe = re.sub(r"_+", "_", safe)
    safe = safe.strip("._")
    return f"horario_{safe or 'sin_nombre'}.json"


def build_schedule_document(
    employee: Any, schedule: list[DaySchedule]
) -> dict[str, Any]:
    return {
        "empleado": normalize_employee_name(employee),
        "horario": serialize_schedule(schedule),
        "totalSemanal": format_duration(week_minutes(schedule)),
    }


def parse_schedule_document(input_data: Any) -> dict[str, Any]:
    data = json.loads(input_data) if isinstance(input_data, str) else input_data
    if isinstance(data, list):
        return {"employee": "", "schedule": normalize_schedule(data)}
    if isinstance(data, dict) and isinstance(data.get("horario"), list):
        raw_emp = data["empleado"] if "empleado" in data else data.get("employee")
        return {
            "employee": normalize_employee_name(raw_emp),
            "schedule": normalize_schedule(data["horario"]),
        }
    raise ValueError("El archivo no contiene un horario válido.")


def has_any_value(data: list[DaySchedule]) -> bool:
    return any(
        day[key]["start"] is not None or day[key]["end"] is not None
        for day in data
        for key in SHIFT_KEYS
    )
