from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Any


RECORD_FIELDS = [
    "date",
    "source_file",
    "doc_type",
    "test_name",
    "test_key",
    "value_raw",
    "value_numeric",
    "comparator",
    "unit",
    "ref_low",
    "ref_high",
    "flag",
    "raw_line",
    "confidence",
    "note",
]


@dataclass
class LabRecord:
    date: str = ""
    source_file: str = ""
    doc_type: str = ""
    test_name: str = ""
    test_key: str = ""
    value_raw: str = ""
    value_numeric: float | None = None
    comparator: str = ""
    unit: str = ""
    ref_low: float | None = None
    ref_high: float | None = None
    flag: str = ""
    raw_line: str = ""
    confidence: float = 0.0
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def ensure_dirs() -> None:
    for path in ["input/pdf", "input/validated", "output/text", "output/plots", "config"]:
        Path(path).mkdir(parents=True, exist_ok=True)


def normalize_decimal(value: str | None) -> str:
    if value is None:
        return ""
    return value.strip().replace(",", ".")


def parse_numeric(value: str | None) -> float | None:
    cleaned = normalize_decimal(value)
    match = re.search(r"[-+]?\d+(?:\.\d+)?", cleaned)
    if not match:
        return None
    try:
        return float(match.group(0))
    except ValueError:
        return None


def split_comparator(value: str | None) -> tuple[str, str]:
    if not value:
        return "", ""
    text = value.strip()
    match = re.match(r"^(<=|>=|<|>|=)\s*(.+)$", text)
    if not match:
        return "=", text
    return match.group(1), match.group(2).strip()


def parse_ref_range(text: str | None) -> tuple[float | None, float | None]:
    if not text:
        return None, None
    normalized = normalize_decimal(text)
    range_match = re.search(
        r"([-+]?\d+(?:\.\d+)?)\s*(?:-|–|—|to|ig)\s*([-+]?\d+(?:\.\d+)?)",
        normalized,
        flags=re.IGNORECASE,
    )
    if range_match:
        return float(range_match.group(1)), float(range_match.group(2))
    low_match = re.search(r"(?:>|>=)\s*([-+]?\d+(?:\.\d+)?)", normalized)
    high_match = re.search(r"(?:<|<=)\s*([-+]?\d+(?:\.\d+)?)", normalized)
    return (
        float(low_match.group(1)) if low_match else None,
        float(high_match.group(1)) if high_match else None,
    )


def find_date(text: str) -> str:
    patterns = [
        r"\b(20\d{2})[.\-/ ]+(1[0-2]|0?[1-9])[.\-/ ]+(3[01]|[12]\d|0?[1-9])\b",
        r"\b(3[01]|[12]\d|0?[1-9])[.\-/ ]+(1[0-2]|0?[1-9])[.\-/ ]+(20\d{2})\b",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if not match:
            continue
        groups = match.groups()
        if len(groups[0]) == 4:
            year, month, day = groups
        else:
            day, month, year = groups
        try:
            return datetime(int(year), int(month), int(day)).date().isoformat()
        except ValueError:
            continue
    month_match = re.search(
        r"\b(20\d{2})\.?\s*"
        r"(január|januar|február|februar|március|marcius|április|aprilis|május|majus|június|junius|julius|július|augusztus|"
        r"szeptember|október|november|december)\s+"
        r"(3[01]|[12]\d|0?[1-9])\.?",
        text,
        flags=re.IGNORECASE,
    )
    if month_match:
        months = {
            "január": 1,
            "januar": 1,
            "február": 2,
            "februar": 2,
            "március": 3,
            "marcius": 3,
            "április": 4,
            "aprilis": 4,
            "május": 5,
            "majus": 5,
            "június": 6,
            "junius": 6,
            "julius": 7,
            "július": 7,
            "augusztus": 8,
            "szeptember": 9,
            "október": 10,
            "november": 11,
            "december": 12,
        }
        year, month_name, day = month_match.groups()
        try:
            return datetime(int(year), months[month_name.casefold()], int(day)).date().isoformat()
        except ValueError:
            return ""
    return ""


def compact_line(line: str) -> str:
    return re.sub(r"\s+", " ", line).strip()


def likely_lab_line(line: str, alias_terms: list[str]) -> bool:
    folded = line.casefold()
    return any(term.casefold() in folded for term in alias_terms)


def dicts_from_records(records: list[LabRecord]) -> list[dict[str, Any]]:
    return [record.to_dict() for record in records]
