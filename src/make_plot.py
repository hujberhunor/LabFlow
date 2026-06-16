from __future__ import annotations

from html import escape
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


THYROID_KEYS = ["TSH", "FT4", "FT3"]


def make_interactive_plot(clean_csv: Path, html_path: Path, medications_csv: Path | None = None) -> None:
    html_path.parent.mkdir(parents=True, exist_ok=True)
    if not clean_csv.exists() or clean_csv.stat().st_size == 0:
        html_path.write_text(_empty_html("Nincs megjeleníthető laborérték."), encoding="utf-8")
        return

    raw_df = pd.read_csv(clean_csv)
    if raw_df.empty or "value_numeric" not in raw_df or raw_df["value_numeric"].dropna().empty:
        html_path.write_text(_empty_html("Nincs numerikus laborérték a grafikonhoz."), encoding="utf-8")
        return

    df = _prepare_plot_df(raw_df)
    if df.empty:
        html_path.write_text(_empty_html("Nincs dátummal rendelkező numerikus laborérték."), encoding="utf-8")
        return

    medication_df = _prepare_medication_df(medications_csv)
    single_fig = _single_lab_figure(df)
    all_labs_fig = _all_labs_panel_figure(df)
    thyroid_fig = _thyroid_panel_figure(df, medication_df)
    quality_html = _quality_panel(raw_df, df, medication_df)
    html_path.write_text(_page_html(single_fig, all_labs_fig, thyroid_fig, quality_html), encoding="utf-8")


def _prepare_plot_df(df: pd.DataFrame) -> pd.DataFrame:
    plot_df = df.dropna(subset=["value_numeric"]).copy()
    plot_df["date"] = pd.to_datetime(plot_df["date"], errors="coerce")
    plot_df = plot_df.dropna(subset=["date"])
    if plot_df.empty:
        return plot_df

    for column in ["unit", "flag", "note", "source_file", "raw_line", "test_name", "test_key"]:
        if column in plot_df:
            plot_df[column] = plot_df[column].fillna("").astype(str)

    plot_df["value_numeric"] = pd.to_numeric(plot_df["value_numeric"], errors="coerce")
    plot_df = plot_df.dropna(subset=["value_numeric"])
    plot_df["_ref_low_key"] = plot_df["ref_low"].fillna("")
    plot_df["_ref_high_key"] = plot_df["ref_high"].fillna("")

    group_columns = ["date", "test_key", "value_numeric", "unit", "_ref_low_key", "_ref_high_key"]
    grouped = plot_df.sort_values(["date", "source_file"]).groupby(group_columns, dropna=False, sort=False)
    rows: list[dict[str, object]] = []
    for _, group in grouped:
        first = group.iloc[0].copy()
        first["source_file"] = "; ".join(sorted(set(group["source_file"])))
        first["source_count"] = len(set(group["source_file"]))
        first["duplicate_rows"] = len(group)
        first["test_name"] = _first_nonempty(group["test_name"])
        first["raw_line"] = _first_nonempty(group["raw_line"])
        first["flag"] = _first_nonempty(group["flag"])
        first["note"] = _combine_notes(group["note"])
        rows.append(first.to_dict())

    deduped = pd.DataFrame(rows)
    deduped = deduped.drop(columns=["_ref_low_key", "_ref_high_key"], errors="ignore")
    return deduped.sort_values(["test_key", "date", "value_numeric"])


def _prepare_medication_df(medications_csv: Path | None) -> pd.DataFrame:
    if medications_csv is None or not medications_csv.exists() or medications_csv.stat().st_size == 0:
        return pd.DataFrame()
    med_df = pd.read_csv(medications_csv)
    if med_df.empty or "avg_daily_dose" not in med_df:
        return pd.DataFrame()
    med_df["date"] = pd.to_datetime(med_df["date"], errors="coerce")
    med_df["avg_daily_dose"] = pd.to_numeric(med_df["avg_daily_dose"], errors="coerce")
    med_df = med_df.dropna(subset=["date", "avg_daily_dose"]).copy()
    if med_df.empty:
        return med_df
    for column in ["source_file", "medication", "dose_schedule", "dose_values", "unit", "raw_line"]:
        if column in med_df:
            med_df[column] = med_df[column].fillna("").astype(str)
    group_columns = ["date", "avg_daily_dose", "dose_values"]
    rows: list[dict[str, object]] = []
    for _, group in med_df.sort_values(["date", "source_file"]).groupby(group_columns, dropna=False, sort=False):
        first = group.iloc[0].copy()
        first["source_file"] = "; ".join(sorted(set(group["source_file"])))
        first["source_count"] = len(set(group["source_file"]))
        first["raw_line"] = _first_nonempty(group["raw_line"])
        rows.append(first.to_dict())
    return pd.DataFrame(rows).sort_values("date")


