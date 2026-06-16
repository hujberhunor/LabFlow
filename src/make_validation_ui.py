from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


LAB_EDIT_COLUMNS = ["date", "test_key", "test_name", "value_numeric", "unit", "ref_low", "ref_high", "flag", "note"]
MED_EDIT_COLUMNS = ["date", "medication", "dose_values", "avg_daily_dose", "dose_schedule", "todo"]


def make_validation_ui(labs_csv: Path, medications_csv: Path, review_csv: Path, html_path: Path) -> None:
    html_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "labs": _rows(labs_csv, "lab"),
        "medications": _rows(medications_csv, "med"),
        "review": _rows(review_csv, "review"),
        "labColumns": _columns(labs_csv),
        "medicationColumns": _columns(medications_csv),
        "reviewColumns": _columns(review_csv),
    }
    html_path.write_text(_html(payload), encoding="utf-8")


def _rows(path: Path, prefix: str) -> list[dict[str, object]]:
    if not path.exists() or path.stat().st_size == 0:
        return []
    df = pd.read_csv(path).fillna("")
    rows = df.to_dict(orient="records")
    for index, row in enumerate(rows):
        row["row_id"] = f"{prefix}-{index + 1}"
        row.setdefault("validation_status", "unreviewed")
        row.setdefault("validation_note", "")
    return rows


def _columns(path: Path) -> list[str]:
    if not path.exists() or path.stat().st_size == 0:
        return []
    return list(pd.read_csv(path, nrows=0).columns)


def _html(payload: dict[str, object]) -> str:
    payload_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!doctype html>
<html lang="hu">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>LabFlow validálás</title>
  <style>
    :root {{
      color-scheme: light dark;
      --bg: #f6f7f9;
      --panel: #ffffff;
      --text: #17202a;
      --muted: #667085;
      --line: #d9dee8;
      --accent: #1768ac;
      --good: #0f766e;
      --bad: #b42318;
    }}
    body.dark {{
      --bg: #111418;
      --panel: #1a1f27;
      --text: #ecf1f7;
      --muted: #9aa7b5;
      --line: #303846;
      --accent: #7ab7ff;
      --good: #5eead4;
      --bad: #ff8a80;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: Inter, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: var(--bg);
      color: var(--text);
    }}
    header {{
      position: sticky;
      top: 0;
      z-index: 4;
      background: color-mix(in srgb, var(--panel) 92%, transparent);
      border-bottom: 1px solid var(--line);
      backdrop-filter: blur(10px);
    }}
    .bar {{
      display: grid;
      gap: 12px;
      grid-template-columns: 1fr auto;
      padding: 14px 18px;
      align-items: center;
    }}
    h1 {{
      margin: 0;
      font-size: 18px;
      font-weight: 700;
      letter-spacing: 0;
    }}
    .sub {{
      color: var(--muted);
      font-size: 13px;
      margin-top: 4px;
    }}
    main {{ padding: 16px 18px 28px; }}
    .tools {{
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      align-items: center;
      margin-bottom: 12px;
    }}
    button, select, input {{
      border: 1px solid var(--line);
      background: var(--panel);
      color: var(--text);
      min-height: 36px;
      border-radius: 7px;
      padding: 0 10px;
      font: inherit;
    }}
    button {{
      cursor: pointer;
      font-weight: 650;
    }}
    button.active {{
      border-color: var(--accent);
      color: var(--accent);
    }}
    input.search {{
      min-width: min(460px, 100%);
      flex: 1 1 280px;
    }}
    .hint {{
      color: var(--muted);
      font-size: 13px;
      margin: 8px 0 14px;
    }}
    .stats {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
      gap: 8px;
      margin-bottom: 12px;
    }}
    .stat {{
      border: 1px solid var(--line);
      background: var(--panel);
      border-radius: 8px;
      padding: 10px 12px;
    }}
    .stat strong {{
      display: block;
      font-size: 20px;
    }}
    .table-wrap {{
      border: 1px solid var(--line);
      background: var(--panel);
      border-radius: 8px;
      overflow: auto;
      max-height: calc(100vh - 230px);
    }}
    table {{
      width: 100%;
      min-width: 1200px;
      border-collapse: collapse;
      font-size: 13px;
    }}
    th, td {{
      border-bottom: 1px solid var(--line);
      padding: 7px 8px;
      vertical-align: top;
    }}
    th {{
      position: sticky;
      top: 0;
      z-index: 2;
      background: var(--panel);
      text-align: left;
      white-space: nowrap;
    }}
    th button {{
      width: 100%;
      min-height: 28px;
      border: 0;
      padding: 0;
      background: transparent;
      color: inherit;
      text-align: left;
      font-weight: 750;
    }}
    .sort-mark {{
      color: var(--accent);
      font-size: 12px;
      margin-left: 4px;
    }}
    td[contenteditable="true"] {{
      outline: 1px solid transparent;
      min-width: 70px;
    }}
    td[contenteditable="true"]:focus {{
      outline-color: var(--accent);
      background: color-mix(in srgb, var(--accent) 10%, transparent);
    }}
    .raw {{
      max-width: 460px;
      min-width: 280px;
      white-space: normal;
      color: var(--muted);
    }}
    .status-valid, .status-corrected {{ color: var(--good); }}
    .status-rejected {{ color: var(--bad); }}
    @media (max-width: 720px) {{
      .bar {{ grid-template-columns: 1fr; }}
      main {{ padding: 12px; }}
      .table-wrap {{ max-height: none; }}
    }}
  </style>
