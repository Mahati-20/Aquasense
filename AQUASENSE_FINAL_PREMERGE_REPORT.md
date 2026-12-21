# AquaSense final pre-merge verification

**NOT READY TO MERGE** · 21 December 2026 · Reviewed `audit/deployment-readiness` at `a056948681202f96c2cfeda2e7576fd3e2c78377`. Comparison base `main` at `a04c793c5e652ef2ca39dc87db1a267454f906a2`.

Two release failures remain. Linux PDFs lose station names in Hindi and Chinese. Concurrent downloads can fail even when reports generate successfully. The recommended changes below have not been applied. The only repository deliverable is this report.

## Verification record

PASS applies to the stated experiment. FAIL means an observed result contradicted the expected behavior. NOT VERIFIED denotes absent or incomplete evidence. This review reused checkpoint logs, images and disposable SQLite files. It did not repeat the full audit. All browser workloads used local loopback and synthetic data. No public service, merge or application change was authorized.

| Check | Result | Evidence |
|---|---|---|
| Clean archive suite | PASS | Python 3.12.10 on Windows, Streamlit 1.67.0. From the nested application directory, `python -m pytest -q tests --tb=short` returned **64 passed, 3 subtests passed in 45.51s**. No broken requirements from pip check. |
| Simultaneous visitor isolation | PASS | Three independent Chrome contexts, overlapping uploads, downloads and manual entries. Six directed cross-visitor comparisons, all negative. See store verification below. |
| SQLite integrity, backup, restore, local restart | PASS | Read-only integrity checks, logical dump comparisons, restart with the same directory and a fresh fourth visitor. |
| Linux report pagination and basic units | PASS | Empty, single and 5,000-row reports reopened. All 30 large-report pages had footers, with no words outside page bounds. |
| Multilingual station identifiers in shipped PDF | FAIL | Visual glyph loss and extraction mismatch on two scripts. |
| Automated keyboard and accessibility checks | PASS | Chrome keyboard path, accessibility tree names and axe checks on the specific states listed below. |
| Human keyboard and screen-reader use | NOT VERIFIED | No human-assisted interaction or spoken output test. |
| Chart calculations and selected filters | PASS | 640 combinations, both profiles, independent numeric comparisons and explicit missing-data checks. |
| Report generation matrix | PASS | 148 groups of CSV, XLSX and PDF outputs plus 40 empty selections. This is generation and parsing evidence, separate from browser delivery. |
| Rapid concurrent downloads | FAIL | Three canceled PDFs in the checkpoint's rapid mixed-format run. The spaced run succeeded. |
| Local concurrent workload | PASS | Three complete workflows with pacing. No performance target was assumed. |
| Production load capacity | NOT VERIFIED | No sustained load, saturation point, high-percentile latency or hosting-tier test. |
| Render instructions and local database path | PASS | Compared documented settings with platform documentation and local path behavior. |
| Actual Render persistence, restart, proxy and backup recovery | NOT VERIFIED | No live deployment or mounted Render disk was inspected. |
| Homepage preservation | PASS | Same layout, assets and routes within the reviewed scope, with a documented small mobile text reflow. |
| Branch and repository hygiene | PASS | Main unchanged. No database, credentials or unexpected personal dataset found in the inspected Git content. Scope below. |

## 1. Visitor stores and persistence

The browser harness used a synchronization barrier before submitting three files with identical filenames and distinct synthetic stations. Each visitor navigated through Data Source, Reports & Exports and User Mode. The following counts were independently read from the successful run's SQLite files using read-only connections. Anonymous identifiers, original records, browser URLs and backup files are intentionally excluded.

| Visitor | Uploaded rows | Manual rows | Alerts from upload | Actions from upload | All actions | Other visitors' markers |
|---|---:|---:|---:|---:|---:|---|
| A | 12 | 1 | 12 | 48 | 412 | B and C absent |
| B | 120 | 1 | 120 | 480 | 844 | A and C absent |
| C | 500 | 1 | 500 | 2,000 | 2,364 | A and B absent |

Each file also held 90 sample readings, 26 sample alerts and 360 sample actions. Each manual entry contributed four actions and zero alerts. Each database had exactly three processing runs with the correct mode, source and row count. For every non-demo observation, the payload station matched both its database column and the expected visitor marker. Complete SQL dumps contained no other visitor's marker. Joins found no alert with a missing observation, mismatched mode or mismatched station. Every action matched its local observation and mode. Each observation had four actions from four distinct agents. The successful browser run also checked all CSV and Excel station values and PDF text for other visitor markers.

