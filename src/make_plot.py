from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go


def make_interactive_plot(clean_csv: Path, html_path: Path) -> None:
    html_path.parent.mkdir(parents=True, exist_ok=True)
    if not clean_csv.exists() or clean_csv.stat().st_size == 0:
        html_path.write_text(_empty_html("Nincs megjeleníthető laborérték."), encoding="utf-8")
        return

    df = pd.read_csv(clean_csv)
    if df.empty or "value_numeric" not in df or df["value_numeric"].dropna().empty:
        html_path.write_text(_empty_html("Nincs numerikus laborérték a grafikonhoz."), encoding="utf-8")
        return

    df = df.dropna(subset=["value_numeric"]).copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"])
    if df.empty:
        html_path.write_text(_empty_html("Nincs dátummal rendelkező numerikus laborérték."), encoding="utf-8")
        return

    fig = go.Figure()
    trace_groups: list[str] = []

    for (test_key, unit), group in df.sort_values("date").groupby(["test_key", "unit"], dropna=False):
        unit_label = "" if pd.isna(unit) else str(unit)
        name = f"{test_key} ({unit_label})" if unit_label else str(test_key)
        trace_groups.append(str(test_key))
        custom = group.apply(_hover_row, axis=1)
        fig.add_trace(
            go.Scatter(
                x=group["date"],
                y=group["value_numeric"],
                mode="lines+markers",
                name=name,
                customdata=custom,
                hovertemplate="%{customdata}<extra></extra>",
                visible=False,
            )
        )

    keys = sorted(set(trace_groups))
    for index, group_name in enumerate(trace_groups):
        if group_name == keys[0]:
            fig.data[index].visible = True

    buttons = []
    for key in keys:
        visible = [group_name == key for group_name in trace_groups]
        buttons.append(
            {
                "label": key,
                "method": "update",
                "args": [{"visible": visible}, {"title": f"{key} idősor"}],
            }
        )

    fig.update_layout(
        title=f"{keys[0]} idősor" if keys else "Laborértékek",
        xaxis_title="Dátum",
        yaxis_title="Érték",
        hovermode="closest",
        template="plotly_white",
        updatemenus=[
            {
                "buttons": buttons,
                "direction": "down",
                "showactive": True,
                "x": 1.0,
                "xanchor": "right",
                "y": 1.16,
                "yanchor": "top",
            }
        ],
    )
    fig.write_html(html_path, include_plotlyjs=True, full_html=True)


def _hover_row(row: pd.Series) -> str:
    ref = ""
    if pd.notna(row.get("ref_low")) or pd.notna(row.get("ref_high")):
        low = "" if pd.isna(row.get("ref_low")) else row.get("ref_low")
        high = "" if pd.isna(row.get("ref_high")) else row.get("ref_high")
        ref = f"<br>Referencia: {low} - {high}"
    unit = "" if pd.isna(row.get("unit")) else row.get("unit")
    return (
        f"Dátum: {row.get('date').date()}<br>"
        f"Vizsgálat: {row.get('test_name')}<br>"
        f"Érték: {row.get('value_raw')} {unit}"
        f"{ref}<br>Forrás: {row.get('source_file')}"
    )


def _empty_html(message: str) -> str:
    return f"<!doctype html><html><meta charset='utf-8'><title>LabFlow</title><body><h1>{message}</h1></body></html>"