</head>
<body>
  <header>
    <div class="bar">
      <div>
        <h1>LabFlow validálás</h1>
        <div class="sub">Lokális szerkesztés. Export után tedd a CSV-ket az input/validated/ mappába.</div>
      </div>
      <button onclick="toggleDark()">Dark mode</button>
    </div>
  </header>
  <main>
    <div class="tools">
      <button class="tab active" data-tab="labs" onclick="setTab('labs')">Laborok</button>
      <button class="tab" data-tab="medications" onclick="setTab('medications')">Gyógyszerek</button>
      <button class="tab" data-tab="review" onclick="setTab('review')">Review</button>
      <input class="search" id="search" placeholder="Keresés dátumra, kulcsra, nyers sorra..." oninput="render()">
      <select id="statusFilter" onchange="render()">
        <option value="">Minden státusz</option>
        <option value="unreviewed">Nincs átnézve</option>
        <option value="valid">Valid</option>
        <option value="corrected">Javított</option>
        <option value="rejected">Elutasított</option>
      </select>
    </div>
    <div class="tools">
      <button onclick="markVisible('valid')">Láthatók validálása</button>
      <button onclick="markVisible('corrected')">Láthatók javítottként</button>
      <button onclick="markVisible('rejected')">Láthatók elutasítása</button>
      <button onclick="exportValidated('labs')">validated_labs.csv</button>
      <button onclick="exportValidated('medications')">validated_medications.csv</button>
      <button onclick="exportReviewNotes()">validated_review_notes.csv</button>
    </div>
    <div class="hint">
      A táblában közvetlenül átírhatók az adatok. Szerkesztéskor a sor automatikusan <b>javított</b> státuszt kap. A modell-export csak a <b>valid</b> és <b>javított</b> státuszú sorokból dolgozik. A nyers sor és source_file csak ellenőrzéshez van itt; az anonimizált ML exportból ezek kikerülnek.
    </div>
    <div class="stats" id="stats"></div>
    <div class="table-wrap">
      <table id="table"></table>
    </div>
  </main>
  <script>
    const DATA = {payload_json};
    const STORE_KEY = "labflow-validation-v1";
    let state = loadState();
    let currentTab = "labs";
    let visibleIds = [];
    let sortState = {{
      labs: {{column: "date", direction: "asc"}},
      medications: {{column: "date", direction: "asc"}},
      review: {{column: "source_file", direction: "asc"}},
    }};

    function loadState() {{
      const base = {{
        labs: DATA.labs,
        medications: DATA.medications,
        review: DATA.review,
      }};
      const saved = localStorage.getItem(STORE_KEY);
      if (!saved) return base;
      try {{
        const parsed = JSON.parse(saved);
        for (const key of Object.keys(base)) {{
          const byId = Object.fromEntries((parsed[key] || []).map(row => [row.row_id, row]));
          base[key] = base[key].map(row => Object.assign(row, byId[row.row_id] || {{}}));
        }}
      }} catch (_) {{}}
      return base;
    }}

    function saveState() {{
      localStorage.setItem(STORE_KEY, JSON.stringify(state));
    }}

    function toggleDark() {{
      document.body.classList.toggle("dark");
      localStorage.setItem("labflow-validation-dark", document.body.classList.contains("dark") ? "1" : "0");
    }}

    function setTab(tab) {{
      currentTab = tab;
      document.querySelectorAll(".tab").forEach(btn => btn.classList.toggle("active", btn.dataset.tab === tab));
      render();
    }}

    function setSort(column) {{
      const current = sortState[currentTab] || {{column: "", direction: "asc"}};
      sortState[currentTab] = {{
        column,
        direction: current.column === column && current.direction === "asc" ? "desc" : "asc",
      }};
      render();
    }}

    function columnsFor(tab) {{
      if (tab === "labs") return ["validation_status", ...LAB_EDIT, "source_file", "raw_line", "confidence", "validation_note"];
      if (tab === "medications") return ["validation_status", ...MED_EDIT, "source_file", "raw_line", "confidence", "validation_note"];
      return ["validation_status", "source_file", "doc_type", "note", "raw_line", "validation_note"];
    }}

    const LAB_EDIT = {json.dumps(LAB_EDIT_COLUMNS, ensure_ascii=False)};
    const MED_EDIT = {json.dumps(MED_EDIT_COLUMNS, ensure_ascii=False)};

    function render() {{
      const search = document.getElementById("search").value.toLowerCase();
      const status = document.getElementById("statusFilter").value;
      const rows = state[currentTab] || [];
      const columns = columnsFor(currentTab);
      const filtered = rows.filter(row => {{
        const rowStatus = row.validation_status || "unreviewed";
        if (status && rowStatus !== status) return false;
        if (!search) return true;
        return Object.values(row).join(" ").toLowerCase().includes(search);
      }});
      const sorted = sortRows(filtered);
      visibleIds = sorted.map(row => row.row_id);
      renderStats(rows);
      renderTable(columns, sorted);
    }}

    function renderStats(rows) {{
      const counts = rows.reduce((acc, row) => {{
        const status = row.validation_status || "unreviewed";
        acc[status] = (acc[status] || 0) + 1;
        return acc;
      }}, {{}});
      document.getElementById("stats").innerHTML = [
        ["Összes", rows.length],
        ["Nincs átnézve", counts.unreviewed || 0],
        ["Valid", counts.valid || 0],
        ["Javított", counts.corrected || 0],
        ["Elutasított", counts.rejected || 0],
      ].map(([label, value]) => `<div class="stat"><strong>${{value}}</strong>${{label}}</div>`).join("");
    }}

    function renderTable(columns, rows) {{
      const table = document.getElementById("table");
      const head = `<thead><tr>${{columns.map(col => headerCell(col)).join("")}}</tr></thead>`;
      const body = rows.map(row => `<tr>${{columns.map(col => cell(row, col)).join("")}}</tr>`).join("");
      table.innerHTML = `${{head}}<tbody>${{body}}</tbody>`;
    }}

    function headerCell(column) {{
      const sort = sortState[currentTab] || {{column: "", direction: "asc"}};
      const mark = sort.column === column ? `<span class="sort-mark">${{sort.direction === "asc" ? "▲" : "▼"}}</span>` : "";
      return `<th><button type="button" data-column="${{escapeHtml(column)}}" onclick="setSort(this.dataset.column)">${{escapeHtml(column)}}${{mark}}</button></th>`;
    }}

    function cell(row, column) {{
      const value = row[column] ?? "";
      if (column === "validation_status") {{
        return `<td><select class="status-${{value || "unreviewed"}}" onchange="updateCell('${{row.row_id}}','${{column}}',this.value)">
          ${{option("unreviewed", "nincs átnézve", value)}}
          ${{option("valid", "valid", value)}}
          ${{option("corrected", "javított", value)}}
          ${{option("rejected", "elutasított", value)}}
        </select></td>`;
      }}
      const editable = !["source_file", "raw_line", "confidence"].includes(column);
      const cls = column === "raw_line" ? "raw" : "";
      const handler = editable ? `contenteditable="true" oninput="updateCell('${{row.row_id}}','${{column}}',this.innerText)"` : "";
      return `<td class="${{cls}}" ${{handler}}>${{escapeHtml(value)}}</td>`;
    }}

    function option(value, label, selected) {{
      return `<option value="${{value}}" ${{(selected || "unreviewed") === value ? "selected" : ""}}>${{label}}</option>`;
    }}

    function updateCell(rowId, column, value) {{
      const row = (state[currentTab] || []).find(item => item.row_id === rowId);
      if (!row) return;
      row[column] = value.trim();
      if (
        column !== "validation_status" &&
        column !== "validation_note" &&
        currentTab !== "review" &&
        row.validation_status !== "rejected"
      ) {{
        row.validation_status = "corrected";
      }}
      saveState();
    }}

    function sortRows(rows) {{
      const sort = sortState[currentTab];
      if (!sort || !sort.column) return rows;
      const direction = sort.direction === "desc" ? -1 : 1;
      return [...rows].sort((left, right) => compareValues(left[sort.column], right[sort.column]) * direction);
    }}

    function compareValues(left, right) {{
      const leftText = String(left ?? "").trim();
      const rightText = String(right ?? "").trim();
      const leftEmpty = leftText === "";
      const rightEmpty = rightText === "";
      if (leftEmpty && rightEmpty) return 0;
      if (leftEmpty) return 1;
      if (rightEmpty) return -1;

      const leftDate = Date.parse(leftText);
      const rightDate = Date.parse(rightText);
      if (!Number.isNaN(leftDate) && !Number.isNaN(rightDate)) {{
        return leftDate - rightDate;
      }}

      const leftNumber = normalizedNumber(leftText);
      const rightNumber = normalizedNumber(rightText);
      if (leftNumber !== null && rightNumber !== null) {{
        return leftNumber - rightNumber;
      }}

      return leftText.localeCompare(rightText, "hu", {{numeric: true, sensitivity: "base"}});
    }}

    function normalizedNumber(value) {{
      const normalized = value.replace(",", ".");
      if (!/^[+-]?\\d+(?:\\.\\d+)?$/.test(normalized)) return null;
      const number = Number(normalized);
      return Number.isFinite(number) ? number : null;
    }}

    function markVisible(status) {{
      for (const row of state[currentTab] || []) {{
        if (visibleIds.includes(row.row_id)) row.validation_status = status;
      }}
      saveState();
      render();
    }}

    function exportValidated(tab) {{
      const rows = (state[tab] || []).filter(row => ["valid", "corrected"].includes(row.validation_status));
      const file = tab === "labs" ? "validated_labs.csv" : "validated_medications.csv";
      downloadCsv(file, rows);
    }}

    function exportReviewNotes() {{
      const rows = (state.review || []).filter(row => row.validation_note || row.validation_status !== "unreviewed");
      downloadCsv("validated_review_notes.csv", rows);
    }}

    function downloadCsv(filename, rows) {{
      if (!rows.length) {{
        alert("Nincs exportálható sor ebben a nézetben.");
        return;
      }}
      const columns = Array.from(rows.reduce((set, row) => {{
        Object.keys(row).forEach(key => set.add(key));
        return set;
      }}, new Set()));
      const csv = [columns.join(","), ...rows.map(row => columns.map(col => csvEscape(row[col] ?? "")).join(","))].join("\\n");
      const blob = new Blob([csv], {{type: "text/csv;charset=utf-8"}});
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      link.click();
      URL.revokeObjectURL(url);
    }}

    function csvEscape(value) {{
      const text = String(value).replace(/\\r?\\n/g, " ");
      if (/[",\\n]/.test(text)) return `"${{text.replace(/"/g, '""')}}"`;
      return text;
    }}

    function escapeHtml(value) {{
      return String(value ?? "").replace(/[&<>"']/g, char => ({{
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;",
      }}[char]));
    }}

    if (localStorage.getItem("labflow-validation-dark") === "1") document.body.classList.add("dark");
    render();
  </script>
</body>
</html>
"""
