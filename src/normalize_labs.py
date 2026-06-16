from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from src.utils import LabRecord, parse_numeric, split_comparator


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

    record.confidence = max(0.0, min(1.0, float(record.confidence or 0.0)))
    return record


def normalize_records(records: list[LabRecord], aliases: dict[str, list[str]]) -> list[dict[str, Any]]:
    return [normalize_record(record, aliases).to_dict() for record in records]
