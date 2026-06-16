from __future__ import annotations

from src.parse_common import parse_lab_lines


def parse(text: str, source_file: str, aliases: dict[str, list[str]]):
    return parse_lab_lines(text, source_file, "old_table_lab", aliases, confidence=0.78)
