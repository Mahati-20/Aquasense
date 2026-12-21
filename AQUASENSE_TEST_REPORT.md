# AquaSense verification record — 21 December 2026

## Reproduction

From AquaSense use Python 3.12.10 in a fresh virtual environment, upgrade pip, install requirements-dev.txt and run the following.

```text
python -m pip check
python -m compileall -q aquasense tests app.py streamlit_app.py
python -m pytest -q tests --tb=short
python -m streamlit run streamlit_app.py --server.address 127.0.0.1 --server.port 8501
```

Pytest configures temporary database paths before test collection. Avoid running legacy unittest discovery against a working database. Its original integration tests assume existing data and can update workflow flags.

## Results

* Baseline on an isolated copy with pre-existing records, a04c793. Unittest 54 passed. Pytest 54 passed, 3 subtests passed, one deprecation warning.
* Early expanded run had two failures from resolving the AppTest path inside tests/. Fixed the new harness to resolve the absolute nested entry point. One browser script timed out waiting for date option text. The rerun verified page rendering and the AppTest exercised the date selection directly. The final clean-environment pytest run passed 64 tests and 3 subtests in 39.01 seconds. Zero failures. Syntax compilation passed.
* AppTest visited all nine pages in both modes, saved a manual reading, verified a second visitor saw no manual records, checked the first visitor retained the reading and exercised all six simulation controls. A separate shortcut run checked mode selection and dashboard links. No physical monitoring was assumed.
* Data tests covered CSV, XLS, XLSX, unsupported types, empty inputs, missing columns, invalid times, blank stations, invalid coordinates and numbers, duplicate counts, partial readings, row and byte caps. The large fixture accepted 5,000 rows and rejected 5,001. A separate single-process synthetic run parsed and processed 5,000 rows with Mesa, wrote SQLite and generated a 10-page PDF with text on each page in approximately 1.39 seconds. Process RSS at the end was 168 MiB. This is a local sample, not peak memory or multi-user capacity.
* Database tests exercised independent visitor files across four tables, attempted cross-session resolution, restoration of the first context, re-reading stored records, idempotent writes, repeated upload row IDs, alert acknowledgement and resolution, integrity-checked backup and expiry. The existing operator database was never migrated into public sessions.
* Analytics tests covered five parameter choices, profile switching, time filters, aggregation, rule lines, units, projections, insufficient history and extreme extrapolation. Browser checks covered charts and the map page. Legacy graph tests target Solara. Streamlit tests also check chart presence. Every tick, tooltip, map marker, empty state and combination of filters was not independently verified.
* Reports were reopened with pypdf. Tests covered empty reports, station exclusion, profile limitations, long names, markup characters and spreadsheet round trips. Chrome uploaded the sample and downloaded a 10,840-byte CSV, 10,032-byte XLSX and 88,717-byte PDF in the last run. No full visual proof of every page break, glyph or report type was performed.
* Local server health returned HTTP 200. Chrome homepage scroll width matched viewport width at 390, 820, 1280 and 1440 pixels. Tab reached a link. Initial axe-core scans identified captions, tags, pipeline labels and map attribution issues. After fixes, automated WCAG A/AA and 2.1 A/AA scans returned no violations for the homepage, mode selection and nine sampled Dataset Mode page states. The [contrast target](https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html) was 4.5:1 for normal text and 3:1 for large text. This does not certify chart graphics, canvas tables, every transient dialog, keyboard path, responsive page or screen-reader behavior.
* CORS and XSRF were enabled during browser upload and download checks. The initial installed environment had advisories for filelock and pypdf. A fresh environment also required upgrading its bundled pip. With pip 26.3.1, pip check passed and pip-audit reported no known vulnerabilities against that installed environment using system certificate trust. This result does not apply to older local environments. Reachable Git history and release paths were checked for common credential patterns and private database artifacts. No comprehensive penetration test was performed.
* Render, Linux font rendering, paid disk recovery, concurrent load, process restart under Render, proxy behavior and a real Windows double-click launch remain unverified. No production service was started.

## Follow-up verification

After the first push, a final disk check found that a homepage navigation callback ran before the session context was set. It added one demo processing-run entry (65) and an index to local legacy SQLite. Existing readings already matched the demo and were deduplicated. A guarded repair backed up the file outside version control, removed the test run and index, restored the processing sequence to 64 and passed SQLite integrity_check. The file is logically restored, not byte-identical to the pre-test database. No legacy observations were assigned to visitors.

The corrected routing defers loading until the script binds the private store. Streamlit access without that binding fails closed. A new regression test checks four shortcuts against a nonexistent legacy path and asserts exactly one private run per visitor. A separate full shortcut run compared the legacy bytes before and after and found no change. Two independent Chrome contexts opened the Alerts shortcut and an empty User Mode session. The second had no active alerts. The final pytest totals above include this regression test.