def _single_lab_figure(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    trace_groups: list[str] = []

    for (test_key, unit), group in df.sort_values("date").groupby(["test_key", "unit"], dropna=False):
        unit_label = "" if pd.isna(unit) else str(unit)
        name = f"{test_key} ({unit_label})" if unit_label else str(test_key)
        trace_groups.append(str(test_key))
        fig.add_trace(
            go.Scatter(
                x=group["date"],
                y=group["value_numeric"],
                mode="lines+markers",
                name=name,
                customdata=group.apply(_hover_row, axis=1),
                hovertemplate="%{customdata}<extra></extra>",
                visible=False,
            )
        )
        ref_traces = _reference_traces(group, str(test_key))
        for ref_trace in ref_traces:
            ref_trace.visible = False
            fig.add_trace(ref_trace)
            trace_groups.append(str(test_key))

    keys = sorted(set(trace_groups))
    if keys:
        for index, group_name in enumerate(trace_groups):
            fig.data[index].visible = group_name == keys[0]

    buttons = [
        {
            "label": key,
            "method": "update",
            "args": [{"visible": [group_name == key for group_name in trace_groups]}, {"title": f"{key} idősor"}],
        }
        for key in keys
    ]

    fig.update_layout(
        title=f"{keys[0]} idősor" if keys else "Laborértékek",
        xaxis_title="Dátum",
        yaxis_title="Érték",
        hovermode="closest",
        template="plotly_white",
        margin={"l": 60, "r": 28, "t": 80, "b": 56},
        updatemenus=[
            {
                "buttons": buttons,
                "direction": "down",
                "showactive": True,
                "x": 1.0,
                "xanchor": "right",
                "y": 1.18,
                "yanchor": "top",
            }
        ],
    )
    return fig


def _all_labs_panel_figure(df: pd.DataFrame) -> go.Figure:
    keys = sorted(key for key in set(df["test_key"]) if key)
    if not keys:
        fig = go.Figure()
        fig.update_layout(title="Nincs megjeleníthető laboradat", template="plotly_white")
        return fig

    fig = make_subplots(
        rows=len(keys),
        cols=1,
        shared_xaxes=True,
        vertical_spacing=min(0.03, 0.5 / max(len(keys), 1)),
        subplot_titles=keys,
    )
    for row_index, key in enumerate(keys, start=1):
        key_df = df[df["test_key"] == key].sort_values("date")
        for unit, group in key_df.groupby("unit", dropna=False):
            unit_label = "" if pd.isna(unit) else str(unit)
            name = f"{key} ({unit_label})" if unit_label else key
            fig.add_trace(
                go.Scatter(
                    x=group["date"],
                    y=group["value_numeric"],
                    mode="lines+markers",
                    name=name,
                    customdata=group.apply(_hover_row, axis=1),
                    hovertemplate="%{customdata}<extra></extra>",
                    showlegend=row_index == 1,
                ),
                row=row_index,
                col=1,
            )
        _add_reference_lines(fig, key_df, row_index)
        fig.update_yaxes(title_text=_axis_title(key_df), row=row_index, col=1)

    fig.update_layout(
        title="Összes labor idősor",
        template="plotly_white",
        hovermode="x unified",
        height=max(520, 220 * len(keys)),
        margin={"l": 70, "r": 28, "t": 80, "b": 56},
    )
    fig.update_xaxes(title_text="Dátum", row=len(keys), col=1)
    return fig


def _thyroid_panel_figure(df: pd.DataFrame, medication_df: pd.DataFrame) -> go.Figure:
    thyroid_df = df[df["test_key"].isin(THYROID_KEYS)].copy()
    available_keys = [key for key in THYROID_KEYS if key in set(thyroid_df["test_key"])]
    medication_available = not medication_df.empty
    panel_titles = available_keys + (["Gyógyszeradag"] if medication_available else [])
    if not panel_titles:
        fig = go.Figure()
        fig.update_layout(title="Nincs pajzsmirigyhez kapcsolódó numerikus adat", template="plotly_white")
        return fig

    fig = make_subplots(
        rows=len(panel_titles),
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.08,
        subplot_titles=panel_titles,
    )

    for row_index, key in enumerate(available_keys, start=1):
        key_df = thyroid_df[thyroid_df["test_key"] == key].sort_values("date")
        for unit, group in key_df.groupby("unit", dropna=False):
            unit_label = "" if pd.isna(unit) else str(unit)
            name = f"{key} ({unit_label})" if unit_label else key
            fig.add_trace(
                go.Scatter(
                    x=group["date"],
                    y=group["value_numeric"],
                    mode="lines+markers",
                    name=name,
                    customdata=group.apply(_hover_row, axis=1),
                    hovertemplate="%{customdata}<extra></extra>",
                ),
                row=row_index,
                col=1,
            )
        _add_reference_lines(fig, key_df, row_index)
        fig.update_yaxes(title_text=_axis_title(key_df), row=row_index, col=1)

    if medication_available:
        medication_row = len(panel_titles)
        fig.add_trace(
            go.Scatter(
                x=medication_df["date"],
                y=medication_df["avg_daily_dose"],
                mode="lines+markers",
                line={"shape": "hv", "dash": "dash", "color": "#0f766e"},
                marker={"symbol": "diamond", "size": 8},
                name="Pajzsmirigy gyógyszer átlagos napi dózis",
                customdata=medication_df.apply(_medication_hover_row, axis=1),
                hovertemplate="%{customdata}<extra></extra>",
            ),
            row=medication_row,
            col=1,
        )
        fig.update_yaxes(title_text="µg/nap", row=medication_row, col=1)

    layout_args = {}
    if available_keys and available_keys[0] == "TSH":
        layout_args["updatemenus"] = [
            {
                "type": "buttons",
                "direction": "right",
                "x": 1.0,
                "xanchor": "right",
                "y": 1.12,
                "yanchor": "top",
                "buttons": [
                    {
                        "label": "TSH lineáris",
                        "method": "relayout",
                        "args": [{"yaxis.type": "linear"}],
                    },
                    {
                        "label": "TSH log",
                        "method": "relayout",
                        "args": [{"yaxis.type": "log"}],
                    },
                ],
            }
        ]

    fig.update_layout(
        title="Pajzsmirigy panel",
        template="plotly_white",
        hovermode="x unified",
        height=max(420, 260 * len(panel_titles)),
        margin={"l": 70, "r": 28, "t": 80, "b": 56},
        **layout_args,
    )
    fig.update_xaxes(title_text="Dátum", row=len(panel_titles), col=1)
    return fig


def _add_reference_lines(fig: go.Figure, key_df: pd.DataFrame, row_index: int) -> None:
    ref_df = key_df.dropna(subset=["ref_low", "ref_high"]).sort_values("date")
    if ref_df.empty:
        return
    fig.add_trace(
        go.Scatter(
            x=ref_df["date"],
            y=ref_df["ref_low"],
            mode="lines",
            line={"dash": "dot", "width": 1, "color": "rgba(80, 120, 160, 0.55)"},
            name=f"{ref_df.iloc[0]['test_key']} ref alsó",
            hovertemplate="Referencia alsó: %{y}<extra></extra>",
            showlegend=False,
        ),
        row=row_index,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=ref_df["date"],
            y=ref_df["ref_high"],
            mode="lines",
            line={"dash": "dot", "width": 1, "color": "rgba(80, 120, 160, 0.55)"},
            name=f"{ref_df.iloc[0]['test_key']} ref felső",
            hovertemplate="Referencia felső: %{y}<extra></extra>",
            showlegend=False,
        ),
        row=row_index,
        col=1,
    )