This verifies normal application paths, including A versus B, B versus C and C versus A. It does not establish immunity to every possible disclosure or isolation from a privileged host operator. The legacy Solara entry point was not evaluated as a public service.

**Backup and restart — PASS.** The documented SQLite backup helper copied visitor C to a new archive, then restored it into a second new file. Original, archive and restored logical dumps shared SHA-256 `0271adb2bdf6484a44b82c04637ff9c058b924fb2ec1ca382f948edada47a50f`. All three visitor stores, both copies and the new visitor file returned `ok` from `PRAGMA integrity_check`. After stopping and restarting the server on the same local storage directory, all three original logical hashes matched. A fresh browser saw no manual observations or active alerts. Its database had zero observations. Persistence of files does not recover an anonymous browser identity.

**Legacy database — PASS.** The local operator file's SHA-256 matched its checkpoint value before and after verification. The application ran from an archive in temporary storage with a separate `AQUASENSE_DATA_DIR`. No operator rows were included in the evidence.

**Performance.** The completed paced run used the same three concurrent visitors. Upload-to-success times were 14.34, 14.38 and 14.36 seconds for A, B and C. Whole workflows took 87.97, 88.73 and 88.86 seconds including navigation, waits, download checks and manual entry. Peak sampled server child-process RSS was approximately 216 MiB, sampled every 300 ms. These timings include browser automation and competing local workloads. The 5,000-row report tests were separate. No extrapolation to many simultaneous large uploads is warranted.

## 2. Linux PDF verification

**FAIL — current font path.** WSL Ubuntu, Linux Python 3.14.4, ReportLab 4.4.5 and pandas 3.1.2 exercised the archived reporting module. This is genuine Linux evidence, with a different Python and pandas combination from the intended 3.12 service. The installed system font families were Ubuntu and DejaVu variants. Fontconfig found no system families for Hindi or Chinese. The application attempts to register Windows Arial files and otherwise selects Helvetica. It does not select script-specific fonts or shape Indic text in that fallback path.

| Input | PDF bytes | Pages | Findings |
|---|---:|---:|---|
| Empty | 4,365 | 2 | Reopened, no empty pages or missing footers |
| One long station | 8,233 | 3 | Table wraps, Latin and units readable, unsupported scripts lost |
| 5,000 observations | 48,115 | 30 | 30 numbered footers, zero empty pages, zero out-of-bounds words |

The stress fixture used long station identifiers, a long alert explanation, repeated time-series readings and synthetic flags. The application limits PDF detail to 50 readings and 100 flags. This was not a 5,000-line unabridged PDF. Boundaries and footers were checked programmatically across all pages. Selected rendered table pages were inspected visually.

A second test used `Café µS/cm °C`, `यमुना जल गुणवत्ता` and `长江水质监测站`. The application PDF showed black squares in both the station list and detail table. Extracted text retained the Latin sample, µ, ° and Dissolved Oxygen, but neither of the other station names. The PDF listed Helvetica, Helvetica-Bold, Times-Roman, Symbol and ZapfDingbats. Losing the station identity makes an otherwise valid report unreliable.

**PASS — separate diagnostic prototype only.** In a private Linux font directory, character-map checks confirmed coverage by Noto Sans, Noto Sans Devanagari and Noto Sans CJK SC respectively. A temporary Pango-based WeasyPrint proof embedded the script-specific fonts. Rendered output was visually inspected. Hindi and Chinese names, a multilingual heading, five parameter labels, values and units were legible, and both station names extracted exactly. This proof does not add multilingual support to AquaSense.

**Recommended fix.** Package licensed fonts and their notices, select embedded fonts by script and use a shaping-capable text path for Indic runs. Cover table cells, headings, chart labels, footers and bold styles. Test generated and extracted text with the same fixtures in the intended Linux image. A single Latin font substitution is insufficient.

## 3. Browser download investigation

**FAIL — concurrent rapid delivery.** The strongest evidence supports **C, Streamlit media lifecycle**, triggered by **A, the application's use of rerunning download controls**. The evidence does not support a purely browser-automation limitation (B) or a ReportLab generation or temporary-disk failure (D). The timing of the race can vary between runs.

### Controlled checks

