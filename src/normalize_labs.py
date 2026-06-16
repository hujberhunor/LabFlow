from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from src.utils import LabRecord, parse_numeric, split_comparator


UNIT_ALIASES = {
    "TSH": {
        "?iu/ml": "µIU/mL",
        "uiu/ml": "µIU/mL",
        "µiu/ml": "µIU/mL",
        "μiu/ml": "µIU/mL",
        "miu/l": "µIU/mL",
        "miu/l.": "µIU/mL",
        "miu": "µIU/mL",
    },
    "FT4": {
        "ng/dl": "ng/dL",
    },
    "FT3": {
        "pg/ml": "pg/mL",
    },
}


def load_aliases(path: Path) -> dict[str, list[str]]:
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    return {str(key): [str(item) for item in values] for key, values in data.items()}


def alias_terms(aliases: dict[str, list[str]]) -> list[str]:
    terms: list[str] = []
    for key, values in aliases.items():
        terms.append(key)
        terms.extend(values)
    return sorted(set(terms), key=len, reverse=True)


def normalize_test_key(test_name: str, aliases: dict[str, list[str]]) -> str:
    name = test_name.casefold()
    for key, values in aliases.items():
        candidates = [key, *values]
        for candidate in candidates:
            pattern = r"(?<!\w)" + re.escape(candidate.casefold()) + r"(?!\w)"
            if re.search(pattern, name):
                return key
    fallback = re.sub(r"[^0-9A-Za-zÁÉÍÓÖŐÚÜŰáéíóöőúüű]+", "_", test_name).strip("_")
    return fallback.upper() if fallback else ""


def normalize_record(record: LabRecord, aliases: dict[str, list[str]]) -> LabRecord:
    if not record.test_key:
        record.test_key = normalize_test_key(record.test_name, aliases)

    comparator, numeric_part = split_comparator(record.value_raw)
    if record.value_numeric is None:
        record.value_numeric = parse_numeric(numeric_part)
    if not record.comparator and record.value_numeric is not None:
        record.comparator = comparator

    original_unit = record.unit
    record.unit = normalize_unit(record.test_key, record.unit)
    if not original_unit and record.unit:
        note = "Unit inferred from normalized test key"
        record.note = f"{record.note}; {note}" if record.note else note

    record.confidence = max(0.0, min(1.0, float(record.confidence or 0.0)))
    return record


def normalize_records(records: list[LabRecord], aliases: dict[str, list[str]]) -> list[dict[str, Any]]:
    return [normalize_record(record, aliases).to_dict() for record in records]


def normalize_unit(test_key: str, unit: str | None) -> str:
    cleaned = (unit or "").strip()
    if not cleaned:
        defaults = {"TSH": "µIU/mL", "FT4": "ng/dL", "FT3": "pg/mL"}
        return defaults.get(test_key, "")

    compact = re.sub(r"\s+", "", cleaned).casefold().replace("μ", "µ")
    per_liter = compact.replace("/l", "/l")
    aliases = UNIT_ALIASES.get(test_key, {})
    return aliases.get(per_liter, cleaned)
