from __future__ import annotations

import re

from src.normalize_labs import normalize_test_key
from src.utils import LabRecord, compact_line, find_date, parse_numeric, parse_ref_range, split_comparator


VALUE_RE = r"(<=|>=|<|>|=)?\s*([-+]?\d+(?:[,.]\d+)?|negatív|pozitív|kétes|reaktív|nonreaktív)"
UNIT_RE = r"([A-Za-zÁÉÍÓÖŐÚÜŰáéíóöőúüű/%µμ\^0-9.*-]+)?"
FLAG_WORDS = ("magas", "alacsony", "kóros", "validált", "eltérés", "low", "high", "h", "l")
BLOCKED_CONTEXT = ("kontroll", "múlva", "adag", "euthyrox", "thyroxin", "uh", "ultrahang", "vért vett", "vettünk vért")
VALUE_ONLY_RE = re.compile(r"^(<=|>=|<|>|=)?\s*([-+]?\d+(?:[,.]\d+)?)$")
FLAG_ONLY_RE = re.compile(r"^[+-]$")


def parse_lab_lines(text: str, source_file: str, doc_type: str, aliases: dict[str, list[str]], confidence: float) -> tuple[list[LabRecord], list[dict[str, str]]]:
    records: list[LabRecord] = []
    review: list[dict[str, str]] = []
    document_date = find_date(text)
    terms = sorted({term for values in aliases.values() for term in values} | set(aliases.keys()), key=len, reverse=True)
    lines = [compact_line(raw) for raw in text.splitlines()]
    consumed: set[int] = set()

    if doc_type == "modern_lab":
        block_records, consumed = _parse_vertical_blocks(lines, source_file, doc_type, aliases, confidence, document_date)
        records.extend(block_records)

    current_date = document_date
    for index, line in enumerate(lines):
        if not line or not any(term.casefold() in line.casefold() for term in terms):
            continue
        line_date = find_date(line)
        if line_date:
            current_date = line_date
        if index in consumed:
            continue

        parsed = parse_line(line, current_date, source_file, doc_type, aliases, confidence)
        if parsed:
            records.extend(parsed)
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


def parse_line(line: str, date: str, source_file: str, doc_type: str, aliases: dict[str, list[str]], confidence: float) -> list[LabRecord]:
    records: list[LabRecord] = []
    candidates = _alias_candidates(aliases)
    alias_pattern = "|".join(re.escape(candidate) for candidate in candidates)
    pair_re = re.compile(
        rf"(?<!\w)(?P<alias>{alias_pattern})(?!\w)"
        rf"(?P<between>\s*(?::|=)?\s*)"
        rf"(?P<comparator><=|>=|<|>|=)?\s*"
        rf"(?P<value>[-+]?\d+(?:[,.]\d+)?|negatív|pozitív|kétes|reaktív|nonreaktív)"
        rf"\s*(?P<unit>[A-Za-zÁÉÍÓÖŐÚÜŰáéíóöőúüű/%µμ\^0-9.*-]+)?",
        flags=re.IGNORECASE,
    )

    for match in pair_re.finditer(line):
        alias = match.group("alias")
        context_start = max(0, match.start() - 35)
        context = line[context_start : match.start()].casefold()
        between = (match.group("between") or "").casefold()
        unit = (match.group("unit") or "").strip(" ,;()")
        if not unit:
            unit = _unit_after_value(line[match.end() :])
        if _looks_like_non_result_context(context, between, unit):
            continue

        comparator = match.group("comparator") or "="
        value_raw = f"{match.group('comparator') or ''}{match.group('value')}".strip()
        value_numeric = parse_numeric(match.group("value"))
        rest = line[match.end() :]
        ref_low, ref_high = parse_ref_range(rest)
        records.append(
            LabRecord(
                date=date,
                source_file=source_file,
                doc_type=doc_type,
                test_name=alias,
                test_key=normalize_test_key(alias, aliases),
                value_raw=value_raw,
                value_numeric=value_numeric,
                comparator=comparator,
                unit=unit,
                ref_low=ref_low,
                ref_high=ref_high,
                flag=_find_flag(line),
                raw_line=line,
                confidence=confidence,
                note="" if value_numeric is not None else "Textual value retained",
            )
        )
    return records


def _parse_vertical_blocks(
    lines: list[str],
    source_file: str,
    doc_type: str,
    aliases: dict[str, list[str]],
    confidence: float,
    document_date: str,
) -> tuple[list[LabRecord], set[int]]:
    records: list[LabRecord] = []
    consumed: set[int] = set()
    current_date = document_date
    candidates = _alias_candidates(aliases)

    for index, line in enumerate(lines):
        line_date = find_date(line)
        if line_date:
            current_date = line_date
        alias = _exact_alias(line, candidates)
        if not alias or index + 2 >= len(lines):
            continue
        value_match = VALUE_ONLY_RE.match(lines[index + 1])
        if not value_match:
            continue

        unit = lines[index + 2].strip(" ,;")
        ref_index = index + 3
        flag = ""
        if ref_index < len(lines) and FLAG_ONLY_RE.match(lines[ref_index]):
            flag = lines[ref_index]
            ref_index += 1
        ref_low = parse_numeric(lines[ref_index]) if ref_index < len(lines) else None
        ref_high = parse_numeric(lines[ref_index + 1]) if ref_index + 1 < len(lines) else None
        value_raw = f"{value_match.group(1) or ''}{value_match.group(2)}".strip()
        raw_end = min(ref_index + 2, len(lines))
        records.append(
            LabRecord(
                date=current_date,
                source_file=source_file,
                doc_type=doc_type,
                test_name=alias,
                test_key=normalize_test_key(alias, aliases),
                value_raw=value_raw,
                value_numeric=parse_numeric(value_match.group(2)),
                comparator=value_match.group(1) or "=",
                unit=unit,
                ref_low=ref_low,
                ref_high=ref_high,
                flag=flag,
                raw_line=" | ".join(lines[index:raw_end]),
                confidence=min(1.0, confidence + 0.08),
                note="Parsed from vertical table block",
            )
        )
        consumed.update(range(index, raw_end))

    return records, consumed


def _find_alias(line: str, aliases: dict[str, list[str]]) -> str:
    folded = line.casefold()
    for candidate in _alias_candidates(aliases):
        if re.search(r"(?<!\w)" + re.escape(candidate.casefold()) + r"(?!\w)", folded):
            return candidate
    return ""


def _alias_candidates(aliases: dict[str, list[str]]) -> list[str]:
    candidates: list[str] = []
    for key, values in aliases.items():
        candidates.append(key)
        candidates.extend(values)
    return sorted(set(candidates), key=len, reverse=True)


def _exact_alias(line: str, candidates: list[str]) -> str:
    folded = line.strip().casefold()
    for candidate in candidates:
        if folded == candidate.casefold():
            return candidate
    return ""


def _looks_like_non_result_context(context: str, between: str, unit: str) -> bool:
    if any(word in context for word in BLOCKED_CONTEXT):
        return True
    if any(word in between for word in BLOCKED_CONTEXT):
        return True
    return unit.casefold() in {"ug", "µg", "mg", "tabl", "tabletta"}


def _unit_after_value(text: str) -> str:
    match = re.match(r"\s*\(([^)]{1,20})\)", text)
    if not match:
        return ""
    unit = match.group(1).strip()
    if re.search(r"[A-Za-zµμ?/]", unit):
        return unit
    return ""


def _find_flag(line: str) -> str:
    folded = line.casefold()
    for word in FLAG_WORDS:
        if re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", folded):
            return word
    return ""
