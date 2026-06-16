from __future__ import annotations

from pathlib import Path

import pandas as pd
from pandas.errors import EmptyDataError


DIRECT_IDENTIFIERS = {
    "source_file",
    "raw_line",
    "doc_type",
    "row_id",
    "validation_note",
    "note",
}


def make_anonymized_exports(
    model_dataset_csv: Path,
    validated_labs_csv: Path,
    validated_medications_csv: Path,
    output_dir: Path,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    _anonymize_model_dataset(model_dataset_csv, output_dir / "anonymized_model_training_dataset.csv")
    _anonymize_dated_table(validated_labs_csv, output_dir / "anonymized_validated_labs.csv")
    _anonymize_dated_table(validated_medications_csv, output_dir / "anonymized_validated_medications.csv")


def _anonymize_model_dataset(input_csv: Path, output_csv: Path) -> None:
    df = _read_csv_or_empty(input_csv)
    if df.empty:
        df.to_csv(output_csv, index=False)
        return

    df = _add_relative_date_columns(df, ["date", "next_tsh_date"])
    df = _drop_identifier_columns(df)
    df.to_csv(output_csv, index=False)


def _anonymize_dated_table(input_csv: Path, output_csv: Path) -> None:
    df = _read_csv_or_empty(input_csv)
    if df.empty:
        df.to_csv(output_csv, index=False)
        return

    if "validation_status" in df:
        status = df["validation_status"].fillna("").astype(str).str.casefold()
        df = df[status.isin({"valid", "corrected"})].copy()

    df = _add_relative_date_columns(df, ["date"])
    df = _drop_identifier_columns(df)
    df.to_csv(output_csv, index=False)


def _add_relative_date_columns(df: pd.DataFrame, date_columns: list[str]) -> pd.DataFrame:
    result = df.copy()
    parsed_dates = [
        pd.to_datetime(result[column], errors="coerce")
        for column in date_columns
        if column in result
    ]
    valid_dates = [series.dropna() for series in parsed_dates if not series.dropna().empty]
    if not valid_dates:
        return result.drop(columns=[column for column in date_columns if column in result], errors="ignore")

    first_date = min(series.min() for series in valid_dates)
    for column in date_columns:
        if column not in result:
            continue
        parsed = pd.to_datetime(result[column], errors="coerce")
        result[f"{column}_day_index"] = (parsed - first_date).dt.days.astype("Int64")
    return result.drop(columns=[column for column in date_columns if column in result], errors="ignore")


def _drop_identifier_columns(df: pd.DataFrame) -> pd.DataFrame:
    return df.drop(columns=[column for column in DIRECT_IDENTIFIERS if column in df], errors="ignore")


def _read_csv_or_empty(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except EmptyDataError:
        return pd.DataFrame()
