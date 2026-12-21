# AquaSense accessibility contrast repair

22 December 2026 · audit/deployment-readiness · baseline 93c39a0

**PASS for the reported manual-entry failure.** The tested routes had no outstanding axe color-contrast violations. This was a contrast review of the Streamlit application. Full WCAG conformance is **NOT VERIFIED**.

## Repairs and evidence

The previous [release review](AQUASENSE_FINAL_RELEASE_REVIEW.md) identified dark text inside a primary submit button. Streamlit sets the button itself to white, but the label is a nested paragraph. The global dark paragraph rule overrode inheritance because the white-label selector matched primary buttons and missed Streamlit's primaryFormSubmit variant. Both enabled variants now use white labels. The existing blue fill already provides sufficient contrast with white.

| Rendered target | Before | After | Result |
|---|---:|---:|---|
| Process and Save Reading, 14 px normal | 2.24:1 | 6.03:1 | PASS |
| Hover and keyboard focus | 1.03:1 | 13.14:1 | PASS |
| Active during mouse down | 2.24:1 | 6.03:1 | PASS |
| Disabled submit, simulated in Chrome | — | 6.64:1 | PASS |
| Homepage Generate Report | 4.36:1 | 5.05:1 | PASS |
| Not-rated status badge | 3.93:1 | 5.74:1 | PASS |
| Analytics table missing-value text | 2.23:1 | 5.92:1 | PASS |

Normal and active text is white on #006999. Hover and focus use white on #00344D. Disabled submit text uses #354F66 on #D6E5F1. The dashboard uses #405F78 for control boundaries, at least 5.04:1 on the sampled page and sidebar surfaces. The #00528C focus outline measures 6.10:1 against the sidebar. The minimum thresholds used were 4.5:1 for ordinary text, 3:1 for large text and 3:1 for applicable non-text controls. Ratios were calculated from sRGB relative luminance before rounding.

## Browser review

- **PASS — route coverage.** Playwright drove local headless Chrome with disposable data. axe-core 4.14.1 ran its color-contrast rule on the homepage, mode selection, blank and invalid manual entry, and all nine routes in both Dataset and User modes. The populated user run began with a successful default manual reading. Each route was located by heading. The nine routes covered Overview, Live Monitoring, Station Comparison, Analytics & Trends, Agent Network, Alerts & Notifications, Simulation Controls, Reports & Exports and Data Source.
- **PASS — interactive samples.** Real pointer, keyboard focus and mouse-down checks exercised the submit button. Additional Chrome DevTools forced states covered normal, hover, focus, active and simulated disabled styles across both modes. Checks included navigation, primary and secondary actions, report downloads, station text, measurement fields, radio and checkbox indicators, date and station filters, profile dropdown options and upload controls. Opaque enabled text pairs evaluated by the state sweep yielded no remaining failures. The disabled treatment for the submit button was checked by temporarily disabling it in the browser.
- **PASS — tooltips and feedback.** The profile help tooltip used #12304A on #EAF5FF (12.28:1). The homepage Plotly hover label used #42617B on white (6.51:1). The validation error, empty-state messages, alert history, notification page and saved reading were inspected in rendered views. Badge tests cover Good, Moderate, Critical and Not Rated.
- **PASS — canvas tables.** Streamlit paints missing cells with 40% opacity. The dashboard stylesheet uses an SVG component transfer filter on dataframe canvases to darken midtones. It affects the whole grid, including header and divider colors. The underlying numeric values, sorting and export code are untouched. In the single-observation statistics grid, sampled interior pixels of None changed from #8BA2B7 on #DCEEFF to #4F5871 on #D7EEFF with the filter enabled. Regular text and headers were also visually inspected.
- **PASS — homepage design.** Only the Generate Report foreground changed from teal to #007574 on #DEFAFA. With the same page, settled fonts and charts, toggling that rule changed pixels only within the button. Difference rectangles were (925,872)–(1054,892) at 1440 × 960 and (42,470)–(170,490) at 390 × 960. Layout, artwork, navigation and actions are unchanged.

## Limits

- **NOT VERIFIED** for every possible combination of data, theme, open popover and interaction. axe returned incomplete nodes on the home, selection, comparison, analytics and agent views. Transparent layers, gradients, canvas and SVG content require separate checks. The targeted browser and pixel checks above cover samples. Other browsers, forced colors and deployed content security policies were not tested. A policy blocking SVG data URLs could prevent the table filter from loading.
- **NOT VERIFIED** for exhaustive disabled-state contrast. Simulated disabled Streamlit utility labels such as Deploy measured 1.97:1. These inactive framework controls are exempt from the enabled-control thresholds and are outside the application button styling.
- **FAIL** for an unrelated pre-existing invalid-then-corrected submission sequence. In both a clean archive of 93c39a0 and the repaired app, submitting a blank station, typing Sample Alpha, tabbing out and resubmitting left the validation error visible after five seconds with no saved-reading heading. A fresh valid submission passed. This belongs in a separate functionality repair. No submission logic was changed.

## Regression and scope

**PASS** · With an isolated Streamlit instance on loopback port 8617, the full run from AquaSense used AQUASENSE_CONTRAST_PORT=8617 and `python -m pytest -q tests`. Result was **70 passed, 3 subtests passed in 83.52 seconds**. The two new tests inspect injected status colors and live Chrome rendering. The browser test requires an isolated app on the specified port and skips when the variable is absent.

Changes are limited to AquaSense/streamlit_app.py (style injection), AquaSense/aquasense/dashboard_contrast.css, AquaSense/aquasense/homepage.css, AquaSense/tests/test_contrast.py and this report. No schema, data processing, report generation or deployment settings changed. Git whitespace checks passed and the legacy database hash remained unchanged.