def _quality_panel(raw_df: pd.DataFrame, plot_df: pd.DataFrame, medication_df: pd.DataFrame) -> str:
    raw_count = len(raw_df)
    plot_count = len(plot_df)
    duplicate_count = int(plot_df["duplicate_rows"].sum() - len(plot_df)) if "duplicate_rows" in plot_df else 0
    inferred_units = int(raw_df.get("note", pd.Series(dtype=str)).fillna("").str.contains("Unit inferred").sum())
    medication_count = len(medication_df)
    by_key = plot_df["test_key"].value_counts().head(12)
    by_type = raw_df["doc_type"].value_counts()

    return f"""
    <div class="quality-grid">
      {_metric("Nyers rekord", raw_count)}
      {_metric("Grafikon rekord", plot_count)}
      {_metric("Összevont duplikátum", duplicate_count)}
      {_metric("Következtetett unit", inferred_units)}
      {_metric("Gyógyszer pont", medication_count)}
    </div>
    <div class="quality-columns">
      <section>
        <h2>Leggyakoribb vizsgálatok</h2>
        {_series_table(by_key, "Vizsgálat", "Pont")}
      </section>
      <section>
        <h2>Dokumentumtípusok</h2>
        {_series_table(by_type, "Típus", "Rekord")}
      </section>
    </div>
    <p class="hint">A grafikon deduplikált nézetet használ: azonos dátum, vizsgálat, érték és unit esetén egy pont marad, a források hoverben összevonva látszanak.</p>
    """


