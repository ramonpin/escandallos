import asyncio
import json
import math
from typing import Any

import pytest

from escandallopro.domain import store as store_module
from escandallopro.domain.models import StorageQuotaError


class MemoryStorage:
    def __init__(
        self,
        initial: dict[str, str] | None = None,
        quota_limit_bytes: float = math.inf,
    ) -> None:
        self._map: dict[str, str] = dict(initial or {})
        self._quota_limit = quota_limit_bytes

    def get_item(self, key: str) -> str | None:
        return self._map.get(key)

    def set_item(self, key: str, value: str) -> None:
        s = str(value)
        if len(s) > self._quota_limit:
            raise StorageQuotaError("Quota exceeded")
        self._map[key] = s

    def remove_item(self, key: str) -> None:
        self._map.pop(key, None)


def test_migrates_v1_recipes_and_schedules_to_v2() -> None:
    legacy_recipe = {
        "recipeName": "gazpacho andaluz",
        "recipeCode": "ESC-LEG-01",
        "recipePortions": 6,
        "ingredients": [
            {
                "id": "ing-1",
                "name": "tomate pera",
                "grossQty": 1.5,
                "unit": "kg",
                "wastePct": 5,
                "unitPrice": 1.8,
            }
        ],
    }
    legacy_schedule = {
        "empleado": "  Carlos   Ruiz ",
        "horario": [
            {
                "day": "Lunes",
                "morning": {"start": "10:00", "end": "14:00"},
                "evening": {"start": None, "end": None},
            }
        ],
    }
    storage = MemoryStorage(
        {
            store_module.LEGACY_RECIPE_KEY: json.dumps(legacy_recipe),
            store_module.LEGACY_SCHEDULE_KEY: json.dumps(legacy_schedule),
        }
    )

    store = store_module.create_store(storage=storage)
    asyncio.run(
        store.init(
            seed_pantry=[
                {
                    "categoria": "Verduras y Hortalizas",
                    "name": "Tomate Pera",
                    "unit": "kg",
                    "grossQty": 1,
                    "wastePct": 5,
                    "unitPrice": 1.8,
                }
            ]
        )
    )

    recipes = store.list_recipes()
    schedules = store.list_schedules()
    pantry = store.get_pantry()

    assert len(recipes) == 1
    assert recipes[0]["recipeName"] == "Gazpacho Andaluz"
    assert recipes[0]["recipeCode"] == "ESC-LEG-01"
    assert len(schedules) == 1
    assert schedules[0]["employee"] == "Carlos Ruiz"
    assert schedules[0]["horario"][0]["morning"] == {
        "start": "10:00",
        "end": "14:00",
    }
    assert len(pantry) == 1
    assert store.get_meta()["migratedFromV1"] is True


def test_prioritizes_persisted_pantry_and_supports_merge_replace() -> None:
    storage = MemoryStorage()
    store1 = store_module.create_store(storage=storage)

    async def fetch_initial() -> list[dict[str, Any]]:
        return [
            {
                "categoria": "Aceites",
                "name": "Aceite de Oliva",
                "unit": "L",
                "grossQty": 1,
                "wastePct": 0,
                "unitPrice": 8.5,
            }
        ]

    asyncio.run(store1.init(fetch_pantry=fetch_initial))

    first = store1.get_pantry()[0]
    store1.upsert_pantry_item({**first, "unitPrice": 9.25})
    store1.upsert_pantry_item(
        {
            "categoria": "Sin Clasificar",
            "name": "Sal Maldon",
            "unit": "kg",
            "grossQty": 0.5,
            "wastePct": 0,
            "unitPrice": 12,
        }
    )

    fetch_called = False

    async def fetch_second() -> list[dict[str, Any]]:
        nonlocal fetch_called
        fetch_called = True
        return []

    store2 = store_module.create_store(storage=storage)
    asyncio.run(store2.init(fetch_pantry=fetch_second))
    assert fetch_called is False
    assert len(store2.get_pantry()) == 2
    assert store2.get_pantry()[0]["unitPrice"] == 9.25

    merge_res = store2.merge_seed_pantry(
        [
            {
                "categoria": "Aceites",
                "name": "Aceite de Oliva",
                "unit": "L",
                "grossQty": 1,
                "wastePct": 0,
                "unitPrice": 7.0,
            },
            {
                "categoria": "Especias",
                "name": "Pimienta Negra",
                "unit": "kg",
                "grossQty": 0.1,
                "wastePct": 0,
                "unitPrice": 22,
            },
        ],
        "merge",
    )
    assert merge_res["added"] == 1
    assert len(store2.get_pantry()) == 3
    assert store2.get_pantry()[0]["unitPrice"] == 9.25

    replace_res = store2.merge_seed_pantry(
        [
            {
                "categoria": "Aceites",
                "name": "Aceite de Oliva",
                "unit": "L",
                "grossQty": 1,
                "wastePct": 0,
                "unitPrice": 7.0,
            }
        ],
        "replace",
    )
    assert replace_res["total"] == 1
    assert store2.get_pantry()[0]["unitPrice"] == 7.0


