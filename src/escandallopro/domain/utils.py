"""Shared formatting, normalization, sorting, and escaping helpers."""

from __future__ import annotations

import math
import re
import unicodedata
import uuid
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

UNITS: tuple[str, ...] = ("kg", "g", "L", "ml", "ud", "mjo")

UNIT_ALIASES: dict[str, str] = {
    "kg": "kg",
    "kilo": "kg",
    "kilos": "kg",
    "kilogramo": "kg",
    "kilogramos": "kg",
    "g": "g",
    "gr": "g",
    "grs": "g",
    "gramo": "g",
    "gramos": "g",
    "l": "L",
    "litro": "L",
    "litros": "L",
    "ml": "ml",
    "mililitro": "ml",
    "mililitros": "ml",
    "cc": "ml",
    "ud": "ud",
    "uds": "ud",
    "unidad": "ud",
    "unidades": "ud",
    "pieza": "ud",
    "piezas": "ud",
    "mjo": "mjo",
    "manojo": "mjo",
    "manojos": "mjo",
}

MINOR_TITLE_WORDS: frozenset[str] = frozenset(
    {
        "el",
        "la",
        "los",
        "las",
        "lo",
        "un",
        "una",
        "unos",
        "unas",
        "y",
        "e",
        "o",
        "u",
        "ni",
        "que",
        "pero",
        "sino",
        "aunque",
        "como",
        "cuando",
        "donde",
        "mientras",
        "pues",
        "a",
        "al",
        "de",
        "del",
        "en",
        "con",
        "sin",
        "por",
        "para",
        "sobre",
        "entre",
        "hacia",
        "hasta",
        "desde",
        "bajo",
        "contra",
        "durante",
        "mediante",
        "según",
    }
)


def generate_id() -> str:
    """Return a unique string identifier."""
    return str(uuid.uuid4())


def escape_yaml(value: object) -> str:
    """Escape backslashes and double quotes for YAML double-quoted strings."""
    text = "" if value is None else str(value)
    return text.replace("\\", "\\\\").replace('"', '\\"')


def escape_md_cell(value: object) -> str:
    """Escape pipe characters inside Markdown table cells."""
    text = "" if value is None else str(value)
    return text.replace("|", "\\|").strip()


def escape_html(value: object) -> str:
    """Escape HTML special characters."""
    text = "" if value is None else str(value)
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def fold_text(value: object) -> str:
    """Strip diacritics, lowercase, and trim whitespace."""
    text = "" if value is None else str(value)
    decomposed = unicodedata.normalize("NFD", text)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return stripped.lower().strip()


def _is_title_acronym(token: str) -> bool:
    """Match acronyms like 'M.G.' or 'U.E.' without regex \\p{Lu}."""
    i = 0
    n = len(token)
    groups = 0
    while i < n:
        start = i
        while i < n and token[i].isalpha() and token[i].isupper():
            i += 1
        if i > start and i < n and token[i] == ".":
            groups += 1
            i += 1
        else:
            i = start
            break
    if groups == 0:
        return False
    while i < n and token[i].isalpha() and token[i].isupper():
        i += 1
    if i < n and token[i] == ".":
        i += 1
    return i == n


def _capitalize_title_token(token: str) -> str:
    if any(ch.isdigit() for ch in token) or _is_title_acronym(token):
        return token
    lower = token.lower()
    if not lower:
        return ""
    return lower[0].upper() + lower[1:]


def format_title_case(value: object) -> str:
    """Format text in Spanish title case preserving acronyms and minor words."""
    if value is None:
        return ""
    text = " ".join(str(value).split())
    if not text:
        return ""

    out: list[str] = []
    i = 0
    n = len(text)
    position = 0

    while i < n:
        if text[i].isalnum():
            j = i + 1
            while j < n and (text[j].isalnum() or text[j] in ("'", "’", ".")):
                j += 1
            token = text[i:j]
            is_first = position == 0
            position += 1
            if not is_first and fold_text(token) in MINOR_TITLE_WORDS:
                out.append(token.lower())
            else:
                out.append(_capitalize_title_token(token))
            i = j
        else:
            out.append(text[i])
            i += 1

    return "".join(out)


