from __future__ import annotations

from pathlib import Path

import fitz


def extract_pdf_text(pdf_path: Path) -> str:
    parts: list[str] = []
    with fitz.open(pdf_path) as doc:
        for page_number, page in enumerate(doc, start=1):
            text = page.get_text("text")
            parts.append(f"\n--- page {page_number} ---\n{text}")
    return "\n".join(parts).strip()


def extract_all_texts(input_dir: Path, output_text_dir: Path) -> tuple[dict[Path, str], list[dict[str, str]]]:
    output_text_dir.mkdir(parents=True, exist_ok=True)
    texts: dict[Path, str] = {}
    errors: list[dict[str, str]] = []

    for pdf_path in sorted(input_dir.glob("*.pdf")):
        try:
            text = extract_pdf_text(pdf_path)
            texts[pdf_path] = text
            (output_text_dir / f"{pdf_path.stem}.txt").write_text(text, encoding="utf-8")
        except Exception as exc:  # Keep the full batch running; the file lands in review.csv.
            errors.append(
                {
                    "source_file": pdf_path.name,
                    "raw_line": "",
                    "note": f"PDF text extraction failed: {exc}",
                }
            )

    return texts, errors
