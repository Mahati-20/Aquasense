# AquaSense final release review

22 December 2026 · audit/deployment-readiness · baseline 3fbd4aa

**PDF extraction repair — PASS for the tested strings. Accessibility sign-off remains open.** The manual-entry submit label fails contrast. Screen-reader output and human keyboard testing remain unverified. No deployment or merge was performed.

## Hindi PDF extraction

Two synthetic three-page reports contained a single station between Start and End markers. The first used यमुना जल गुणवत्ता and the second used क्षेत्र नदी दिल्ली यमुना जल गुणवत्ता. The same word appeared in both the included-station list and the observation table.

| Check | Status | Evidence |
|---|---|---|
| Original font mapping | FAIL | In the first file the embedded Noto Sans Devanagari subset mapped byte 0B to private-use E000 in ToUnicode. The marked span's UTF-16BE ActualText already contained the correct word. |
| Original extraction | FAIL | Linux PyMuPDF 2.3 emitted गुणवत्ताा and in the second report दिल्लीली. Windows pypdf 6.21.4 emitted E000 in place of त्त. Linux pypdfium2 5.16.0 returned the original phrases. |
| Cause isolated | PASS | The extra vowel was reader-dependent. The separate private-use mapping defect was in the PDF itself. Changing the mapping while preserving ActualText, font outlines and positions removed the duplicate in PyMuPDF. |
| Corrected Unicode mapping | PASS | In the single-phrase fixture, 0B now maps to 0924094D0924, the consonant, virama and consonant forming त्त. The final vowel is separately mapped to 093E. |
| Code points for गुणवत्ता | PASS | Input and repaired output are 0917 0941 0923 0935 0924 094D 0924 093E. Original PyMuPDF appended 093E. Original pypdf returned 0917 0941 0923 0935 E000 093E. |
| Extraction after repair | PASS | PyMuPDF and PDFium returned the exact two phrases. pypdf returned the original Hindi words with extra layout whitespace between runs. Also checked newly generated WSL Ubuntu output with both Linux engines. |
| PDF viewer copy and paste | PASS | Playwright drove Chrome 159.0.8154.58's built-in PDF viewer with Ctrl+A, Ctrl+C and Ctrl+V into a blank local textarea. The first phrase matched before and after. The expanded sample also pasted दिल्ली correctly. |
| Visual preservation | PASS | With identical printed timestamps, PyMuPDF rendered both pairs at 2× in Linux. All six page pixel buffers matched the pre-change renders byte for byte. |
| Screen-reader Hindi output | NOT VERIFIED | The PDF has no StructTreeRoot. Chrome with forced accessibility exposed the embedded object and viewer controls without the Hindi text in the inspected frame trees. Clipboard and extraction tests cannot verify speech, reading order or pronunciation. |

The change in AquaSense/aquasense/reports.py preserves HarfBuzz shaping. It uses cluster offsets to recover logical text and assigns document-local subset codes to glyph and source pairs. This lets the same shape serve different logical positions without changing other occurrences. Ambiguous multi-glyph clusters retain the span's ActualText fallback. The implementation depends on ReportLab 4.4.5 subset internals. Recheck the mapping on upgrades. Coverage of all Devanagari combinations and other viewers remains **NOT VERIFIED**.

## Application accessibility

The review used local Chrome with synthetic data at 1440 × 960. I visually inspected screenshots and reviewed keyboard traces, markup and accessibility-tree data. Playwright issued the keystrokes. No human operated a physical keyboard or listened to a screen reader during these checks.

| Check | Status | Evidence |
|---|---|---|
| Scripted keyboard navigation | PASS | Tab reached Watch Demo in 20 steps. Enter opened the station dialog and Escape closed it. Tab reached Open Dashboard in 19 steps, Enter opened mode selection, three Tabs reached Select Dataset Mode and Space activated it. ArrowDown in sidebar navigation opened Live Monitoring. |
| Visible focus on sampled controls | PASS | All three buttons matched focus-visible and had solid outlines. Reviewed focus screenshots including the blue Watch Demo ring and outlined dataset selection. The long tab sequence merits a shortcut. |
| Form labels | PASS | Station, five numeric fields with units or scale and five omission checkboxes had visible labels and associated input labels. Profile, report type and alert filters exposed accessible names. |
| Accessible control names | PASS | No unnamed controls among sampled button, radio, textbox, combobox, link, slider, checkbox and spinbutton roles. Counts by state were home 30, dialog 8, mode selection 9, overview 29, live 28, alerts 46, reports 26 and manual entry 41. |
| Text contrast | FAIL | On the User Mode form, Process and Save Reading uses #12304a on #006999 at 14 px normal weight. axe-core 4.14.1 measured 2.24:1 against 4.5:1. The label was visibly dark on blue. Use a lighter foreground and retest normal, focus and hover states. No UI edit was made in this review. |
| Other sampled states | PASS | axe-core WCAG 2 A, AA and 2.1 AA tags returned no violations on the other seven settled states. A transient Reports scan included stale alert controls and flagged contrast. Rechecking after the rerun settled showed 26 controls and no violations. |
| Alert status indicators | PASS | Homepage alerts show Critical with parameter and value. The alert history has an explicit status column. Severity remains readable without relying solely on color. |
| Manual end-to-end keyboard and assistive technology | NOT VERIFIED | Narrator was installed but no live reader session with observable speech was available. Full keyboard traversal, screen-reader announcements, dynamic chart and grid usability and WCAG conformance require human testing. |

## Regression and change control

**PASS** · From AquaSense, `python -m pytest -q tests` returned **68 passed, 3 subtests passed in 63.22 seconds**. The added test in tests/test_multilingual_pdf.py checks repeated words, a reordered vowel, additional conjuncts and the actual ToUnicode sequence. The existing rendering tests remain intact.

**PASS** · Git whitespace checks passed. The only changes are the PDF builder, its regression test and this review. Homepage, download lifecycle, database and deployment settings are unchanged. Remote main was a04c793 at review time.
