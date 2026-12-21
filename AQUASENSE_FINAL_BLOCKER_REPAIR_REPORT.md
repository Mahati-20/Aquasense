# AquaSense final blocker repair report

**READY FOR FINAL REVIEW** · 22 December 2026 · `audit/deployment-readiness`

Both reported failures were reproduced in the [previous verification](AQUASENSE_FINAL_PREMERGE_REPORT.md) at the pre-repair checkpoint. This review covers the two fixes since `30814eb`. It does not certify public deployment.

## PDF rendering · 130c83c

**PASS** for visual rendering. The Windows-only Arial registration fell back to Helvetica on Linux. Neither that fallback nor a single unshaped Latin font could represent both scripts. The report builder now embeds subsets from bundled TrueType fonts, selects fonts by script and shapes Devanagari runs using HarfBuzz via ReportLab. PDF ActualText stores the logical Hindi source. Font subset generation is serialized between concurrent builds.

Noto Sans Regular and Bold and Noto Sans Devanagari Regular came from Ubuntu's fonts-noto-core package. [Copyright and SIL OFL 1.1 terms](AquaSense/assets/fonts/Noto-copyright.txt) accompany them. Noto Sans SC Regular is a static weight-400 instance made with fontTools from [Google Fonts](https://github.com/google/fonts/tree/main/ofl/notosanssc). Its [SIL OFL 1.1 licence](AquaSense/assets/fonts/OFL-SC.txt) permits redistribution and embedding. The reserved name Source is unused. The repository includes the four fonts and pins uharfbuzz 0.57.0. No host font installation or runtime download is required.

**PASS** for Linux pagination and visual inspection. WSL Ubuntu ran the application generator with Python 3.14.4, ReportLab 4.4.5 and pandas 3.1.2. PyMuPDF rendered all 31 large-report pages at 1.5×. The inspected [station and parameter tables](docs/blocker-evidence/linux-page-02.png) show English, यमुना जल गुणवत्ता, 长江水质监测站, River दिल्ली, Lake 上海, Café, µ, ° and a wrapped 70-W suffix. The [alert table and chart](docs/blocker-evidence/linux-page-30.png) show repeated headings, labels and a numbered footer. The final page also had its footer. Images are synthetic and precede the extra wrapping guard for unbroken Hindi runs.

| Input rows | Bytes | Pages | Missing footers | Out-of-page words |
|---:|---:|---:|---:|---:|
| 0 | 31,594 | 2 | 0 | 0 |
| 1 | 56,561 | 3 | 0 | 0 |
| 5,000 | 121,306 | 31 | 0 | 0 |

The stress case supplied 5,000 flags. Existing display limits remain 50 detail readings and 100 flags.

**PASS** for extraction of the tested Chinese, Latin, units and simple Hindi text. **FAIL** for exact Hindi round-trip in PyMuPDF. It returned गुणवत्ताा with an extra final vowel sign although the rendered word and embedded ActualText are correct. Search and copy fidelity across PDF readers needs follow-up. The regression test checks embedded fonts, ActualText, extracted samples and footers. It also builds a long unbroken Hindi name.

## Report downloads · 78d7626

Overlapping click-triggered reruns rebuilt files and allowed Streamlit to discard media references before the browser retrieved them. Each visitor now holds one immutable CSV, Excel and PDF snapshot in session state. A digest covers CSV data, rows and report options. The complete replacement is published after generation succeeds. Existing references keep their original bytes. All report buttons and the home CSV shortcut use `on_click="ignore"`. There is no shared application export buffer or permanent export directory.

**PASS** for 37 completed downloads in the final three local Chrome runs. Playwright checked completion, file presence, byte length and contents. Chrome NetLog matched the media identifiers to HTTP 200 responses, including additional browser fetches. No report 404 occurred. Earlier CDP-only diagnostics missed some response events and were excluded. Streamlit debug logs contained Windows socket resets on browser disconnect. No matching download failed.