| Scenario | Result | Observations |
|---|---|---|
| First standalone PDF | PASS | Local file existed, 88,703 bytes, SHA-256 prefix `f9e2b8161915`. |
| Four consecutive PDFs in one context | PASS | Four files of 88,703 bytes each. Completion times 1.500, 1.500, 1.703 and 1.875 s. |
| CSV → Excel → PDF in one context | PASS | 10,840 / 10,033 / 88,703 bytes. Both spreadsheets had 90 rows plus headers. |
| Change report type in succession | PASS | Station-wise 88,700 bytes, parameter-wise 88,700, alert summary 88,703 and analytics 88,714. Each file contained the expected heading. |
| Three independent uploads, rapid sequence | FAIL | Checkpoint retry with downloads explicitly accepted completed 3/3 CSV and 3/3 Excel. All three PDF events reported canceled. Same-context retrieval of the just-issued URLs returned HTTP 404 for all three. The earlier attempt also encountered cancellations. |
| Same workloads, 4.5 s pacing before each click | PASS | All nine files completed on the first paced attempt and contained the correct visitor's data. This does not eliminate the rapid failure. |
| Three simultaneous sample reports with debug logging | FAIL | Each context requested CSV, Excel and three PDFs without an extra pause. CSV 3/3, Excel 1/3, PDFs 0/9. Each context retried the same missing PDF identifier three times. |

For the single-context checks the harness awaited the browser download, obtained the local file path, read the file, recorded size and a SHA-256 prefix, required the PDF end marker, opened with strict pypdf parsing and checked for text on every page. Different generated PDF hashes are expected with changing metadata. File integrity was evaluated by decoding and contents rather than requiring independent generations to be byte-identical.

### Cause and reproducible evidence

1. Open Reports & Exports in three fresh contexts against the same Streamlit process. Wait for the buttons. In each tab click CSV, Excel, then PDF three times, awaiting each download event and completion without adding an idle interval.
2. On the reviewed Streamlit 1.67.0 build, `st.download_button` defaults to a rerun. The application does not override this setting. Each report-page rerun regenerates the downloadable buffers. The installed media manager removes session references and marks orphaned downloads before deleting them on a subsequent cleanup pass. Debug logs recorded new media additions, reruns and overlapping cleanup.
3. In the sample run, PDF media were registered at 18:36:03.157, .332 and .345. The server deleted all three at 18:36:43.858–.860. Browser cancellations for the matching identifiers appeared at 18:36:45.470, 46.184 and 46.561, then again through 50.095. The shared Excel identifier was also deleted at 43.859. Media IDs and anonymous URLs are omitted from this public report.
4. A second debug reproduction used the distinct 12, 120 and 500-row uploads. CSV 3/3, Excel 2/3, PDF 0/3. The logged PDF deletions for B, C and A occurred at 18:38:00.020, .051 and .082 respectively. The matching browser cancellations appeared at 18:38:01.497, 01.495 and 03.996. All three PDF retries and the canceled Excel retry received HTTP 404. This ties deletions, canceled events and missing responses together in one run.
5. Taken together, the server-side deletion, independent HTTP 404 responses, valid single-context outputs and successful paced control establish a stale download URL problem under concurrency. No generator exception was needed to reproduce it.

**Recommended fix and acceptance test.** Evaluate `on_click="ignore"` for prepared downloads and keep the selected export bytes stable until the data, profile or filters change. Prevent clicks on stale selections while a new report is being generated. Keep any prepared buffers private to the visitor. Retest the failed sequence, full-speed repeated clicks, rapid report switching and concurrent distinct uploads. Require all files to open with the correct station, selection and profile. A delay or retry alone is not a fix.

## 4. Graph and export evidence

**PASS — bounded matrix.** The temporary harness called the archived filter, figure and report functions with controlled inputs. It intercepted the UI output to inspect figure objects and generated bytes. The matrix is not a claim that every permutation was clicked by a person.

* **640 combinations** = 2 assessment profiles × 5 parameters × all 8 subsets of the 3 demo stations, including none × 8 time selections. Selections were all dates, last 24 hours, 7, 30 and 90 days relative to the last sample, and three inclusive custom windows (2–15 October 2026, 1 October alone and 1 January 2027). Independent row ID comparisons passed. All 150 empty combinations returned no trend figure.
* Checked 840 raw station traces, y values, units, criterion line positions and hover templates. Checked 150 normalized series across the five homepage windows, raw hover values, the 50% constant-series convention and applicable pH changes. Checked 90 projection horizons and endpoints across stations, profiles, parameters and three durations against an independent linear fit. Ten map/bar cases covered station count and means. Ten box-plot cases checked input values and hover templates. Ten all-missing parameter cases suppressed measurements, projections and station means for that parameter. Two invalid or absent coordinate cases suppressed the map.
* Real pointer tests sampled homepage values including pH 6.84, 28.1 °C, dissolved oxygen 3.92 mg/L, turbidity 2.09 NTU and conductivity 867.4 µS/cm. They also exposed the 0.23 pH change, station trend, box median 7.77, projected pH 7.553125, sample map coordinates and station mean 7.604. The initial centerline sweep missed the forecast line. A follow-up targeted an actual plotted point. **NOT VERIFIED** for every individual tooltip, axis collision or possible user file.
* **148 export groups**, each with CSV, XLSX and PDF, gave 444 parsed outputs. Both profiles and both modes were exercised with 1, 90 and 5,000 rows. The 1-row set produced 44 groups. The 90-row and 5,000-row sets each produced 52. Cases included complete, station-wise, parameter-wise, alert summary and analytics reports, all station choices present in the fixture and all five parameter choices. Compared spreadsheet row counts, station order, profile and selected measurement values and columns. PDF checks covered reopening, count and station exclusion. The separate Linux test demonstrates that this does not guarantee font coverage.
* **40 empty report combinations** offered no downloads. Across CSV, XLS and XLSX, all 21 empty or malformed input cases were rejected. Each mixed four-row fixture yielded one accepted reading, one duplicate and two rejected rows. Each resulting export group contained one observation. XLS is an input format. Excel output is XLSX.
* Harness corrections included selecting the intended comparison parameter before asserting its absence, and retrying hover detection at the trace instead of the chart center. No repository test or implementation was changed.

