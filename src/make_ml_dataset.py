from __future__ import annotations

from pathlib import Path

import pandas as pd


VALID_STATUSES = {"valid", "corrected"}


def make_model_training_dataset(
    labs_csv: Path,
    medications_csv: Path,
    output_csv: Path,
    require_validated: bool = False,
) -> None:
    if not labs_csv.exists() or labs_csv.stat().st_size == 0:
        pd.DataFrame().to_csv(output_csv, index=False)
        return

    labs = pd.read_csv(labs_csv)
    if require_validated:
        labs = _validated_rows(labs)
    if labs.empty or "value_numeric" not in labs:
        pd.DataFrame().to_csv(output_csv, index=False)
        return

    labs["date"] = pd.to_datetime(labs["date"], errors="coerce")
    labs["value_numeric"] = pd.to_numeric(labs["value_numeric"], errors="coerce")
    labs = labs.dropna(subset=["date", "test_key", "value_numeric"])
    if labs.empty:
        pd.DataFrame().to_csv(output_csv, index=False)
        return

    daily = (
        labs.groupby(["date", "test_key"], dropna=False)["value_numeric"]
        .mean()
        .reset_index()
        .pivot(index="date", columns="test_key", values="value_numeric")
        .sort_index()
    )
    daily.columns = [f"lab_{column}" for column in daily.columns]
    dataset = daily.reset_index()
    dataset["season"] = dataset["date"].apply(_season_label)

    meds = _load_medications(medications_csv, require_validated=require_validated)
    if not meds.empty:
        dataset = pd.merge_asof(
            dataset.sort_values("date"),
            meds[["date", "avg_daily_dose", "dose_values", "dose_schedule"]].sort_values("date"),
            on="date",
            direction="backward",
        )
        dataset = dataset.rename(
            columns={
                "avg_daily_dose": "thyroid_med_avg_daily_dose",
                "dose_values": "thyroid_med_dose_values",
                "dose_schedule": "thyroid_med_dose_schedule",
            }
        )
    else:
        dataset["thyroid_med_avg_daily_dose"] = pd.NA
        dataset["thyroid_med_dose_values"] = ""
        dataset["thyroid_med_dose_schedule"] = ""

    if "lab_TSH" in dataset:
        tsh_rows = dataset[["date", "lab_TSH"]].dropna().rename(columns={"date": "next_tsh_date", "lab_TSH": "next_tsh"})
        dataset = pd.merge_asof(
            dataset.sort_values("date"),
            tsh_rows.sort_values("next_tsh_date"),
            left_on="date",
            right_on="next_tsh_date",
            direction="forward",
            allow_exact_matches=False,
        )
        dataset["days_until_next_tsh"] = (dataset["next_tsh_date"] - dataset["date"]).dt.days

    dataset["date"] = dataset["date"].dt.date.astype(str)
    if "next_tsh_date" in dataset:
        dataset["next_tsh_date"] = dataset["next_tsh_date"].dt.date.astype("string")
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    dataset.to_csv(output_csv, index=False)


def _validated_rows(df: pd.DataFrame) -> pd.DataFrame:
    if "validation_status" not in df:
        return df.iloc[0:0].copy()
    status = df["validation_status"].fillna("").astype(str).str.casefold()
    return df[status.isin(VALID_STATUSES)].copy()


def _load_medications(medications_csv: Path, require_validated: bool = False) -> pd.DataFrame:
    if not medications_csv.exists() or medications_csv.stat().st_size == 0:
        return pd.DataFrame()
    meds = pd.read_csv(medications_csv)
    if require_validated:
        meds = _validated_rows(meds)
    if meds.empty or "avg_daily_dose" not in meds:
        return pd.DataFrame()
    meds["date"] = pd.to_datetime(meds["date"], errors="coerce")
    meds["avg_daily_dose"] = pd.to_numeric(meds["avg_daily_dose"], errors="coerce")
    meds = meds.dropna(subset=["date", "avg_daily_dose"]).copy()
    if meds.empty:
        return meds
    return (
        meds.sort_values(["date", "source_file"])
        .groupby(["date", "avg_daily_dose", "dose_values"], dropna=False, sort=False)
        .first()
        .reset_index()
        .sort_values("date")
    )


def _season_label(date_value: object) -> str:
    date = pd.to_datetime(date_value, errors="coerce")
    if pd.isna(date):
        return ""
    month = int(date.month)
    if month in (12, 1, 2):
        return "winter"
    if month in (3, 4, 5):
        return "spring"
    if month in (6, 7, 8):
        return "summer"
    return "autumn"
