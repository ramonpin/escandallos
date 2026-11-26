"""Unified reactive store and localStorage persistence for EscandalloPro."""

from __future__ import annotations

import copy
import inspect
import json
import re
from collections.abc import Awaitable, Callable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any, cast

from .models import (
    Ingredient,
    MetaState,
    PantryItem,
    PantryState,
    Recipe,
    RecipesState,
    ScheduleRecord,
    SchedulesState,
    SerializedDaySchedule,
    SerializedShift,
    StorageProtocol,
    StorageQuotaError,
    WorkspaceSnapshot,
)
from .utils import (
    es_sort_key,
    fold_text,
    format_title_case,
    generate_id,
    normalize_unit,
    parse_locale_float,
    round_to,
)

KEYS: dict[str, str] = {
    "meta": "escandalloPro.v2.meta",
    "pantry": "escandalloPro.v2.pantry",
    "recipes": "escandalloPro.v2.recipes",
    "schedules": "escandalloPro.v2.schedules",
}

LEGACY_RECIPE_KEY = "escandallo_pro_obsidian_v1"
LEGACY_SCHEDULE_KEY = "horarioPro.schedule.v1"

DAYS: tuple[str, ...] = (
    "Lunes",
    "Martes",
    "Miércoles",
    "Jueves",
    "Viernes",
    "Sábado",
    "Domingo",
)

PRICE_EPSILON = 0.0001
WASTE_EPSILON = 0.05

_TIME_RE = re.compile(r"^(\d{1,2}):(\d{2})$")


def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def create_empty_schedule_array() -> list[SerializedDaySchedule]:
    return [
        {
            "day": day,
            "morning": {"start": None, "end": None},
            "evening": {"start": None, "end": None},
        }
        for day in DAYS
    ]


def normalize_pantry_record(raw: Any) -> PantryItem:
    src = raw if isinstance(raw, dict) else {}
    raw_gross = src.get("grossQty")
    raw_waste = src.get("wastePct")
    raw_price = src.get("unitPrice")

    gross = parse_locale_float(raw_gross) if raw_gross not in (None, "") else 0.1
    waste = parse_locale_float(raw_waste) if raw_waste not in (None, "") else 0.0
    price = parse_locale_float(raw_price) if raw_price not in (None, "") else 0.0

    raw_id = src.get("id")
    item_id = (
        raw_id.strip() if isinstance(raw_id, str) and raw_id.strip() else generate_id()
    )

    return {
        "id": item_id,
        "categoria": format_title_case(src.get("categoria")),
        "name": format_title_case(src.get("name")),
        "unit": normalize_unit(src.get("unit")),
        "grossQty": round_to(gross, 3),
        "wastePct": round_to(min(99.99, max(0.0, waste)), 2),
        "unitPrice": round_to(max(0.0, price), 4),
    }


def normalize_ingredient_record(raw: Any) -> Ingredient:
    src = raw if isinstance(raw, dict) else {}
    raw_gross = src.get("grossQty")
    raw_waste = src.get("wastePct")
    raw_price = src.get("unitPrice")

    gross = parse_locale_float(raw_gross) if raw_gross not in (None, "") else 0.1
    waste = parse_locale_float(raw_waste) if raw_waste not in (None, "") else 0.0
    price = parse_locale_float(raw_price) if raw_price not in (None, "") else 0.0

    raw_id = src.get("id")
    ing_id = (
        raw_id.strip() if isinstance(raw_id, str) and raw_id.strip() else generate_id()
    )
    raw_pantry_id = src.get("pantryItemId")
    pantry_item_id = (
        raw_pantry_id if isinstance(raw_pantry_id, str) and raw_pantry_id else None
    )

    return {
        "id": ing_id,
        "pantryItemId": pantry_item_id,
        "name": format_title_case(src.get("name") or ""),
        "grossQty": max(0.0, gross),
        "unit": normalize_unit(src.get("unit")),
        "wastePct": min(99.9, max(0.0, waste)),
        "unitPrice": round_to(max(0.0, price), 4),
    }


def create_blank_recipe(overrides: dict[str, Any] | None = None) -> Recipe:
    recipe: Recipe = {
        "id": generate_id(),
        "updatedAt": _now_iso(),
        "recipeName": "",
        "recipeCode": "ESC-001",
        "recipeCategory": "Plato Principal - Carnes",
        "recipeChef": "",
        "recipeTime": 30,
        "recipeTags": "escandallo, cocina",
        "recipePortions": 4,
        "targetFoodCost": 30,
        "taxRate": 10,
        "realMenuPrice": 0,
        "currencySymbol": "€",
        "optIncludeYaml": True,
        "optIncludeCallouts": True,
        "optWikiLinks": True,
        "allergens": [],
        "ingredients": [
            {
                "id": generate_id(),
                "pantryItemId": None,
                "name": "",
                "grossQty": 1.0,
                "unit": "kg",
                "wastePct": 0,
                "unitPrice": 0,
            }
        ],
        "recipeSteps": "",
        "recipePlating": "",
        "recipeConservation": "",
    }
    if overrides:
        merged: dict[str, Any] = {**recipe, **overrides}
        return cast(Recipe, merged)
    return recipe


def _safe_int(val: Any, default: int) -> int:
    if isinstance(val, bool) or val is None or val == "":
        return default
    try:
        return int(float(val))
    except (TypeError, ValueError):
        return default


