# AquaSense — Smarter Water. Better Decisions.

A water-quality screening application built with **Streamlit**, **Mesa**, Python 3.12 and SQLite. It uses four actual Mesa agents and exactly five parameters:

- pH
- Temperature (°C)
- Dissolved Oxygen (mg/L)
- Turbidity (NTU)
- Electrical Conductivity (µS/cm)

## Run on Windows

1. Install Python 3.12 (`run.bat` creates its environment with `py -3.12`).
2. Open this folder in PowerShell or VS Code.
3. Run `.\run.bat` (or double-click `run.bat`).
4. Open `http://127.0.0.1:8501`. If that port is occupied, stop the other app or set `AQUASENSE_PORT` before running the launcher.

Manual setup from this folder:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m streamlit run streamlit_app.py --server.address 127.0.0.1
```

Run checks from this folder:

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest -q tests
.venv\Scripts\python.exe -m compileall -q . -x '\\.venv\\'
```

## Private sessions

Use the nested Streamlit app. The legacy Solara UI has shared local storage and is for trusted offline use only. Each Streamlit session gets its own SQLite file under `.private` or `AQUASENSE_DATA_DIR`. Download results before leaving. Inactive files become eligible for removal after 24 hours. A browser refresh or service restart can end access sooner. See the [operations guide](../AQUASENSE_DEPLOYMENT_GUIDE.md) for migration, recovery, retention and Render.

## Data sources and limitations

- `data/sample_water_quality.csv` contains **synthetic Sample/Demo Data**. It is not CPCB data and the interface labels it as sample data.
- CSV, XLSX and XLS uploads are supported. Source identity, timestamps and data-quality counts are shown. The uploaded file on disk is not changed.
- The CPCB public RTWQMS dashboard is linked in the app. Automatic CPCB retrieval is unavailable because a supported public read API/download method has not been verified. AquaSense does not scrape an undocumented endpoint or label sample data as live CPCB observations.
- Use the sample headers exactly. Supply an ISO date or timestamp, a station name, one or more measurements and optionally both coordinates. The first sheet is used. Maximum 5 MiB, 5,000 rows, 25 MB expanded XLSX. Use blank cells for missing values. Timestamps without an offset are interpreted as UTC.
- Analytics provides UTC date windows and custom ranges, multi-station filters, parameter trends, monthly statistics, Indian calendar season summaries and non-ML trend estimates. The seasonal groups are analytical calendar groupings.
- Reports export CSV, Excel and PDF. PDF reports are scoped to the selected Dataset or Manual mode and exclude Simulation records. Alerts describe the selected readings. Activity counts cover the session mode.
- Demo station coordinates only apply to the included sample dataset. Uploaded records need valid coordinates to appear on the map.
- Simulation records and activity use a separate `Simulation` database mode.

## Assessment profiles

River screening applies the directly comparable pH and dissolved oxygen checks from CPCB Class B organised outdoor bathing criteria. Drinking screening applies the pH and turbidity checks from BIS IS 10500. Parameters without a configured comparable reference are **Not rated**. See [CPCB designated best-use criteria](https://cpcb.nic.in/wqm/Designated_Best_Use_Water_Quality_Criteria.pdf) and [BIS IS 10500:2012](https://www.bis.gov.in/other/DrinWatIS10500.pdf). Verify the current official text before using this prototype for compliance decisions.

Five parameters cannot certify drinking-water potability. Microbiological and additional chemical tests are required.

## Architecture

- `aquasense/agents.py`: Sensor, Data, Analysis and Alert Mesa agents.
- `aquasense/engine.py`: validation, rule assessment and non-ML linear forecasts.
- `aquasense/database.py`: SQLite persistence with separate Dataset, Manual and Simulation histories.
- `aquasense/sources.py`: synthetic sample and uploaded dataset loading; CPCB status.
- `aquasense/analytics.py`: date/station filtering and monthly/seasonal summaries.
- `aquasense/interpretation.py`: shared plain-language screening summaries derived from the existing assessment results.
- `aquasense/reports.py`: ReportLab PDF generation from mode-scoped observations and the shared interpretation summary.
- `aquasense/theme.py`: the centralized light-blue palette, status surfaces, chart colours and agent colours.
- `streamlit_app.py`: public entry point. The existing Solara app.py is retained for local use.
- `data/`: synthetic sample dataset.
- `tests/`: unit, persistence, CSV/Excel/PDF and Solara route-render checks.

Install optional test tooling with `.venv\Scripts\python.exe -m pip install -r requirements-dev.txt`. Forecasts are estimates, not measured future values; uncertainty is not quantified. There is no connected physical sensor or verified live observation feed. This is an academic prototype, not a certified instrument or regulatory compliance product.

The sidebar groups pages under Workspace, Intelligence, Operations, and Data & Reporting; it can be collapsed. Analytics charts use the selected profile's configured criteria only, show actual timestamps and explain the filtered observations. Water Quality Interpretation & Suitability uses the same per-observation assessments as the status cards and PDF report; it distinguishes missing data and Not Rated parameters and does not certify potability or river-use safety.
