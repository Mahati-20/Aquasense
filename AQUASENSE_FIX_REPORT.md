# AquaSense fix report

## Scope

Base a04c793. The Streamlit UI is the supported public entry point. The original landing layout, graphics, routes, nine dashboard pages, both modes, four Mesa agents and SQLite remain. This branch is for review. No production data cutover, hosting change or deployment was performed.

## Repairs by file

| Files under AquaSense | Finding and change |
| --- | --- |
| aquasense/privacy.py, aquasense/database.py | Replaced shared visitor access with a server-generated SQLite file per Streamlit session. Every connection uses the context-bound store. The fallback path is retained for standalone local tools and legacy Solara. Added idle cleanup and integrity-checked backups. New actions use inserted observation identities so different uploads can reuse row numbers. |
| aquasense/sources.py, aquasense/engine.py | Added bounded CSV and workbook intake, numeric and coordinate checks, ISO timestamp handling, per-row counters and exact duplicate handling. Blanks remain missing. Rows containing invalid cells are excluded. Only recognized data fields are retained. Spreadsheet exports include source, profile and UTC timestamps, with formula-like station names escaped. |
| aquasense/agents.py, aquasense/standards.py | Alert payloads include applicable criteria. The BIS allowance is qualified. The regulatory thresholds and agent order are unchanged. |
| streamlit_app.py | Isolates storage before database reads. Processes uploads by content, displays quality counts, updates both modes after a profile change and distinguishes latest, worst and selected-period results. Added station bars, box plots, single-station projection selection, source/profile columns and station/date alert filters, scope explanations, clearer simulation controls and focus/contrast fixes. Reports use selection-based flags. |
| aquasense/homepage.py, aquasense/homepage.css | Preserved the redesign. Increased contrast, clarified scaling and screening flags and applied export safeguards to the shortcut. |
| aquasense/reports.py | Wrapped and escaped table content, corrected selection scope, added recent observation details, method, references, chart and projection notes. Missing Windows fonts use a fallback. |
| .streamlit/config.toml, requirements.txt, requirements-dev.txt, run.bat | Restored CORS and XSRF, reduced upload limit, hid exception details, updated vulnerable dependencies and test tooling and restricted the local launcher to loopback. |
| tests/conftest.py, tests/test_readiness.py | Pytest uses a disposable legacy database with a sample fixture and separate visitor storage. Original tests unchanged. Added regression coverage. |
| README.md, root .gitignore and four root reports | Documented current launch path, data handling, recovery, evidence, limitations and review steps. Excluded runtime storage and sidecars. |

## Interpretation and limitations

The [deployment guide](AQUASENSE_DEPLOYMENT_GUIDE.md) links the CPCB and BIS tables checked. Data-entry bounds reflect supported manual ranges, not universal physical limits. Unrated parameters are descriptive. Latest refers to one most recent observation. Period interpretation aggregates the selected records and can be insufficient even when one parameter raised an alert. Screening flags describe rule failures. Workflow counts track unresolved database alerts separately.

Homepage normalization scales each series over its own window, with constant series centered. Hover and tables retain original values. Projections fit up to 200 valid observations from one station and indicate coverage, estimates outside supported ranges and missing uncertainty. Maps need coordinates. Simulation advances only on events. Pause and Stop are playback states. Reset preserves stored history.

PDF detail is deliberately bounded to 50 recent observations, 20 station names and 100 flags. Statistical summaries use the full selection. Use CSV or Excel for complete observation detail. The PDF chart presents one available parameter. Parameter-specific reports retain the full screening interpretation for context. Session activity totals are labelled separately. The reports page uses its own filters, independent of analytics.

## Review before launch

Legacy Solara remains shared and local-only. No migration can establish historical ownership from the existing records. Anonymous access is temporary even on a persistent disk. Verify operator retention, disk failure recovery, proxy behavior, production traffic limits, accessibility with assistive technology and hosting capacity. No test constitutes certification of compliance, potability or complete security.

## Follow-up to c60f62b

Use the branch tip. Streamlit executes navigation callbacks before the script binds its SQLite context. The follow-up moves dataset loading out of that callback and prevents Streamlit from using standalone storage. See the [test report](AQUASENSE_TEST_REPORT.md) for the guarded removal of the audit's own demo processing entry and verification.