def test_manages_multiple_recipes_and_schedules_without_emptying() -> None:
    storage = MemoryStorage()
    store = store_module.create_store(storage=storage)
    asyncio.run(store.init(seed_pantry=[]))

    r1 = store.get_active_recipe()
    store.save_recipe({**r1, "recipeName": "Plato Uno"})
    r2 = store.create_recipe({"recipeName": "Plato Dos"})
    r3 = store.duplicate_recipe(r2["id"])
    assert r3 is not None

    assert len(store.list_recipes()) == 3
    assert r3["recipeName"] == "Plato Dos (Copia)"

    store.delete_recipe(r3["id"])
    store.delete_recipe(r2["id"])
    store.delete_recipe(r1["id"])
    assert len(store.list_recipes()) == 1

    s1 = store.get_active_schedule()
    store.save_schedule({**s1, "employee": "Lucía Pérez"})
    s2 = store.create_schedule("Marcos Gil")
    store.create_schedule("Ana Belén")

    assert store.get_employee_names() == [
        "Ana Belén",
        "Lucía Pérez",
        "Marcos Gil",
    ]

    dup_s2 = store.duplicate_schedule(s2["id"])
    assert dup_s2 is not None
    assert dup_s2["employee"] == "Marcos Gil (copia)"
    store.delete_schedule(dup_s2["id"])
    assert len(store.list_schedules()) == 3


def test_exports_and_imports_workspace_backups_and_rejects_invalid_json() -> None:
    storage_a = MemoryStorage()
    store_a = store_module.create_store(storage=storage_a)
    asyncio.run(
        store_a.init(
            seed_pantry=[
                {
                    "categoria": "Lácteos",
                    "name": "Mantequilla",
                    "unit": "kg",
                    "grossQty": 1,
                    "wastePct": 0,
                    "unitPrice": 10,
                }
            ]
        )
    )
    store_a.save_recipe({**store_a.get_active_recipe(), "recipeName": "Salsa Bearnesa"})
    store_a.save_schedule({**store_a.get_active_schedule(), "employee": "Elena Martín"})

    backup_json = json.dumps(store_a.export_workspace_backup())

    storage_b = MemoryStorage()
    store_b = store_module.create_store(storage=storage_b)
    asyncio.run(
        store_b.init(
            seed_pantry=[
                {
                    "categoria": "Verduras",
                    "name": "Cebolla",
                    "unit": "kg",
                    "grossQty": 1,
                    "wastePct": 10,
                    "unitPrice": 1.2,
                }
            ]
        )
    )
    store_b.save_recipe({**store_b.get_active_recipe(), "recipeName": "Caldo Base"})
    store_b.save_schedule({**store_b.get_active_schedule(), "employee": "Pedro Sanz"})

    merge_summary = store_b.import_workspace_backup(backup_json, "merge")
    assert merge_summary["pantryCount"] == 2
    assert merge_summary["recipesCount"] == 2
    assert merge_summary["schedulesCount"] == 2

    replace_summary = store_b.import_workspace_backup(backup_json, "replace")
    assert replace_summary["pantryCount"] == 1
    assert replace_summary["recipesCount"] == 1
    assert replace_summary["schedulesCount"] == 1
    assert store_b.get_active_recipe()["recipeName"] == "Salsa Bearnesa"
    assert store_b.get_employee_names()[0] == "Elena Martín"

    with pytest.raises(json.JSONDecodeError):
        store_b.import_workspace_backup("no es json")
    with pytest.raises(ValueError):
        store_b.import_workspace_backup({"foo": "bar"})


def test_emits_quota_error_when_storage_exceeds_limit() -> None:
    storage = MemoryStorage(quota_limit_bytes=10)
    store = store_module.create_store(storage=storage)
    errors: list[dict[str, Any]] = []
    store.subscribe("error", lambda err, _domain: errors.append(err))

    asyncio.run(store.init(seed_pantry=[]))
    assert len(errors) > 0
    assert errors[0]["type"] == "quota"