## 5. Accessibility and homepage

**PASS — automated checks.** The comparison ran archived baseline and candidate builds in headless Chrome. Tab reached Watch Demo after 20 steps with a solid visible focus outline. Enter opened the dialog and Escape dismissed it. Tab reached Open Dashboard after 19 more steps and then the Dataset Mode button after three. Space selected Dataset Mode and keyboard navigation through the radio group reached Live Monitoring. Chrome's accessibility tree contained 30, 8, 9, 29 and 28 sampled interactive controls on the homepage, dialog, mode chooser, Overview and Live Monitoring respectively. None of these controls lacked an accessible name. The axe WCAG A/AA and 2.1 AA checks reported no violations in those sampled states.

**NOT VERIFIED — human accessibility.** Browser keyboard injection and accessibility-tree inspection are automated evidence. No human keyboard-only session or NVDA, JAWS, Narrator or VoiceOver speech test was performed. Verify spoken chart alternatives, grid traversal, modal focus restoration and dynamic alert announcements with an actual screen reader before claiming accessible operation.

**PASS — design preservation, with visible differences documented.** No tracked artwork changed since `a04c793`. At 1440 px, the seven measured rectangles (navigation, hero, parameter strip, graph, agents, alerts and tools) were identical. At 390 px the navigation, hero and strip were identical. The graph card grew from 467 to 488 px as explanatory text wrapped. Following panels moved down 20–21 px. The candidate also adjusts contrast, wording, CSV metadata and shortcut handling. This is layout preservation, not pixel identity.

## 6. Hosting and source control

**PASS — configuration review.** The [operations guide](AQUASENSE_DEPLOYMENT_GUIDE.md) specifies the nested AquaSense root, a Python 3.12 patch version, binding to `0.0.0.0` and `$PORT`, a paid single-instance disk mounted at `/var/data`, and `AQUASENSE_DATA_DIR=/var/data/visitors`. These agree with [Render disk constraints](https://render.com/docs/disks), [web service binding](https://render.com/docs/web-services) and [health checks](https://render.com/docs/health-checks). Local loopback startup returned HTTP 200 at `/_stcore/health`. The local test placed the anonymous databases under an explicitly configured temporary directory. The tested backup and restoration used fresh destinations. The operator must provide an existing writable protected parent directory.

**NOT VERIFIED — infrastructure.** No actual Render service, disk mount, TLS proxy, WebSocket routing, snapshot policy, cross-host recovery, retention enforcement during downtime or restart under real traffic was exercised. No service was created or deployed. The documented 24-hour cleanup is traffic driven. Access can disappear before files are purged. The separate local-only Solara UI is outside the anonymous Streamlit guarantee.

**PASS — Git checks.** Local and remote main were `a04c793c5e652ef2ca39dc87db1a267454f906a2`. Both repair commits were present. The worktree was clean before reporting. Checked the 22-path change set and four reachable commits for runtime files, common credential patterns and unexpected datasets. The only matching tracked data file was the existing synthetic CSV with 30 rows for each of three demo stations. No private records, SQLite files, backup archives, screenshots, logs, secret files or diagnostic scripts are part of this report commit. Pattern scanning cannot exclude every possible secret.

## Merge gate

Keep the branch unmerged. Resolve font coverage and concurrent download delivery first. Repeat the multilingual checks in the target runtime and the concurrent full-speed download test with visitor-specific files. Complete human accessibility checks and separately validate the paid disk, backup recovery and production workload before deployment. The passing suite does not override the observed failures.