def normalize_recipe_record(raw: Any) -> Recipe:
    base = create_blank_recipe()
    src = raw if isinstance(raw, dict) else {}

    raw_ings = src.get("ingredients")
    ingredients = (
        [normalize_ingredient_record(ing) for ing in raw_ings]
        if isinstance(raw_ings, list) and len(raw_ings) > 0
        else list(base["ingredients"])
    )

    raw_id = src.get("id")
    rec_id = (
        raw_id.strip() if isinstance(raw_id, str) and raw_id.strip() else base["id"]
    )
    raw_updated = src.get("updatedAt")
    updated_at = (
        raw_updated if isinstance(raw_updated, str) and raw_updated else _now_iso()
    )

    raw_allergens = src.get("allergens")
    allergens = (
        [a for a in raw_allergens if isinstance(a, str)]
        if isinstance(raw_allergens, list)
        else []
    )

    portions = parse_locale_float(src.get("recipePortions")) or base["recipePortions"]
    target_fc_src = (
        src["targetFoodCost"] if "targetFoodCost" in src else base["targetFoodCost"]
    )
    tax_rate_src = src["taxRate"] if "taxRate" in src else base["taxRate"]
    real_price_src = (
        src["realMenuPrice"] if "realMenuPrice" in src else base["realMenuPrice"]
    )

    return {
        "id": rec_id,
        "updatedAt": updated_at,
        "recipeName": format_title_case(src.get("recipeName") or ""),
        "recipeCode": str(
            base["recipeCode"]
            if src.get("recipeCode") is None
            else src.get("recipeCode")
        ),
        "recipeCategory": str(src.get("recipeCategory") or base["recipeCategory"]),
        "recipeChef": str(src.get("recipeChef") or ""),
        "recipeTime": _safe_int(src.get("recipeTime"), int(base["recipeTime"])),
        "recipeTags": str(
            base["recipeTags"]
            if src.get("recipeTags") is None
            else src.get("recipeTags")
        ),
        "recipePortions": max(1.0, portions),
        "targetFoodCost": parse_locale_float(target_fc_src),
        "taxRate": parse_locale_float(tax_rate_src),
        "realMenuPrice": parse_locale_float(real_price_src),
        "currencySymbol": str(src.get("currencySymbol") or "€"),
        "optIncludeYaml": src.get("optIncludeYaml") is not False,
        "optIncludeCallouts": src.get("optIncludeCallouts") is not False,
        "optWikiLinks": src.get("optWikiLinks") is not False,
        "allergens": allergens,
        "ingredients": ingredients,
        "recipeSteps": str(src.get("recipeSteps") or ""),
        "recipePlating": str(src.get("recipePlating") or ""),
        "recipeConservation": str(src.get("recipeConservation") or ""),
    }


def _clean_shift_time(val: Any) -> str | None:
    if val is None or val == "" or isinstance(val, bool):
        return None
    if isinstance(val, int) and 0 <= val <= 1440:
        h = val // 60
        m = val % 60
        return f"{h:02d}:{m:02d}"
    match = _TIME_RE.match(str(val).strip())
    if not match:
        return None
    h = int(match.group(1))
    m = int(match.group(2))
    if m > 59 or h > 24 or (h == 24 and m != 0):
        return None
    return f"{h:02d}:{m:02d}"


def normalize_schedule_shift_record(shift: Any) -> SerializedShift:
    s = shift if isinstance(shift, dict) else {}
    return {
        "start": _clean_shift_time(s.get("start")),
        "end": _clean_shift_time(s.get("end")),
    }


def normalize_schedule_record(raw: Any) -> ScheduleRecord:
    src = raw if isinstance(raw, dict) else {}
    raw_horario = src.get("horario")
    raw_schedule = src.get("schedule")
    raw_days: list[Any] = (
        raw_horario
        if isinstance(raw_horario, list)
        else raw_schedule
        if isinstance(raw_schedule, list)
        else []
    )

    horario: list[SerializedDaySchedule] = []
    for idx, day in enumerate(DAYS):
        day_src = (
            raw_days[idx]
            if idx < len(raw_days) and isinstance(raw_days[idx], dict)
            else {}
        )
        horario.append(
            {
                "day": day,
                "morning": normalize_schedule_shift_record(day_src.get("morning")),
                "evening": normalize_schedule_shift_record(day_src.get("evening")),
            }
        )

    raw_emp = src["employee"] if "employee" in src else src.get("empleado")
    employee = " ".join(str("" if raw_emp is None else raw_emp).split())[:80]

    raw_id = src.get("id")
    sched_id = (
        raw_id.strip() if isinstance(raw_id, str) and raw_id.strip() else generate_id()
    )
    raw_updated = src.get("updatedAt")
    updated_at = (
        raw_updated if isinstance(raw_updated, str) and raw_updated else _now_iso()
    )

    return {
        "id": sched_id,
        "updatedAt": updated_at,
        "employee": employee,
        "horario": horario,
    }


