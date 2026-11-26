"""Domain types and storage protocols for EscandalloPro."""

from __future__ import annotations

from typing import Protocol, TypedDict


class StorageQuotaError(Exception):
    """Raised when browser localStorage quota is exceeded."""


class StorageProtocol(Protocol):
    """Minimal key-value storage interface compatible with Web Storage API."""

    def get_item(self, key: str) -> str | None: ...

    def set_item(self, key: str, value: str) -> None: ...

    def remove_item(self, key: str) -> None: ...


class PantryExportItem(TypedDict):
    categoria: str
    name: str
    unit: str
    grossQty: float
    wastePct: float
    unitPrice: float


class PantryItem(PantryExportItem):
    id: str


class Ingredient(TypedDict):
    id: str
    pantryItemId: str | None
    name: str
    grossQty: float
    unit: str
    wastePct: float
    unitPrice: float


class Recipe(TypedDict):
    id: str
    updatedAt: str
    recipeName: str
    recipeCode: str
    recipeCategory: str
    recipeChef: str
    recipeTime: int
    recipeTags: str
    recipePortions: float
    targetFoodCost: float
    taxRate: float
    realMenuPrice: float
    currencySymbol: str
    optIncludeYaml: bool
    optIncludeCallouts: bool
    optWikiLinks: bool
    allergens: list[str]
    ingredients: list[Ingredient]
    recipeSteps: str
    recipePlating: str
    recipeConservation: str


class Shift(TypedDict):
    start: int | None
    end: int | None


class DaySchedule(TypedDict):
    morning: Shift
    evening: Shift


class SerializedShift(TypedDict):
    start: str | None
    end: str | None


class SerializedDaySchedule(TypedDict):
    day: str
    morning: SerializedShift
    evening: SerializedShift


class ScheduleRecord(TypedDict):
    id: str
    updatedAt: str
    employee: str
    horario: list[SerializedDaySchedule]


class MetaState(TypedDict):
    schemaVersion: int
    activeView: str
    activeRecipeId: str | None
    activeScheduleId: str | None
    migratedFromV1: bool


class PantryState(TypedDict):
    updatedAt: str | None
    source: str
    sourceName: str
    items: list[PantryItem]


class RecipesState(TypedDict):
    updatedAt: str | None
    items: list[Recipe]


class SchedulesState(TypedDict):
    updatedAt: str | None
    items: list[ScheduleRecord]


class WorkspaceSnapshot(TypedDict):
    meta: MetaState
    pantry: PantryState
    recipes: RecipesState
    schedules: SchedulesState


class IngredientMetrics(TypedDict):
    gross: float
    waste: float
    price: float
    netQty: float
    totalCost: float
    effectiveUnitPrice: float
    netGrams: float
    hasPonderableWeight: bool


class EnrichedIngredient(Ingredient, IngredientMetrics):
    pass


class RecipeTotals(TypedDict):
    enrichedIngredients: list[EnrichedIngredient]
    totalCost: float
    totalNetGrams: float
    ponderableCount: int
    portions: float
    targetFc: float
    taxPct: float
    realGrossPrice: float
    costPerPortion: float
    suggestedNetPrice: float
    suggestedGrossPrice: float
    realNetPrice: float
    realFoodCostPct: float
    grossMarginPerPortion: float
    totalBatchMargin: float


class ValidationErrorInfo(TypedDict):
    index: int
    field: str
    message: str


class ValidationResult(TypedDict):
    valid: bool
    count: int
    first: ValidationErrorInfo | None


class PantryStats(TypedDict):
    total: int
    categories: int
    avgWaste: float
    avgPrice: float
    withWaste: int
    totalCost: float