def normalize_unit(unit: object) -> str:
    """Normalize unit aliases to one of UNITS, defaulting to 'kg'."""
    if unit is None:
        return "kg"
    raw = str(unit).strip()
    if not raw:
        return "kg"
    direct = UNIT_ALIASES.get(raw)
    if direct:
        return direct
    return UNIT_ALIASES.get(raw.lower(), "kg")


def parse_locale_float(val: object) -> float:
    """Parse Spanish/English formatted numbers, returning 0.0 on invalid input."""
    if isinstance(val, bool) or val is None or val == "":
        return 0.0
    if isinstance(val, (int, float)):
        fval = float(val)
        return fval if math.isfinite(fval) else 0.0

    cleaned = re.sub(r"[^0-9.,\-]", "", str(val).strip())
    if not cleaned:
        return 0.0

    has_comma = "," in cleaned
    has_dot = "." in cleaned
    if has_comma and has_dot:
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    elif has_comma:
        cleaned = cleaned.replace(",", ".")

    try:
        parsed = float(cleaned)
    except ValueError:
        match = re.match(r"^-?\d+(?:\.\d+)?", cleaned)
        if not match:
            return 0.0
        parsed = float(match.group(0))

    return parsed if math.isfinite(parsed) else 0.0


def _to_decimal_quantized(val: float, decimals: int) -> Decimal:
    places = max(0, int(decimals))
    quant = Decimal(1) if places == 0 else Decimal(f"1e-{places}")
    try:
        dec = Decimal(str(val)).quantize(quant, rounding=ROUND_HALF_UP)
    except InvalidOperation:
        dec = Decimal(0).quantize(quant)
    if dec == 0:
        dec = Decimal(0).quantize(quant)
    return dec


def round_to(value: object, decimals: int) -> float:
    """Round half-up to the requested decimal places."""
    num = (
        float(value)
        if isinstance(value, (int, float)) and not isinstance(value, bool)
        else parse_locale_float(value)
    )
    if not math.isfinite(num):
        return 0.0
    result = float(_to_decimal_quantized(num, decimals))
    return 0.0 if result == 0.0 else result


def format_number(num: object, decimals: int = 2) -> str:
    """Format a number with fixed decimals and Spanish comma separator."""
    val = (
        float(num)
        if isinstance(num, (int, float)) and not isinstance(num, bool)
        else parse_locale_float(num)
    )
    places = max(0, int(decimals))
    if not math.isfinite(val):
        val = 0.0
    dec = _to_decimal_quantized(val, places)
    return f"{dec:.{places}f}".replace(".", ",")


def format_currency(num: object, symbol: str = "€") -> str:
    """Format a monetary amount with two decimals and currency symbol."""
    return f"{format_number(num, 2)} {symbol}"


def compact_number_str(val: float) -> str:
    """Format a float like JS String(num), omitting '.0' for whole numbers."""
    if not math.isfinite(val):
        return "0"
    if val == int(val):
        return str(int(val))
    return str(val)


def slugify_filename(text: object) -> str:
    """Create a safe lowercase ASCII filename slug."""
    raw = "" if text is None else str(text)
    decomposed = unicodedata.normalize("NFD", raw)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    lowered = stripped.lower().strip()
    cleaned = re.sub(r"[^a-z0-9\s-]", "", lowered)
    slug = re.sub(r"[\s_-]+", "-", cleaned).strip("-")
    return slug or "escandallo-cocina"


def es_sort_key(text: object, *, numeric: bool = False) -> tuple[Any, ...]:
    """Locale-independent Spanish sort key (accent/case insensitive, optional natural numbers)."""
    folded = fold_text(text)
    if not numeric:
        return (folded,)
    parts = re.split(r"(\d+)", folded)
    key: list[tuple[int, int | str]] = []
    for part in parts:
        if not part:
            continue
        if part.isdigit():
            key.append((0, int(part)))
        else:
            key.append((1, part))
    return tuple(key)