| Scenario | Result and evidence |
|---|---|
| Single, three sequential, four further repeats | PASS · 8 PDFs of 43,458 bytes each, SHA-256 prefix eb62d2ff6b65 |
| PDF then CSV then Excel | PASS · 43,458 / 10,840 / 10,031 bytes, 90 sample rows plus spreadsheet headings |
| Report changes with reruns | PASS · station 43,456, parameter 43,453, alert 43,458, analytics 43,469 bytes. Each PDF contained its selected title |
| Browser refresh and reopen | PASS · two 43,458-byte sample PDFs with matching hash prefix 482b51714e80 |
| Four clicks in 188 ms followed immediately by category change | PASS · four original 43,460-byte PDFs with hash prefix 28ff4108bc3a and 90 observations. Replacement alert PDF prefix 8737e3fcc50b |

**PASS** for simultaneous anonymous visitors. Three independent browser contexts synchronized uploads of different content under the same filename and synchronized the start of downloads. Each downloaded three PDFs, one CSV and one Excel workbook. Strict pypdf parsing, EOF, observation count, own marker and absence of other markers were checked. Every spreadsheet data row matched its owner. Each visitor's three PDF hashes matched.

| Synthetic station | Rows | PDF bytes / pages | SHA-256 prefix | CSV bytes | Excel bytes |
|---|---:|---|---|---:|---:|
| Quartz | 12 | 37,722 / 4 | 9ab7c832d3ff | 1,379 | 5,638 |
| Topaz | 120 | 50,206 / 10 | 2bb94d5d5c38 | 12,383 | 9,620 |
| Jade | 5,000 | 50,429 / 10 | e120f5b25112 | 505,143 | 180,989 |

**NOT VERIFIED** for access control if someone separately discloses a Streamlit media URL, arbitrary delayed requests after navigation, other browsers or deployed infrastructure. Session isolation was tested through normal application interactions. Refresh starts a new anonymous session.

## Regression and scope

- **PASS** · From AquaSense, `python -m pytest -q tests` in the isolated Windows environment returned **67 passed, 3 subtests passed in 80.74s**. All 64 baseline tests remain unchanged. One initial new fixture bypassed spreadsheet timestamp preparation. It now uses the same spreadsheet_frame function as the application.
- **PASS** · Automated checks cover the homepage and shortcuts, nine routes in Dataset and User modes, simulation controls, five parameters, four Mesa agents, alerts and notifications page, alert updates, analytics, graphs, station and date filters and all report categories. Homepage markup, styles and assets are unchanged. Its only edit suppresses the CSV click rerun.
- **PASS** · Three disposable SQLite sources, backups and restored copies returned integrity_check ok and identical logical dump hashes per visitor. Counts including 90 sample observations per store were 102/38/408, 210/146/840 and 5,090/5,026/20,360 for observations/alerts/agent actions. No foreign visitor marker occurred. The legacy database SHA-256 remained unchanged.
- **PASS** · Diff and whitespace review, tracked database and credential filename checks and added-code secret pattern scan found no unexpected files or matches. Remote main was a04c793 before push. No schema changes, merge or deployment.
- **NOT VERIFIED** · Hosted Render behaviour, external notification delivery, manual screen-reader use and a new exhaustive graph sweep were outside this focused rerun.

## Files changed

Under AquaSense, 130c83c changes aquasense/reports.py, requirements.txt, tests/test_multilingual_pdf.py and assets/fonts/{NotoSans-Regular.ttf, NotoSans-Bold.ttf, NotoSansDevanagari-Regular.ttf, NotoSansSC-Regular.ttf, Noto-copyright.txt, OFL-SC.txt}. Commit 78d7626 changes aquasense/exports.py, aquasense/homepage.py, streamlit_app.py and tests/test_downloads.py. The documentation commit adds this report and the two linked Linux page images.