def _metric(label: str, value: int) -> str:
    return f"<div class=\"metric\"><span>{escape(label)}</span><strong>{value}</strong></div>"


def _series_table(series: pd.Series, first_header: str, second_header: str) -> str:
    rows = "\n".join(
        f"<tr><td>{escape(str(index))}</td><td>{int(value)}</td></tr>" for index, value in series.items()
    )
    return f"<table><thead><tr><th>{escape(first_header)}</th><th>{escape(second_header)}</th></tr></thead><tbody>{rows}</tbody></table>"


def _axis_title(group: pd.DataFrame) -> str:
    units = sorted(unit for unit in set(group["unit"]) if unit)
    return units[0] if len(units) == 1 else "Érték"


def _reference_traces(group: pd.DataFrame, key: str) -> list[go.Scatter]:
    ref_df = group.dropna(subset=["ref_low", "ref_high"]).sort_values("date")
    if ref_df.empty:
        return []
    return [
        go.Scatter(
            x=ref_df["date"],
            y=ref_df["ref_low"],
            mode="lines",
            line={"dash": "dot", "width": 1, "color": "rgba(80, 120, 160, 0.55)"},
            name=f"{key} ref alsó",
            hovertemplate="Referencia alsó: %{y}<extra></extra>",
            showlegend=False,
        ),
        go.Scatter(
            x=ref_df["date"],
            y=ref_df["ref_high"],
            mode="lines",
            line={"dash": "dot", "width": 1, "color": "rgba(80, 120, 160, 0.55)"},
            name=f"{key} ref felső",
            hovertemplate="Referencia felső: %{y}<extra></extra>",
            showlegend=False,
        ),
    ]


def _hover_row(row: pd.Series) -> str:
    ref = ""
    if pd.notna(row.get("ref_low")) or pd.notna(row.get("ref_high")):
        low = "" if pd.isna(row.get("ref_low")) else row.get("ref_low")
        high = "" if pd.isna(row.get("ref_high")) else row.get("ref_high")
        ref = f"<br>Referencia: {low} - {high}"
    unit = "" if pd.isna(row.get("unit")) else row.get("unit")
    source_count = int(row.get("source_count", 1) or 1)
    source_label = "Forrás" if source_count == 1 else f"Források ({source_count})"
    return (
        f"Dátum: {row.get('date').date()}<br>"
        f"Vizsgálat: {row.get('test_name')}<br>"
        f"Érték: {row.get('value_raw')} {unit}"
        f"{ref}<br>{source_label}: {escape(str(row.get('source_file', '')))}"
    )


def _medication_hover_row(row: pd.Series) -> str:
    source_count = int(row.get("source_count", 1) or 1)
    source_label = "Forrás" if source_count == 1 else f"Források ({source_count})"
    return (
        f"Dátum: {row.get('date').date()}<br>"
        f"Gyógyszer: {escape(str(row.get('medication', '')))}<br>"
        f"Adag: {escape(str(row.get('dose_schedule', '')))}<br>"
        f"Átlag: {row.get('avg_daily_dose')} µg/nap<br>"
        f"{source_label}: {escape(str(row.get('source_file', '')))}"
    )


