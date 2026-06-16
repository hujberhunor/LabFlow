from __future__ import annotations

import re

from src.normalize_labs import normalize_test_key
from src.utils import LabRecord, compact_line, find_date, parse_numeric, parse_ref_range, split_comparator


VALUE_RE = r"(<=|>=|<|>|=)?\s*([-+]?\d+(?:[,.]\d+)?|negatív|pozitív|kétes|reaktív|nonreaktív)"
UNIT_RE = r"([A-Za-zÁÉÍÓÖŐÚÜŰáéíóöőúüű/%µμ\^0-9.*-]+)?"
FLAG_WORDS = ("magas", "alacsony", "kóros", "validált", "eltérés", "low", "high", "h", "l")


def parse_lab_lines(text: str, source_file: str, doc_type: str, aliases: dict[str, list[str]], confidence: float) -> tuple[list[LabRecord], list[dict[str, str]]]:
    records: list[LabRecord] = []
    review: list[dict[str, str]] = []
    date = find_date(text)
    terms = sorted({term for values in aliases.values() for term in values} | set(aliases.keys()), key=len, reverse=True)

    for raw in text.splitlines():
        line = compact_line(raw)
        if not line or not any(term.casefold() in line.casefold() for term in terms):
            continue

        parsed = parse_line(line, date, source_file, doc_type, aliases, confidence)
        if parsed:
            records.append(parsed)
        else:
            review.append(
                {
                    "source_file": source_file,
                    "doc_type": doc_type,
                    "raw_line": line,
                    "note": "Known lab alias found, but value pattern was not parseable",
                }
            )

    return records, review


def parse_line(line: str, date: str, source_file: str, doc_type: str, aliases: dict[str, list[str]], confidence: float) -> LabRecord | None:
    alias = _find_alias(line, aliases)
    if not alias:
        return None

    alias_start = line.casefold().find(alias.casefold())
    after_name = line[alias_start + len(alias):]
    value_match = re.search(VALUE_RE, after_name, flags=re.IGNORECASE)
    if not value_match:
        return None

    comparator = value_match.group(1) or "="
    value_raw = f"{value_match.group(1) or ''}{value_match.group(2)}".strip()
    value_numeric = parse_numeric(value_match.group(2))
    rest = after_name[value_match.end():].strip()

    unit = ""
    unit_match = re.match(UNIT_RE, rest)
    if unit_match:
        unit = (unit_match.group(1) or "").strip(" ,;")

    ref_low, ref_high = parse_ref_range(rest)
    flag = _find_flag(line)
    test_key = normalize_test_key(alias, aliases)

    return LabRecord(
        date=date,
        source_file=source_file,
        doc_type=doc_type,
        test_name=alias,
        test_key=test_key,
        value_raw=value_raw,
        value_numeric=value_numeric,
        comparator=comparator,
        unit=unit,
        ref_low=ref_low,
        ref_high=ref_high,
        flag=flag,
        raw_line=line,
        confidence=confidence,
        note="" if value_numeric is not None else "Textual value retained",
    )


def _find_alias(line: str, aliases: dict[str, list[str]]) -> str:
    folded = line.casefold()
    candidates: list[str] = []
    for key, values in aliases.items():
        candidates.append(key)
        candidates.extend(values)
    for candidate in sorted(set(candidates), key=len, reverse=True):
        if re.search(r"(?<!\w)" + re.escape(candidate.casefold()) + r"(?!\w)", folded):
            return candidate
    return ""


def _find_flag(line: str) -> str:
    folded = line.casefold()
    for word in FLAG_WORDS:
        if re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", folded):
            return word
    return ""
