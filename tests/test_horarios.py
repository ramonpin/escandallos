import json

import pytest

from escandallopro.domain import horarios as h


def test_formats_and_parses_times() -> None:
    assert h.format_time(600) == "10:00"
    assert h.format_time(1035) == "17:15"
    assert h.format_time(1440) == "24:00"

    assert h.parse_time("10:00") == 600
    assert h.parse_time("9:30") == 570
    assert h.parse_time("24:00") == 1440
    assert h.parse_time("") is None
    assert h.parse_time(None) is None
    assert h.parse_time("24:15") is None
    assert h.parse_time("12:75") is None

    assert h.format_duration(0) == "0 h 00 min"
    assert h.format_duration(450) == "7 h 30 min"
    assert h.format_duration(2445) == "40 h 45 min"


def test_combobox_ranges() -> None:
    m_starts = h.get_start_options("morning")
    m_ends = h.get_end_options("morning")
    assert h.format_time(m_starts[0]) == "10:00"
    assert h.format_time(m_starts[-1]) == "16:45"
    assert h.format_time(m_ends[0]) == "10:15"
    assert h.format_time(m_ends[-1]) == "17:00"

    e_starts = h.get_start_options("evening")
    e_ends = h.get_end_options("evening")
    assert h.format_time(e_starts[0]) == "17:00"
    assert h.format_time(e_starts[-1]) == "23:45"
    assert h.format_time(e_ends[0]) == "17:15"
    assert h.format_time(e_ends[-1]) == "24:00"

    ends_after = h.get_end_options("morning", h.parse_time("13:00"))
    assert h.format_time(ends_after[0]) == "13:15"
    assert h.format_time(ends_after[-1]) == "17:00"

    starts_before = h.get_start_options("evening", h.parse_time("20:00"))
    assert h.format_time(starts_before[0]) == "17:00"
    assert h.format_time(starts_before[-1]) == "19:45"


def test_totals_and_immutability() -> None:
    schedule = h.create_empty_schedule()
    schedule = h.update_shift_time(schedule, 0, "morning", "start", "10:00")
    schedule = h.update_shift_time(schedule, 0, "morning", "end", "14:30")
    schedule = h.update_shift_time(schedule, 0, "evening", "start", "20:00")
    schedule = h.update_shift_time(schedule, 0, "evening", "end", "24:00")
    schedule = h.update_shift_time(schedule, 1, "evening", "start", "18:00")

    assert h.day_minutes(schedule[0]) == 510
    assert h.day_minutes(schedule[1]) == 0
    assert h.is_shift_incomplete(schedule[1]["evening"]) is True
    assert h.week_minutes(schedule) == 510
    assert h.format_duration(h.week_minutes(schedule)) == "8 h 30 min"

    original = h.create_empty_schedule()
    updated = h.update_shift_time(original, 2, "morning", "start", "11:00")
    assert original[2]["morning"]["start"] is None
    assert updated[2]["morning"]["start"] == 660

    cleared = h.update_shift_time(original, 0, "morning", "start", "10:00")
    cleared = h.update_shift_time(cleared, 0, "morning", "start", "")
    assert cleared[0]["morning"]["start"] is None
    assert h.has_any_value(cleared) is False


def test_normalizes_and_serializes_schedule() -> None:
    schedule = h.normalize_schedule(
        [
            {"morning": {"start": "09:00", "end": "12:00"}},
            {"morning": {"start": "12:10", "end": "13:00"}},
            {"evening": {"start": "22:00", "end": "21:00"}},
            {"evening": {"start": "24:00", "end": "17:00"}},
        ]
    )
    assert schedule[0]["morning"] == {"start": None, "end": 720}
    assert schedule[1]["morning"] == {"start": None, "end": 780}
    assert schedule[2]["evening"] == {"start": 1320, "end": None}
    assert schedule[3]["evening"] == {"start": None, "end": None}
    assert len(schedule) == 7

    sched2 = h.create_empty_schedule()
    sched2 = h.update_shift_time(sched2, 6, "evening", "start", "17:00")
    sched2 = h.update_shift_time(sched2, 6, "evening", "end", "24:00")
    round_json = json.loads(json.dumps(h.serialize_schedule(sched2)))
    assert round_json[6]["day"] == "Domingo"
    assert round_json[6]["evening"] == {"start": "17:00", "end": "24:00"}
    assert h.normalize_schedule(round_json) == sched2


def test_employee_and_json_document() -> None:
    assert h.normalize_employee_name("  Ana   García\n ") == "Ana García"
    assert h.normalize_employee_name(None) == ""
    assert len(h.normalize_employee_name("x" * 120)) == 80

    assert h.build_schedule_filename("Ana García") == "horario_Ana_García.json"
    assert (
        h.build_schedule_filename(' José / "Pepe" : López? ')
        == "horario_José_Pepe_López.json"
    )
    assert h.build_schedule_filename("...") == "horario_sin_nombre.json"
    assert h.build_schedule_filename("") == "horario_sin_nombre.json"

    sched = h.create_empty_schedule()
    sched = h.update_shift_time(sched, 0, "morning", "start", "10:00")
    sched = h.update_shift_time(sched, 0, "morning", "end", "15:15")
    doc = h.build_schedule_document(" Ana ", sched)
    assert doc["empleado"] == "Ana"
    assert len(doc["horario"]) == 7
    assert doc["horario"][0]["morning"] == {"start": "10:00", "end": "15:15"}
    assert doc["totalSemanal"] == "5 h 15 min"

    sched3 = h.create_empty_schedule()
    sched3 = h.update_shift_time(sched3, 4, "evening", "start", "19:30")
    sched3 = h.update_shift_time(sched3, 4, "evening", "end", "23:45")
    text = json.dumps(h.build_schedule_document("Luis", sched3))
    loaded = h.parse_schedule_document(text)
    assert loaded["employee"] == "Luis"
    assert loaded["schedule"] == sched3

    array_loaded = h.parse_schedule_document([{"morning": {"start": "10:00"}}])
    assert array_loaded["employee"] == ""
    assert array_loaded["schedule"][0]["morning"]["start"] == 600

    with pytest.raises(ValueError, match="horario válido"):
        h.parse_schedule_document({"foo": 1})
    with pytest.raises(json.JSONDecodeError):
        h.parse_schedule_document("no es json")
