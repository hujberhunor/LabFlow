from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

from src.utils import compact_line, find_date


MEDICATION_FIELDS = [
    "date",
    "source_file",
    "doc_type",
    "medication",
    "dose_schedule",
    "dose_values",
    "avg_daily_dose",
    "unit",
    "raw_line",
    "confidence",
    "todo",
]


MEDICATION_RE = re.compile(
    r"\b(Euthyrox(?:ot|int)?|Syntroxine|L[- ]?Thyroxin|Thyroxin|thyroxin)\b",
    flags=re.IGNORECASE,
)
NUMBER_RE = re.compile(r"\d+(?:[,.]\d+)?")
DOSE_UNIT_RE = re.compile(r"(?:ug|µg|mikrogramm)", flags=re.IGNORECASE)


@dataclass
class MedicationRecord:
    date: str = ""
    source_file: str = ""
    doc_type: str = ""
    medication: str = ""
    dose_schedule: str = ""
    dose_values: str = ""
    avg_daily_dose: float | None = None
    unit: str = "µg/day"
    raw_line: str = ""
    confidence: float = 0.0
    todo: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def parse_medications(text: str, source_file: str, doc_type: str) -> list[MedicationRecord]:
    records: list[MedicationRecord] = []
    lines = [compact_line(line) for line in text.splitlines()]
    document_date = find_date(text)
    current_date = document_date

    for index, line in enumerate(lines):
        if not line:
            continue
        line_date = find_date(line)
        if line_date:
            current_date = line_date
        if not MEDICATION_RE.search(line):
            continue

        window = " ".join(part for part in lines[max(0, index - 1) : index + 2] if part)
        medication = _medication_name(window)
        parsed = _parse_dose_window(window)
        if parsed:
            values, schedule = parsed
            records.append(
                MedicationRecord(
                    date=current_date,
                    source_file=source_file,
                    doc_type=doc_type,
                    medication=medication,
                    dose_schedule=schedule,
                    dose_values="/".join(_format_number(value) for value in values),
                    avg_daily_dose=round(sum(values) / len(values), 3),
                    raw_line=window,
                    confidence=0.76 if len(values) > 1 else 0.82,
                )
            )
        else:
            records.append(
                MedicationRecord(
                    date=current_date,
                    source_file=source_file,
                    doc_type=doc_type,
                    medication=medication,
                    raw_line=window,
                    confidence=0.2,
                    todo="TODO: gyógyszer említve, de dózis nem parse-olható",
                )
            )

    return _dedupe_records(records)


def _parse_dose_window(text: str) -> tuple[list[float], str] | None:
    folded = text.casefold()
    half_tablet = re.search(
        r"(\d+(?:[,.]\d+)?)\s*(?:ug|µg|mikrogramm)[^.]{0,50}?napi\s*1\s*x\s*1\s*/\s*2",
        text,
        flags=re.IGNORECASE,
    )
    if half_tablet:
        strength = _to_float(half_tablet.group(1))
        if strength is not None:
            value = strength / 2
            return [value], f"napi fél tabletta: {_format_number(value)} µg"

    parenthetical_values = [
        _to_float(match.group(1))
        for match in re.finditer(r"\(\s*(\d+(?:[,.]\d+)?)\s*(?:ug|µg|mikrogramm)\s*\)", text, flags=re.IGNORECASE)
    ]
    parenthetical_values = [value for value in parenthetical_values if value is not None]
    if len(parenthetical_values) >= 2:
        return parenthetical_values, "váltakozó dózis: " + "/".join(_format_number(value) for value in parenthetical_values)

    alternating_patterns = [
        r"egyik nap\s+(\d+(?:[,.]\d+)?)\s*(?:ug|µg|mikrogramm)?[^.]{0,45}?másik nap\s+(\d+(?:[,.]\d+)?)\s*(?:ug|µg|mikrogramm)",
        r"(\d+(?:[,.]\d+)?)\s*(?:ug|µg|mikrogramm)?[^.]{0,35}?másnap\s+(\d+(?:[,.]\d+)?)\s*(?:ug|µg|mikrogramm)",
    ]
    for pattern in alternating_patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            values = [_to_float(group) for group in match.groups()]
            parsed = [value for value in values if value is not None]
            if len(parsed) == 2:
                return parsed, "váltakozó napi dózis: " + "/".join(_format_number(value) for value in parsed)

    unit_matches = list(DOSE_UNIT_RE.finditer(text))
    if not unit_matches:
        return None

    best_values: list[float] = []
    best_start = -1
    for unit_match in unit_matches:
        left = text[max(0, unit_match.start() - 80) : unit_match.start()]
        values = _dose_values_before_unit(left)
        if values and (len(values) > len(best_values) or (len(values) == len(best_values) and unit_match.start() > best_start)):
            best_values = values
            best_start = unit_match.start()

    if not best_values:
        return None

    if len(best_values) > 1 or any(word in folded for word in ["felváltva", "váltakozva", "valtakozva", "másnap"]):
        return best_values, "váltakozó napi dózis: " + "/".join(_format_number(value) for value in best_values)
    return best_values, f"napi {_format_number(best_values[0])} µg"


def _dose_values_before_unit(text: str) -> list[float]:
    tail = re.sub(r"\bés\s*", "-", text[-80:], flags=re.IGNORECASE)
    tail = re.sub(r"(?<=\d)\s*,\s*(?=\d{2,3}\b)", "-", tail)
    matches = list(NUMBER_RE.finditer(tail))
    if not matches:
        return []

    values: list[float] = []
    last_end = matches[-1].end()
    start = matches[-1].start()
    values.append(_to_float(matches[-1].group(0)))
    for match in reversed(matches[:-1]):
        between = tail[match.end() : start]
        if re.fullmatch(r"[\s,;:/+\-–—]*", between):
            values.append(_to_float(match.group(0)))
            start = match.start()
        else:
            break

    values = [value for value in reversed(values) if value is not None]
    if not values:
        return []
    if _looks_like_table_noise(tail[:last_end], values):
        return []
    return values


def _looks_like_table_noise(context: str, values: list[float]) -> bool:
    folded = context.casefold()
    if any(word in folded for word in ["ref", "referencia", "neutrofil", "thrombocita"]):
        return True
    return any(value > 300 for value in values)


def _medication_name(text: str) -> str:
    match = MEDICATION_RE.search(text)
    if not match:
        return ""
    name = match.group(1)
    folded = name.casefold()
    if "syntrox" in folded:
        return "Syntroxine"
    return "Euthyrox/L-Thyroxin"


def _to_float(value: str) -> float | None:
    try:
        return float(value.replace(",", "."))
    except ValueError:
        return None


def _format_number(value: float) -> str:
    if value.is_integer():
        return str(int(value))
    return f"{value:g}"


def _dedupe_records(records: list[MedicationRecord]) -> list[MedicationRecord]:
    deduped: dict[tuple[str, str, str, str, str], MedicationRecord] = {}
    for record in records:
        key = (
            record.date,
            record.source_file,
            record.medication,
            record.dose_values,
            record.todo,
        )
        deduped.setdefault(key, record)
    return list(deduped.values())