def _page_html(single_fig: go.Figure, all_labs_fig: go.Figure, thyroid_fig: go.Figure, quality_html: str) -> str:
    single_html = single_fig.to_html(include_plotlyjs=True, full_html=False, div_id="single-lab-plot")
    all_labs_html = all_labs_fig.to_html(include_plotlyjs=False, full_html=False, div_id="all-labs-plot")
    thyroid_html = thyroid_fig.to_html(include_plotlyjs=False, full_html=False, div_id="thyroid-panel-plot")
    return f"""<!doctype html>
<html lang="hu">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>LabFlow</title>
  <style>
    :root {{
      color-scheme: light;
      --bg: #f7f8fa;
      --panel: #ffffff;
      --line: #d9dee7;
      --text: #1f2937;
      --muted: #64748b;
      --accent: #0f766e;
      --accent-soft: #e6f4f1;
    }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--text);
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }}
    header {{
      padding: 18px 28px 10px;
      border-bottom: 1px solid var(--line);
      background: var(--panel);
    }}
    h1 {{
      margin: 0;
      font-size: 22px;
      font-weight: 700;
      letter-spacing: 0;
    }}
    .tabs {{
      display: flex;
      gap: 6px;
      padding: 12px 28px 0;
      background: var(--panel);
      border-bottom: 1px solid var(--line);
    }}
    .tab-button {{
      border: 1px solid transparent;
      border-bottom: none;
      background: transparent;
      color: var(--muted);
      padding: 10px 14px;
      font-size: 14px;
      font-weight: 650;
      cursor: pointer;
    }}
    .tab-button.active {{
      color: var(--accent);
      background: var(--accent-soft);
      border-color: var(--line);
    }}
    main {{
      padding: 22px 28px 32px;
    }}
    .tab-panel {{
      display: none;
      background: var(--panel);
      border: 1px solid var(--line);
      min-height: 560px;
    }}
    .tab-panel.active {{
      display: block;
    }}
    .quality {{
      padding: 22px;
    }}
    .quality-grid {{
      display: grid;
      grid-template-columns: repeat(4, minmax(140px, 1fr));
      gap: 12px;
      margin-bottom: 24px;
    }}
    .metric {{
      border: 1px solid var(--line);
      background: #fbfcfd;
      padding: 14px;
    }}
    .metric span {{
      display: block;
      color: var(--muted);
      font-size: 13px;
      margin-bottom: 8px;
    }}
    .metric strong {{
      font-size: 28px;
      line-height: 1;
    }}
    .quality-columns {{
      display: grid;
      grid-template-columns: repeat(2, minmax(220px, 1fr));
      gap: 24px;
    }}
    h2 {{
      font-size: 16px;
      margin: 0 0 10px;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 14px;
    }}
    th, td {{
      border-bottom: 1px solid var(--line);
      padding: 9px 6px;
      text-align: left;
    }}
    th {{
      color: var(--muted);
      font-weight: 650;
    }}
    .hint {{
      color: var(--muted);
      font-size: 14px;
      margin-top: 20px;
    }}
    @media (max-width: 760px) {{
      header, .tabs, main {{
        padding-left: 14px;
        padding-right: 14px;
      }}
      .tabs {{
        overflow-x: auto;
      }}
      .quality-grid, .quality-columns {{
        grid-template-columns: 1fr;
      }}
    }}
  </style>
</head>
<body>
  <header><h1>LabFlow</h1></header>
  <nav class="tabs" aria-label="Nézetek">
    <button class="tab-button active" data-tab="single">Egy laborérték</button>
    <button class="tab-button" data-tab="all">Összes labor</button>
    <button class="tab-button" data-tab="thyroid">Pajzsmirigy panel</button>
    <button class="tab-button" data-tab="quality">Adatminőség</button>
  </nav>
  <main>
    <section id="single" class="tab-panel active">{single_html}</section>
    <section id="all" class="tab-panel">{all_labs_html}</section>
    <section id="thyroid" class="tab-panel">{thyroid_html}</section>
    <section id="quality" class="tab-panel quality">{quality_html}</section>
  </main>
  <script>
    const buttons = document.querySelectorAll(".tab-button");
    const panels = document.querySelectorAll(".tab-panel");
    buttons.forEach((button) => {{
      button.addEventListener("click", () => {{
        buttons.forEach((item) => item.classList.remove("active"));
        panels.forEach((panel) => panel.classList.remove("active"));
        button.classList.add("active");
        const panel = document.getElementById(button.dataset.tab);
        panel.classList.add("active");
        panel.querySelectorAll(".plotly-graph-div").forEach((plot) => Plotly.Plots.resize(plot));
      }});
    }});
  </script>
</body>
</html>"""


def _first_nonempty(series: pd.Series) -> str:
    for value in series:
        if str(value).strip():
            return str(value)
    return ""


def _combine_notes(series: pd.Series) -> str:
    notes = sorted(set(str(value).strip() for value in series if str(value).strip()))
    return "; ".join(notes)


def _empty_html(message: str) -> str:
    return f"<!doctype html><html><meta charset='utf-8'><title>LabFlow</title><body><h1>{escape(message)}</h1></body></html>"
