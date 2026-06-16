from __future__ import annotations


def detect_doc_type(text: str) -> str:
    folded = text.casefold()

    modern_hits = ["loinc", "validált", "laboratóriumi lelet"]
    old_table_hits = ["megnevezés", "érték", "m.e.", "referencia"]
    ambulatory_hits = ["ambuláns lap", "labor leletek", "tsh", "ft4"]

    if any(token in folded for token in modern_hits):
        return "modern_lab"
    if sum(token in folded for token in old_table_hits) >= 2:
        return "old_table_lab"
    if any(token in folded for token in ambulatory_hits):
        return "ambulatory_text"
    return "unknown"
