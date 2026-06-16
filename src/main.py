from __future__ import annotations

from pathlib import Path
import re

import pandas as pd

from src.detect_doc_type import detect_doc_type
from src.extract_text import extract_all_texts
from src.make_anonymized_exports import make_anonymized_exports
from src.make_plot import make_interactive_plot
from src.make_ml_dataset import make_model_training_dataset
from src.make_validation_ui import make_validation_ui
from src.normalize_labs import load_aliases, normalize_records
from src.parse_medications import MEDICATION_FIELDS, parse_medications
from src.parse_ambulatory_text import parse as parse_ambulatory
from src.parse_modern_lab import parse as parse_modern
from src.parse_old_table_lab import parse as parse_old_table
from src.utils import RECORD_FIELDS, LabRecord, ensure_dirs


PARSERS = {
    "modern_lab": parse_modern,
    "old_table_lab": parse_old_table,
    "ambulatory_text": parse_ambulatory,
}


def main() -> None:
    ensure_dirs()
    input_dir = Path("input/pdf")
    validated_dir = Path("input/validated")
    output_dir = Path("output")
    aliases = load_aliases(Path("config/test_aliases.yml"))

    texts, extraction_errors = extract_all_texts(input_dir, output_dir / "text")
    records: list[LabRecord] = []
    medication_records = []
    review: list[dict[str, str]] = list(extraction_errors)

    if not texts:
        review.append(
            {
                "source_file": "",
                "doc_type": "",
                "raw_line": "",
                "note": "No PDF files found in input/pdf or all PDF files failed extraction",
            }
        )

    for pdf_path, text in texts.items():
        doc_type = detect_doc_type(text)
        medication_records.extend(parse_medications(text, pdf_path.name, doc_type))
        parser = PARSERS.get(doc_type)
        if not parser:
            review.extend(_unknown_review_rows(pdf_path.name, doc_type, text, aliases))
            continue
        parsed, parser_review = parser(text, pdf_path.name, aliases)
        records.extend(parsed)
        review.extend(parser_review)

    raw_df = pd.DataFrame([record.to_dict() for record in records], columns=RECORD_FIELDS)
    raw_df.to_csv(output_dir / "labs_raw.csv", index=False)

    clean_df = pd.DataFrame(normalize_records(records, aliases), columns=RECORD_FIELDS)
    clean_df.to_csv(output_dir / "labs_clean.csv", index=False)

    review_df = pd.DataFrame(review, columns=["source_file", "doc_type", "raw_line", "note"])
    review_df.to_csv(output_dir / "review.csv", index=False)

    medication_df = pd.DataFrame([record.to_dict() for record in medication_records], columns=MEDICATION_FIELDS)
    medication_df.to_csv(output_dir / "medications.csv", index=False)

    make_validation_ui(
        output_dir / "labs_clean.csv",
        output_dir / "medications.csv",
        output_dir / "review.csv",
        output_dir / "validation_ui.html",
    )

    make_model_training_dataset(
        output_dir / "labs_clean.csv",
        output_dir / "medications.csv",
        output_dir / "model_training_dataset_draft.csv",
    )
    make_model_training_dataset(
        validated_dir / "validated_labs.csv",
        validated_dir / "validated_medications.csv",
        output_dir / "model_training_dataset.csv",
        require_validated=True,
    )
    make_anonymized_exports(
        output_dir / "model_training_dataset.csv",
        validated_dir / "validated_labs.csv",
        validated_dir / "validated_medications.csv",
        output_dir,
    )

    make_interactive_plot(
        output_dir / "labs_clean.csv",
        output_dir / "labs_interactive.html",
        output_dir / "medications.csv",
    )

    print(f"Processed PDFs: {len(texts)}")
    print(f"Extracted lab records: {len(records)}")
    print(f"Medication rows: {len(medication_records)}")
    print(f"Review rows: {len(review)}")
    print(
        "Wrote output/labs_clean.csv, output/validation_ui.html, "
        "output/model_training_dataset.csv and output/labs_interactive.html"
    )


def _unknown_review_rows(source_file: str, doc_type: str, text: str, aliases: dict[str, list[str]]) -> list[dict[str, str]]:
    terms = sorted(
        {key for key in aliases} | {value for values in aliases.values() for value in values},
        key=len,
        reverse=True,
    )
    alias_re = re.compile("|".join(r"(?<!\w)" + re.escape(term) + r"(?!\w)" for term in terms), flags=re.IGNORECASE)

    rows: list[dict[str, str]] = []
    for line in text.splitlines():
        clean = " ".join(line.split())
        if clean and alias_re.search(clean):
            rows.append(
                {
                    "source_file": source_file,
                    "doc_type": doc_type,
                    "raw_line": clean,
                    "note": "Unknown document type; line contains a known lab alias",
                }
            )
    if not rows:
        rows.append(
            {
                "source_file": source_file,
                "doc_type": doc_type,
                "raw_line": "",
                "note": "Unknown document type and no known lab aliases found",
            }
        )
    return rows


if __name__ == "__main__":
    main()