def match_pantry_item(
    ingredient: dict[str, Any] | None,
    pantry_items: list[dict[str, Any]] | None,
) -> dict[str, Any] | None:
    if not ingredient or not isinstance(pantry_items, list) or len(pantry_items) == 0:
        return None
    pantry_id = ingredient.get("pantryItemId")
    if pantry_id:
        for item in pantry_items:
            if item.get("id") == pantry_id:
                return item
    target_name = fold_text(ingredient.get("name"))
    if not target_name:
        return None
    target_unit = normalize_unit(ingredient.get("unit"))
    for item in pantry_items:
        if (
            fold_text(item.get("name")) == target_name
            and normalize_unit(item.get("unit")) == target_unit
        ):
            return item
    return None


def find_outdated_ingredients(
    recipe: dict[str, Any] | None,
    pantry_items: list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    if (
        not recipe
        or not isinstance(recipe.get("ingredients"), list)
        or not isinstance(pantry_items, list)
    ):
        return []

    outdated: list[dict[str, Any]] = []
    for ing in recipe["ingredients"]:
        matched = match_pantry_item(ing, pantry_items)
        if not matched:
            continue
        ing_price = round_to(parse_locale_float(ing.get("unitPrice")), 4)
        pantry_price = round_to(parse_locale_float(matched.get("unitPrice")), 4)
        ing_waste = round_to(parse_locale_float(ing.get("wastePct")), 2)
        pantry_waste = round_to(parse_locale_float(matched.get("wastePct")), 2)

        changes: dict[str, dict[str, float]] = {}
        if abs(ing_price - pantry_price) > PRICE_EPSILON:
            changes["unitPrice"] = {"from": ing_price, "to": pantry_price}
        if abs(ing_waste - pantry_waste) > WASTE_EPSILON:
            changes["wastePct"] = {"from": ing_waste, "to": pantry_waste}
        if changes:
            outdated.append(
                {
                    "ingredientId": ing.get("id"),
                    "ingredientName": ing.get("name") or matched.get("name"),
                    "unit": matched.get("unit"),
                    "pantryItem": matched,
                    "changes": changes,
                }
            )
    return outdated


def apply_pantry_updates_to_recipe(
    recipe: dict[str, Any],
    pantry_items: list[dict[str, Any]],
    ingredient_ids: list[str] | None = None,
) -> dict[str, Any]:
    if not recipe or not isinstance(recipe.get("ingredients"), list):
        return recipe
    filter_set = set(ingredient_ids) if isinstance(ingredient_ids, list) else None

    next_ingredients: list[dict[str, Any]] = []
    for ing in recipe["ingredients"]:
        if filter_set is not None and ing.get("id") not in filter_set:
            next_ingredients.append(dict(ing))
            continue
        matched = match_pantry_item(ing, pantry_items)
        if not matched:
            next_ingredients.append(dict(ing))
            continue
        next_ingredients.append(
            {
                **ing,
                "pantryItemId": matched.get("id") or ing.get("pantryItemId") or None,
                "unitPrice": round_to(parse_locale_float(matched.get("unitPrice")), 4),
                "wastePct": min(
                    99.9,
                    max(0.0, round_to(parse_locale_float(matched.get("wastePct")), 2)),
                ),
            }
        )

    return {
        **recipe,
        "ingredients": next_ingredients,
    }


def count_pantry_usage(
    pantry_item: dict[str, Any] | None,
    recipes: list[dict[str, Any]] | None,
) -> int:
    if not pantry_item or not isinstance(recipes, list):
        return 0
    count = 0
    for recipe in recipes:
        ings = recipe.get("ingredients") if isinstance(recipe, dict) else None
        if not isinstance(ings, list):
            continue
        if any(match_pantry_item(ing, [pantry_item]) is not None for ing in ings):
            count += 1
    return count


Listener = Callable[[Any, str], None]


class Store:
    """Reactive store backed by a StorageProtocol implementation."""

    def __init__(self, storage: StorageProtocol | None = None) -> None:
        self._storage = storage
        self._meta: MetaState = {
            "schemaVersion": 2,
            "activeView": "escandallos",
            "activeRecipeId": None,
            "activeScheduleId": None,
            "migratedFromV1": False,
        }
        self._pantry: PantryState = {
            "updatedAt": None,
            "source": "embedded",
            "sourceName": "",
            "items": [],
        }
        self._recipes: RecipesState = {
            "updatedAt": None,
            "items": [],
        }
        self._schedules: SchedulesState = {
            "updatedAt": None,
            "items": [],
        }
        self._listeners: dict[str, list[Listener]] = {
            "pantry": [],
            "recipes": [],
            "schedules": [],
            "meta": [],
            "error": [],
            "*": [],
        }
        self._initialized = False

    def is_initialized(self) -> bool:
        return self._initialized

    def _emit(self, domain: str, payload: Any) -> None:
        for fn in list(self._listeners.get(domain, [])):
            try:
                fn(payload, domain)
            except Exception as err:  # noqa: BLE001
                print(f"Error en listener de store ({domain}): {err}")
        if domain != "*":
            for fn in list(self._listeners["*"]):
                try:
                    fn(payload, domain)
                except Exception as err:  # noqa: BLE001
                    print(f"Error en listener global de store: {err}")

    def subscribe(self, domain: str, fn: Listener) -> Callable[[], None]:
        target = self._listeners.get(domain, self._listeners["*"])
        if fn not in target:
            target.append(fn)

        def unsubscribe() -> None:
            if fn in target:
                target.remove(fn)

        return unsubscribe

    def _read_json(self, key: str) -> Any:
        if not self._storage:
            return None
        try:
            raw = self._storage.get_item(key)
            if not raw:
                return None
            return json.loads(raw)
        except Exception:  # noqa: BLE001
            return None

    def _write_json(self, key: str, value: Any) -> bool:
        if not self._storage:
            return False
        try:
            self._storage.set_item(key, json.dumps(value, ensure_ascii=False))
            return True
        except StorageQuotaError as err:
            self._emit(
                "error",
                {
                    "type": "quota",
                    "message": (
                        "Espacio de almacenamiento local lleno. Exporta una copia de "
                        "seguridad para no perder cambios."
                    ),
                    "error": err,
                },
            )
            return False
        except Exception as err:  # noqa: BLE001
            self._emit(
                "error",
                {
                    "type": "storage",
                    "message": (
                        "No se pudo guardar en el almacenamiento local del navegador."
                    ),
                    "error": err,
                },
            )
            return False

    def _persist_meta(self) -> None:
        self._write_json(KEYS["meta"], self._meta)

    def _persist_pantry(self) -> None:
        self._write_json(KEYS["pantry"], self._pantry)

    def _persist_recipes(self) -> None:
        self._write_json(KEYS["recipes"], self._recipes)

    def _persist_schedules(self) -> None:
        self._write_json(KEYS["schedules"], self._schedules)

    def _ensure_active_ids(self) -> None:
        recipes = self._recipes["items"]
        if recipes and not any(
            r["id"] == self._meta["activeRecipeId"] for r in recipes
        ):
            self._meta["activeRecipeId"] = recipes[0]["id"]

        schedules = self._schedules["items"]
        if schedules and not any(
            s["id"] == self._meta["activeScheduleId"] for s in schedules
        ):
            self._meta["activeScheduleId"] = schedules[0]["id"]

    def _load_from_storage(self) -> dict[str, bool]:
        saved_meta = self._read_json(KEYS["meta"])
        if isinstance(saved_meta, dict):
            self._meta = {
                **self._meta,
                **saved_meta,
                "schemaVersion": 2,
            }  # type: ignore[typeddict-item]

        saved_pantry = self._read_json(KEYS["pantry"])
        has_pantry = bool(
            isinstance(saved_pantry, dict)
            and isinstance(saved_pantry.get("items"), list)
        )
        if has_pantry:
            self._pantry = {
                "updatedAt": saved_pantry.get("updatedAt") or None,
                "source": saved_pantry.get("source") or "local",
                "sourceName": saved_pantry.get("sourceName") or "",
                "items": [normalize_pantry_record(i) for i in saved_pantry["items"]],
            }

        saved_recipes = self._read_json(KEYS["recipes"])
        has_recipes = bool(
            isinstance(saved_recipes, dict)
            and isinstance(saved_recipes.get("items"), list)
        )
        if has_recipes:
            self._recipes = {
                "updatedAt": saved_recipes.get("updatedAt") or None,
                "items": [normalize_recipe_record(r) for r in saved_recipes["items"]],
            }

        saved_schedules = self._read_json(KEYS["schedules"])
        has_schedules = bool(
            isinstance(saved_schedules, dict)
            and isinstance(saved_schedules.get("items"), list)
        )
        if has_schedules:
            self._schedules = {
                "updatedAt": saved_schedules.get("updatedAt") or None,
                "items": [
                    normalize_schedule_record(s) for s in saved_schedules["items"]
                ],
            }

        return {
            "hasPantryInStorage": has_pantry,
            "hasRecipesInStorage": has_recipes,
            "hasSchedulesInStorage": has_schedules,
        }

    def reload_from_storage_key(self, key: str) -> None:
        """Reload state when another browser tab updates a known storage key."""
        if key not in KEYS.values():
            return
        self._load_from_storage()
        self._ensure_active_ids()
        if key == KEYS["pantry"]:
            self._emit("pantry", self.get_pantry())
        elif key == KEYS["recipes"]:
            self._emit("recipes", self.list_recipes())
        elif key == KEYS["schedules"]:
            self._emit("schedules", self.list_schedules())
        elif key == KEYS["meta"]:
            self._emit("meta", self.get_meta())

    async def init(
        self,
        *,
        fetch_pantry: Callable[[], Awaitable[list[Any]] | list[Any]] | None = None,
        seed_pantry: list[Any] | None = None,
        default_recipe_factory: Callable[[], dict[str, Any]] | None = None,
    ) -> WorkspaceSnapshot:
        presence = self._load_from_storage()
        migrated = False

        if not presence["hasRecipesInStorage"]:
            legacy_recipe = self._read_json(LEGACY_RECIPE_KEY)
            if isinstance(legacy_recipe, dict) and isinstance(
                legacy_recipe.get("ingredients"), list
            ):
                rec = normalize_recipe_record(legacy_recipe)
                self._recipes = {"updatedAt": _now_iso(), "items": [rec]}
                self._meta["activeRecipeId"] = rec["id"]
                migrated = True
            else:
                initial = (
                    normalize_recipe_record(default_recipe_factory())
                    if callable(default_recipe_factory)
                    else create_blank_recipe()
                )
                self._recipes = {"updatedAt": _now_iso(), "items": [initial]}
                self._meta["activeRecipeId"] = initial["id"]
            self._persist_recipes()
        elif len(self._recipes["items"]) == 0:
            initial = (
                normalize_recipe_record(default_recipe_factory())
                if callable(default_recipe_factory)
                else create_blank_recipe()
            )
            self._recipes["items"] = [initial]
            self._persist_recipes()

        if not presence["hasSchedulesInStorage"]:
            legacy_sched = self._read_json(LEGACY_SCHEDULE_KEY)
            if legacy_sched is not None and (
                isinstance(legacy_sched, list)
                or (
                    isinstance(legacy_sched, dict)
                    and isinstance(legacy_sched.get("horario"), list)
                )
            ):
                sched_input = (
                    {"horario": legacy_sched}
                    if isinstance(legacy_sched, list)
                    else legacy_sched
                )
                rec = normalize_schedule_record(sched_input)
                self._schedules = {"updatedAt": _now_iso(), "items": [rec]}
                self._meta["activeScheduleId"] = rec["id"]
                migrated = True
            else:
                empty = normalize_schedule_record(
                    {"employee": "", "horario": create_empty_schedule_array()}
                )
                self._schedules = {"updatedAt": _now_iso(), "items": [empty]}
                self._meta["activeScheduleId"] = empty["id"]
            self._persist_schedules()
        elif len(self._schedules["items"]) == 0:
            empty = normalize_schedule_record(
                {"employee": "", "horario": create_empty_schedule_array()}
            )
            self._schedules["items"] = [empty]
            self._persist_schedules()

        if not presence["hasPantryInStorage"]:
            loaded_items: list[Any] | None = None
            source = "embedded"

            if callable(fetch_pantry):
                try:
                    fetched = fetch_pantry()
                    if inspect.isawaitable(fetched):
                        fetched = await fetched
                    if isinstance(fetched, list):
                        loaded_items = fetched
                        source = "server"
                except Exception:  # noqa: BLE001
                    loaded_items = None

            if loaded_items is None:
                loaded_items = (
                    list(seed_pantry) if isinstance(seed_pantry, list) else []
                )
                source = "embedded"

            self._pantry = {
                "updatedAt": _now_iso(),
                "source": source,
                "sourceName": "",
                "items": [normalize_pantry_record(item) for item in loaded_items],
            }
            self._persist_pantry()

        if migrated:
            self._meta["migratedFromV1"] = True
        self._ensure_active_ids()
        self._persist_meta()
        self._initialized = True
        return self.get_snapshot()

    def get_snapshot(self) -> WorkspaceSnapshot:
        return {
            "meta": copy.deepcopy(self._meta),
            "pantry": copy.deepcopy(self._pantry),
            "recipes": copy.deepcopy(self._recipes),
            "schedules": copy.deepcopy(self._schedules),
        }

    def get_meta(self) -> MetaState:
        return copy.deepcopy(self._meta)

    def set_active_view(self, view_name: str) -> None:
        if self._meta["activeView"] == view_name:
            return
        self._meta["activeView"] = view_name
        self._persist_meta()
        self._emit("meta", self.get_meta())

    def get_pantry(self) -> list[PantryItem]:
        return [copy.deepcopy(item) for item in self._pantry["items"]]

    def get_pantry_meta(self) -> dict[str, Any]:
        return {
            "updatedAt": self._pantry["updatedAt"],
            "source": self._pantry["source"],
            "sourceName": self._pantry["sourceName"],
        }

    def set_pantry(
        self, items: list[dict[str, Any]], meta: dict[str, Any] | None = None
    ) -> list[PantryItem]:
        meta_dict = meta or {}
        normalized = [
            normalize_pantry_record(item)
            for item in (items if isinstance(items, list) else [])
        ]
        self._pantry = {
            "updatedAt": _now_iso(),
            "source": meta_dict.get("source") or self._pantry["source"] or "local",
            "sourceName": (
                meta_dict["sourceName"]
                if "sourceName" in meta_dict
                else self._pantry["sourceName"]
            ),
            "items": normalized,
        }
        self._persist_pantry()
        snapshot = self.get_pantry()
        self._emit("pantry", snapshot)
        return snapshot

    def upsert_pantry_item(self, raw_item: dict[str, Any]) -> PantryItem | None:
        normalized = normalize_pantry_record(raw_item)
        if not normalized["name"]:
            return None

        target_name = fold_text(normalized["name"])
        target_unit = normalize_unit(normalized["unit"])

        idx = -1
        raw_id = raw_item.get("id") if isinstance(raw_item, dict) else None
        for i, existing in enumerate(self._pantry["items"]):
            if (raw_id and existing["id"] == raw_id) or (
                fold_text(existing["name"]) == target_name
                and normalize_unit(existing["unit"]) == target_unit
            ):
                idx = i
                break

        if idx >= 0:
            saved: PantryItem = {
                **self._pantry["items"][idx],
                **normalized,
                "id": self._pantry["items"][idx]["id"],
            }
            self._pantry["items"][idx] = saved
        else:
            saved = normalized
            self._pantry["items"].append(saved)

        self._pantry["updatedAt"] = _now_iso()
        self._pantry["source"] = "local"
        self._persist_pantry()
        self._emit("pantry", self.get_pantry())
        return copy.deepcopy(saved)

    def merge_seed_pantry(
        self,
        seed_items: list[dict[str, Any]],
        mode: str = "merge",
        source: str = "server",
    ) -> dict[str, int]:
        incoming = [
            normalize_pantry_record(item)
            for item in (seed_items if isinstance(seed_items, list) else [])
        ]

        if mode == "replace":
            self._pantry = {
                "updatedAt": _now_iso(),
                "source": source,
                "sourceName": "",
                "items": incoming,
            }
            self._persist_pantry()
            self._emit("pantry", self.get_pantry())
            return {"added": len(incoming), "total": len(incoming)}

        existing_keys = {
            f"{fold_text(item['name'])}::{normalize_unit(item['unit'])}"
            for item in self._pantry["items"]
        }
        added = 0
        for item in incoming:
            key = f"{fold_text(item['name'])}::{normalize_unit(item['unit'])}"
            if key not in existing_keys:
                existing_keys.add(key)
                self._pantry["items"].append(item)
                added += 1

        self._pantry["updatedAt"] = _now_iso()
        self._persist_pantry()
        self._emit("pantry", self.get_pantry())
        return {"added": added, "total": len(self._pantry["items"])}

    def list_recipes(self) -> list[Recipe]:
        return [copy.deepcopy(r) for r in self._recipes["items"]]

    def get_recipe(self, recipe_id: str) -> Recipe | None:
        for r in self._recipes["items"]:
            if r["id"] == recipe_id:
                return copy.deepcopy(r)
        return None

    def get_active_recipe(self) -> Recipe:
        self._ensure_active_ids()
        for r in self._recipes["items"]:
            if r["id"] == self._meta["activeRecipeId"]:
                return copy.deepcopy(r)
        if self._recipes["items"]:
            return copy.deepcopy(self._recipes["items"][0])
        return create_blank_recipe()

    def set_active_recipe(self, recipe_id: str) -> Recipe | None:
        for r in self._recipes["items"]:
            if r["id"] == recipe_id:
                self._meta["activeRecipeId"] = r["id"]
                self._persist_meta()
                self._emit("meta", self.get_meta())
                return copy.deepcopy(r)
        return None

    def save_recipe(self, recipe: dict[str, Any]) -> Recipe:
        normalized = normalize_recipe_record({**recipe, "updatedAt": _now_iso()})
        idx = next(
            (
                i
                for i, r in enumerate(self._recipes["items"])
                if r["id"] == normalized["id"]
            ),
            -1,
        )
        if idx >= 0:
            self._recipes["items"][idx] = normalized
        else:
            self._recipes["items"].insert(0, normalized)
        self._recipes["updatedAt"] = normalized["updatedAt"]
        self._meta["activeRecipeId"] = normalized["id"]
        self._persist_recipes()
        self._persist_meta()
        self._emit("recipes", self.list_recipes())
        return copy.deepcopy(normalized)

    def create_recipe(self, initial: dict[str, Any] | None = None) -> Recipe:
        merged = {**create_blank_recipe(), **(initial or {})}
        merged["id"] = generate_id()
        merged["updatedAt"] = _now_iso()
        created = normalize_recipe_record(merged)
        self._recipes["items"].insert(0, created)
        self._recipes["updatedAt"] = created["updatedAt"]
        self._meta["activeRecipeId"] = created["id"]
        self._persist_recipes()
        self._persist_meta()
        self._emit("recipes", self.list_recipes())
        self._emit("meta", self.get_meta())
        return copy.deepcopy(created)

    def duplicate_recipe(self, recipe_id: str) -> Recipe | None:
        idx = next(
            (i for i, r in enumerate(self._recipes["items"]) if r["id"] == recipe_id),
            -1,
        )
        if idx < 0:
            return None
        source = self._recipes["items"][idx]
        cloned_source = copy.deepcopy(source)
        cloned_source["id"] = generate_id()
        cloned_source["recipeName"] = (
            f"{source['recipeName']} (Copia)"
            if source["recipeName"]
            else "Escandallo (Copia)"
        )
        cloned_source["updatedAt"] = _now_iso()
        copy_rec = normalize_recipe_record(cloned_source)
        copy_rec["ingredients"] = [
            {**ing, "id": generate_id()} for ing in copy_rec["ingredients"]
        ]
        self._recipes["items"].insert(idx + 1, copy_rec)
        self._recipes["updatedAt"] = copy_rec["updatedAt"]
        self._meta["activeRecipeId"] = copy_rec["id"]
        self._persist_recipes()
        self._persist_meta()
        self._emit("recipes", self.list_recipes())
        self._emit("meta", self.get_meta())
        return copy.deepcopy(copy_rec)

    def delete_recipe(self, recipe_id: str) -> Recipe | None:
        idx = next(
            (i for i, r in enumerate(self._recipes["items"]) if r["id"] == recipe_id),
            -1,
        )
        if idx < 0:
            return None
        self._recipes["items"].pop(idx)
        if len(self._recipes["items"]) == 0:
            self._recipes["items"].append(create_blank_recipe())
        if self._meta["activeRecipeId"] == recipe_id:
            next_idx = min(idx, len(self._recipes["items"]) - 1)
            self._meta["activeRecipeId"] = self._recipes["items"][next_idx]["id"]
        self._recipes["updatedAt"] = _now_iso()
        self._persist_recipes()
        self._persist_meta()
        self._emit("recipes", self.list_recipes())
        self._emit("meta", self.get_meta())
        return self.get_active_recipe()

    def list_schedules(self) -> list[ScheduleRecord]:
        return [copy.deepcopy(s) for s in self._schedules["items"]]

    def get_schedule(self, schedule_id: str) -> ScheduleRecord | None:
        for s in self._schedules["items"]:
            if s["id"] == schedule_id:
                return copy.deepcopy(s)
        return None

    def get_active_schedule(self) -> ScheduleRecord:
        self._ensure_active_ids()
        for s in self._schedules["items"]:
            if s["id"] == self._meta["activeScheduleId"]:
                return copy.deepcopy(s)
        if self._schedules["items"]:
            return copy.deepcopy(self._schedules["items"][0])
        return normalize_schedule_record(
            {"employee": "", "horario": create_empty_schedule_array()}
        )

    def set_active_schedule(self, schedule_id: str) -> ScheduleRecord | None:
        for s in self._schedules["items"]:
            if s["id"] == schedule_id:
                self._meta["activeScheduleId"] = s["id"]
                self._persist_meta()
                self._emit("meta", self.get_meta())
                return copy.deepcopy(s)
        return None

    def save_schedule(self, record: dict[str, Any]) -> ScheduleRecord:
        normalized = normalize_schedule_record({**record, "updatedAt": _now_iso()})
        idx = next(
            (
                i
                for i, s in enumerate(self._schedules["items"])
                if s["id"] == normalized["id"]
            ),
            -1,
        )
        if idx >= 0:
            self._schedules["items"][idx] = normalized
        else:
            self._schedules["items"].append(normalized)
        self._schedules["updatedAt"] = normalized["updatedAt"]
        self._meta["activeScheduleId"] = normalized["id"]
        self._persist_schedules()
        self._persist_meta()
        self._emit("schedules", self.list_schedules())
        return copy.deepcopy(normalized)

    def create_schedule(
        self, employee: str = "", horario: Sequence[Mapping[str, Any]] | None = None
    ) -> ScheduleRecord:
        created = normalize_schedule_record(
            {
                "id": generate_id(),
                "employee": employee,
                "horario": horario
                if horario is not None
                else create_empty_schedule_array(),
                "updatedAt": _now_iso(),
            }
        )
        self._schedules["items"].append(created)
        self._schedules["updatedAt"] = created["updatedAt"]
        self._meta["activeScheduleId"] = created["id"]
        self._persist_schedules()
        self._persist_meta()
        self._emit("schedules", self.list_schedules())
        self._emit("meta", self.get_meta())
        return copy.deepcopy(created)

    def duplicate_schedule(self, schedule_id: str) -> ScheduleRecord | None:
        idx = next(
            (
                i
                for i, s in enumerate(self._schedules["items"])
                if s["id"] == schedule_id
            ),
            -1,
        )
        if idx < 0:
            return None
        source = self._schedules["items"][idx]
        cloned_source = copy.deepcopy(source)
        cloned_source["id"] = generate_id()
        cloned_source["employee"] = (
            f"{source['employee']} (copia)" if source["employee"] else ""
        )
        cloned_source["updatedAt"] = _now_iso()
        copy_sched = normalize_schedule_record(cloned_source)
        self._schedules["items"].insert(idx + 1, copy_sched)
        self._schedules["updatedAt"] = copy_sched["updatedAt"]
        self._meta["activeScheduleId"] = copy_sched["id"]
        self._persist_schedules()
        self._persist_meta()
        self._emit("schedules", self.list_schedules())
        self._emit("meta", self.get_meta())
        return copy.deepcopy(copy_sched)

    def delete_schedule(self, schedule_id: str) -> ScheduleRecord | None:
        idx = next(
            (
                i
                for i, s in enumerate(self._schedules["items"])
                if s["id"] == schedule_id
            ),
            -1,
        )
        if idx < 0:
            return None
        self._schedules["items"].pop(idx)
        if len(self._schedules["items"]) == 0:
            self._schedules["items"].append(
                normalize_schedule_record(
                    {"employee": "", "horario": create_empty_schedule_array()}
                )
            )
        if self._meta["activeScheduleId"] == schedule_id:
            next_idx = min(idx, len(self._schedules["items"]) - 1)
            self._meta["activeScheduleId"] = self._schedules["items"][next_idx]["id"]
        self._schedules["updatedAt"] = _now_iso()
        self._persist_schedules()
        self._persist_meta()
        self._emit("schedules", self.list_schedules())
        self._emit("meta", self.get_meta())
        return self.get_active_schedule()

    def get_employee_names(self) -> list[str]:
        names_map: dict[str, str] = {}
        for s in self._schedules["items"]:
            name = str(s.get("employee") or "").strip()
            if not name:
                continue
            key = fold_text(name)
            if key not in names_map:
                names_map[key] = name
        return sorted(names_map.values(), key=es_sort_key)

    def export_workspace_backup(self) -> dict[str, Any]:
        return {
            "app": "EscandalloPro",
            "schemaVersion": 2,
            "exportedAt": _now_iso(),
            "meta": {
                "activeView": self._meta["activeView"],
                "activeRecipeId": self._meta["activeRecipeId"],
                "activeScheduleId": self._meta["activeScheduleId"],
            },
            "pantry": {"items": self.get_pantry()},
            "recipes": {"items": self.list_recipes()},
            "schedules": {"items": self.list_schedules()},
        }

    def import_workspace_backup(
        self, raw_input: str | dict[str, Any], mode: str = "replace"
    ) -> dict[str, int]:
        parsed = json.loads(raw_input) if isinstance(raw_input, str) else raw_input
        if not isinstance(parsed, dict):
            raise ValueError("El archivo no contiene un objeto JSON válido.")

        pantry_obj = parsed.get("pantry")
        raw_pantry = (
            pantry_obj["items"]
            if isinstance(pantry_obj, dict)
            and isinstance(pantry_obj.get("items"), list)
            else pantry_obj
            if isinstance(pantry_obj, list)
            else None
        )

        recipes_obj = parsed.get("recipes")
        raw_recipes = (
            recipes_obj["items"]
            if isinstance(recipes_obj, dict)
            and isinstance(recipes_obj.get("items"), list)
            else recipes_obj
            if isinstance(recipes_obj, list)
            else None
        )

        schedules_obj = parsed.get("schedules")
        raw_schedules = (
            schedules_obj["items"]
            if isinstance(schedules_obj, dict)
            and isinstance(schedules_obj.get("items"), list)
            else schedules_obj
            if isinstance(schedules_obj, list)
            else None
        )

        if (
            parsed.get("app") != "EscandalloPro"
            and raw_pantry is None
            and raw_recipes is None
            and raw_schedules is None
        ):
            raise ValueError(
                "El archivo no corresponde a una copia de seguridad de EscandalloPro."
            )

        incoming_pantry = [normalize_pantry_record(i) for i in (raw_pantry or [])]
        incoming_recipes = [normalize_recipe_record(r) for r in (raw_recipes or [])]
        incoming_schedules = [
            normalize_schedule_record(s) for s in (raw_schedules or [])
        ]

        if mode == "replace":
            if raw_pantry is not None:
                self._pantry = {
                    "updatedAt": _now_iso(),
                    "source": "file",
                    "sourceName": "backup",
                    "items": incoming_pantry,
                }
            if raw_recipes is not None:
                self._recipes = {
                    "updatedAt": _now_iso(),
                    "items": (
                        incoming_recipes
                        if len(incoming_recipes) > 0
                        else [create_blank_recipe()]
                    ),
                }
            if raw_schedules is not None:
                self._schedules = {
                    "updatedAt": _now_iso(),
                    "items": (
                        incoming_schedules
                        if len(incoming_schedules) > 0
                        else [
                            normalize_schedule_record(
                                {
                                    "employee": "",
                                    "horario": create_empty_schedule_array(),
                                }
                            )
                        ]
                    ),
                }
            meta_in = parsed.get("meta")
            if isinstance(meta_in, dict):
                if meta_in.get("activeRecipeId"):
                    self._meta["activeRecipeId"] = str(meta_in["activeRecipeId"])
                if meta_in.get("activeScheduleId"):
                    self._meta["activeScheduleId"] = str(meta_in["activeScheduleId"])
        else:
            if incoming_pantry:
                pantry_keys = {
                    f"{fold_text(i['name'])}::{normalize_unit(i['unit'])}"
                    for i in self._pantry["items"]
                }
                for item in incoming_pantry:
                    key = f"{fold_text(item['name'])}::{normalize_unit(item['unit'])}"
                    if key not in pantry_keys:
                        pantry_keys.add(key)
                        self._pantry["items"].append(item)
                self._pantry["updatedAt"] = _now_iso()

            if incoming_recipes:
                existing_ids = {r["id"] for r in self._recipes["items"]}
                for rec in incoming_recipes:
                    to_insert = (
                        {**rec, "id": generate_id()}
                        if rec["id"] in existing_ids
                        else rec
                    )
                    existing_ids.add(to_insert["id"])
                    self._recipes["items"].append(to_insert)  # type: ignore[arg-type]
                self._recipes["updatedAt"] = _now_iso()

            if incoming_schedules:
                existing_ids = {s["id"] for s in self._schedules["items"]}
                existing_names = {
                    fold_text(s["employee"])
                    for s in self._schedules["items"]
                    if fold_text(s["employee"])
                }
                for sched in incoming_schedules:
                    name_key = fold_text(sched["employee"])
                    if name_key and name_key in existing_names:
                        continue
                    to_insert = (
                        {**sched, "id": generate_id()}
                        if sched["id"] in existing_ids
                        else sched
                    )
                    existing_ids.add(to_insert["id"])
                    if name_key:
                        existing_names.add(name_key)
                    self._schedules["items"].append(to_insert)  # type: ignore[arg-type]
                self._schedules["updatedAt"] = _now_iso()

        self._ensure_active_ids()
        self._persist_pantry()
        self._persist_recipes()
        self._persist_schedules()
        self._persist_meta()

        self._emit("pantry", self.get_pantry())
        self._emit("recipes", self.list_recipes())
        self._emit("schedules", self.list_schedules())
        self._emit("meta", self.get_meta())

        return {
            "pantryCount": len(self._pantry["items"]),
            "recipesCount": len(self._recipes["items"]),
            "schedulesCount": len(self._schedules["items"]),
        }

    def estimate_storage_bytes(self) -> int:
        if not self._storage:
            return 0
        total = 0
        for key in KEYS.values():
            try:
                val = self._storage.get_item(key)
                if val:
                    total += len(key.encode("utf-8")) + len(val.encode("utf-8"))
            except Exception:  # noqa: BLE001
                continue
        return total


def create_store(storage: StorageProtocol | None = None) -> Store:
    """Create a Store instance bound to the given StorageProtocol."""
    return Store(storage=storage)
