# LabFlow Project Context

This file is the handoff note for future Codex sessions. Read it first when continuing work on this repository.

## Current Goal

LabFlow is a fully local, Podman-based Python pipeline for processing personal medical lab PDFs. It extracts text, parses lab values and thyroid medication doses, creates normalized CSV outputs, generates interactive HTML dashboards, and prepares validated/anonymized datasets for future model experiments.

The user wants the project to stay privacy-preserving. Personal PDFs and generated outputs must not be committed or uploaded.

## Repository State

Recent commits:

- `32c3e7b Add validation UI and anonymized model export workflow`
- `b02d030 todo to readem`
- `0cdb2ae Expand lab panels and add model dataset export`
- `c71bbc9 Add full lab dashboard and medication timeline`
- `133a44c Improve lab parsing and unit normalization`
- `73c1ca8 Initial LabFlow pipeline`

Important tracked files:

- `run.sh`: builds/runs the local Podman pipeline.
- `src/main.py`: pipeline entry point.
- `src/make_plot.py`: interactive Plotly dashboard.
- `src/make_validation_ui.py`: local browser-based validation UI.
- `src/make_ml_dataset.py`: model-training dataset generation.
- `src/make_anonymized_exports.py`: anonymized export generation.
- `src/parse_medications.py`: ambulatory text thyroid medication extraction.
- `config/test_aliases.yml`: lab alias normalization.
- `config/test_groups.yml`: dashboard group tabs.
- `README.md`: user-facing workflow documentation.

Ignored/private paths:

- `input/pdf/*`: source PDFs, private.
- `input/validated/*`: manually validated health CSVs, private.
- `output/*`: generated text/CSV/HTML outputs, private.

## Current Outputs From Last Run

Last successful `./run.sh` processed:

- 78 PDFs
- 394 extracted lab records
- 60 medication rows
- 378 review rows

Generated outputs include:

- `output/labs_interactive.html`: main interactive dashboard.
- `output/validation_ui.html`: local validation/editing UI.
- `output/labs_clean.csv`: normalized parser output.
- `output/medications.csv`: parsed medication rows.
- `output/review.csv`: uncertain/unparsed rows.
- `output/model_training_dataset_draft.csv`: parser-derived model preview.
- `output/model_training_dataset.csv`: validated-only model dataset; currently empty until validated CSVs exist.
- `output/anonymized_model_training_dataset.csv`: anonymized model export; currently empty until validated data exists.

## Validation Workflow

The user should:

1. Put PDFs in `input/pdf/`.
2. Run `./run.sh`.
3. Open `output/validation_ui.html` in a browser.
4. Validate/edit rows in the `Laborok` and `Gyógyszerek` tabs.
5. Use statuses:
   - `nincs átnézve`: default, excluded from model data.
   - `valid`: parser output is correct.
   - `javított`: row was useful but manually corrected.
   - `elutasított`: wrong, duplicate, irrelevant, or unreliable.
6. Export:
   - `validated_labs.csv`
   - `validated_medications.csv`
7. Place those files in `input/validated/`.
8. Run `./run.sh` again.

Only `valid` and `javított` rows are used for `output/model_training_dataset.csv`.

The validation UI supports:

- direct cell editing,
- automatic `javított` status when editable lab/medication fields are changed,
- filtering by status,
- search,
- clickable column-header sorting, including chronological sorting by `date`,
- dark mode,
- CSV export.

## Privacy / Anonymization

For GitHub:

- Do not commit PDFs, validated data, or output files.
- `.gitignore` already excludes private input/output directories.

For Colab or external model experiments:

- Prefer `output/anonymized_model_training_dataset.csv`.
- Do not upload `labs_clean.csv`, `medications.csv`, `review.csv`, `validation_ui.html`, or PDFs.
- The anonymized model export removes direct identifiers such as source file names and raw text lines.
- Absolute dates are converted to relative day indexes like `date_day_index`.

## Important Domain Decisions

- The app is not medical advice and must not become a medication recommendation tool.
- Future ML should start as exploratory trend analysis, not therapy guidance.
- Safer first targets:
  - estimate next TSH trend,
  - compare against naive baseline: next TSH = previous TSH,
  - inspect effect timing after medication-dose changes,
  - show uncertainty rather than confident advice.
- Avoid training from parser-only data. Use manually validated data.
- Use time-aware validation, not random train/test split.

## Known Data Notes

- Current extracted lab counts are strongest for TSH, FT4, FT3, then some CBC, liver, kidney/electrolyte, glucose, iron/transferrin/lipid values.
- Same lab value on different dates should remain separate; deduplication includes date.
- Medication parser supports alternating doses such as `150/150/175`.
- One specific extracted ambulatory text showed `150-137-137 ug`, not `150/150/175`; do not invent 175 unless the source text supports it.
- `review.csv` is large by design because the parser is intentionally cautious.

## Good Next Steps

1. Use `output/validation_ui.html` to validate a small first batch.
2. Re-run `./run.sh` after placing validated CSVs into `input/validated/`.
3. Check that `output/model_training_dataset.csv` and `output/anonymized_model_training_dataset.csv` are populated.
4. Add a small data-quality dashboard for validated data:
   - number of validated rows,
   - missing dates/units/reference ranges,
   - TSH interval distribution,
   - medication coverage over time.
5. Add a baseline modeling notebook or script only after enough validated data exists.

## Verification Commands

Useful checks:

```bash
python -m py_compile src/*.py
./run.sh
node --check /tmp/labflow_validation.js
git status --short --ignored
```

For the JS check, first extract the script from generated HTML:

```bash
python -c "from pathlib import Path; text=Path('output/validation_ui.html').read_text(encoding='utf-8'); start=text.index('<script>')+len('<script>'); end=text.index('</script>', start); Path('/tmp/labflow_validation.js').write_text(text[start:end], encoding='utf-8')"
node --check /tmp/labflow_validation.js
```

## How To Resume

At the start of a future session, ask Codex:

```text
LabFlow projektben folytassuk. Olvasd el a PROJECT_CONTEXT.md-t, README.md-t, nézd meg a git statuszt és a legutóbbi commitokat.
```

