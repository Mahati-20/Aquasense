# AquaSense initial audit — 21 December 2026

Recorded before source edits. Clean main and origin/main at a04c793. Review branch audit/deployment-readiness. Python 3.12.10, nested environment. In a disposable copy with the existing local database, unittest passed 54/54 and pytest passed 54 plus three subtests with one deprecation warning. pip check found no broken requirements. The database preservation test assumes pre-existing observations. A passing local suite does not demonstrate public isolation.

## Inventory and risk assessment

* Root wrappers delegate to AquaSense/streamlit_app.py and run.bat. The nested launch directory determines Streamlit configuration. app.py and run_solara.bat serve a separate legacy Solara UI. Both test_app.py files are display demos. README still presents Solara as primary. NetworkX has no direct imports. Keep it pending a transitive dependency check.
* Critical privacy issue. database.py uses one SQLite path for all four tables. Streamlit reloads global Manual rows and reads activity and alerts by mode only. Reports can include alerts outside the selected dataset. No visitor identity exists on legacy rows. Do not attribute them to new visitors. Preserve the existing file separately.
* High priority. Configuration disables CORS and XSRF. sources.py accepts unbounded workbook expansion. engine.py repeats the total invalid count on every row. Station and coordinate validation is incomplete. The uploader conflates files with equal names and sizes. Spreadsheet exports need formula handling. ReportLab interpolates station text into markup.
* Accuracy. Profile rules cover only two criteria each. Forecast fits can pool stations and identical timestamps. Station map keeps first coordinates. No distribution chart. Alert workflow lacks station/date filters. Simulation controls run individual events, despite a Running label. PDF table cells can overflow. Parameter exports lack provenance.
* UI. Preserve homepage module, artwork and scoped CSS. Review focus, primary button text, competing global rules, chart labels and status presentation. Verify navigation and mobile layout in a browser.
* Operations. No retention, tested recovery or Render disk policy. Existing transactions close SQLite handles. Query values use bound parameters. Two reachable commits screened for common token/private key signatures with no matches. Advisory review pending. No deployment authorized.

Prioritize isolation, validation, scientific scope and reports, then UI and release verification. Inspect migration only on disposable copies.
