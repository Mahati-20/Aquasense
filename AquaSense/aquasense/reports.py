"""PDF report builder. Inputs are already mode-scoped by the application."""
import re
from pathlib import Path
from threading import Lock
from datetime import datetime, timezone
from io import BytesIO
from html import escape

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph as ReportParagraph, Spacer, Table, TableStyle, PageBreak
from reportlab.graphics.shapes import Drawing, String
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont, shapeStr
from reportlab.platypus import Flowable

from .standards import PARAMETERS
from .engine import forecast_series
from .interpretation import build_interpretation
from .theme import THEME, STATUS_COLORS

CYAN = colors.HexColor(THEME["brand_cyan"])
TABLE_HEAD = colors.HexColor(THEME["card_alt"])
PALE = colors.HexColor(THEME["text"])
WHITE = colors.HexColor(THEME["card_elevated"])
GRID = colors.HexColor(THEME["border"])
FONT = "AquaSans"
FONT_BOLD = "AquaSans-Bold"
_FONT_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"
_BUILD_LOCK = Lock()


def _logical_units(glyphs, text):
    """Partition source text by HarfBuzz cluster, independent of display order."""
    starts = [item.cluster for item in glyphs.__shapeData__]
    offset = starts[0]  # wrapped fragments retain their original indices
    starts.append(offset + len(text))
    first = 0
    for end in range(1, len(starts)):
        if starts[end] == starts[first]:
            continue
        source = text[starts[first] - offset:starts[end] - offset]
        count = end - first
        if count == 1:
            yield source  # ligature, possibly several Unicode characters
        elif len(source) == count:
            yield from source  # e.g. a vowel drawn before its consonant
        else:
            # No unambiguous division. Keep the span's ActualText authoritative.
            yield from glyphs[first:end]
        first = end


class _HindiFont(TTFont):
    """Give each (visual glyph, logical text) pair its own document-local code."""

    def splitString(self, text, doc, encoding="utf-8"):
        if not hasattr(text, "logical_text"):
            return super().splitString(text, doc, encoding)
        if doc not in self.state:
            super().splitString("", doc)
        state = self.state[doc]
        if not hasattr(state, "logical_codes"):
            state.logical_codes = {}
        chunks = []
        for glyph, source in zip(text, _logical_units(text, text.logical_text), strict=True):
            key = (glyph, source)
            if key not in state.logical_codes:
                # The same glyph may already represent another character. Let
                # ReportLab allocate the next code while retaining its outline.
                state.assignments.pop(ord(glyph), None)
                (entry,) = super().splitString(glyph, doc)
                state.logical_codes[key] = entry
            subset, code = state.logical_codes[key]
            if not chunks or chunks[-1][0] != subset:
                chunks.append((subset, bytearray()))
            chunks[-1][1].extend(code)
        return [(subset, bytes(data)) for subset, data in chunks]

    def addObjects(self, doc):
        codes = getattr(self.state[doc], "logical_codes", {})
        super().addObjects(doc)
        for (glyph, source), (subset, code) in codes.items():
            if glyph == source:
                continue
            name = doc.fontMapping[self.fontName].lstrip("/") + f"+{subset}"
            font = doc.idToObject["BasicFonts"].dict[name]
            cmap = doc.idToObject[font.ToUnicode.name]
            encoded = source.encode("utf-16-be").hex().upper()
            cmap.content = cmap.content.replace(
                f"<{code[0]:02X}> <{ord(glyph):04X}>", f"<{code[0]:02X}> <{encoded}>")


for name, file in ((FONT, "NotoSans-Regular"), (FONT_BOLD, "NotoSans-Bold"),
                   ("AquaHindi", "NotoSansDevanagari-Regular"), ("AquaSC", "NotoSansSC-Regular")):
    font_class = _HindiFont if name == "AquaHindi" else TTFont
    pdfmetrics.registerFont(font_class(name, str(_FONT_DIR / (file + ".ttf")), shapable=True))
pdfmetrics.registerFontFamily(FONT, normal=FONT, bold=FONT_BOLD)

_SCRIPT = re.compile(r"(?P<Hindi>[\u0900-\u097f\u200c\u200d]+)|(?P<SC>[\u3000-\u303f\u3400-\u9fff\uff01-\uff60]+)")


class _Multilingual(Flowable):
    """Shape each script independently, even when adjacent scripts share a word."""

    def __init__(self, text, style):
        super().__init__()
        self.style = style
        self.runs = []
        # Paragraph handles XML entities and strips formatting from the input.
        plain = ReportParagraph(text, style).getPlainText()
        for word in re.findall(r"\s+|\S+", plain):
            start = 0
            for match in _SCRIPT.finditer(word):
                self._add(word[start:match.start()], style.fontName)
                self._add(match.group(), "Aqua" + match.lastgroup)
                start = match.end()
            self._add(word[start:], style.fontName)

    def _add(self, text, font):
        if not text:
            return
        size = self.style.fontSize
        with _BUILD_LOCK:
            glyphs = shapeStr(text, font, size, force=True) if font == "AquaHindi" else text
        width = (sum(g.x_advance for g in glyphs.__shapeData__) * size / 1000
                 if font == "AquaHindi" else pdfmetrics.stringWidth(text, font, size))
        self.runs.append((text, font, glyphs, width))

    def wrap(self, width, height):
        self.lines = [[]]
        x = 0
        for run in self.runs:
            text, font, glyphs, advance = run
            parts = [run]
            if advance > width and font == "AquaHindi":
                # Keep dependent marks with their base when wrapping long names.
                boundaries = sorted({g.cluster for g in glyphs.__shapeData__}) + [len(text)]
                parts = []
                for start, end in zip(boundaries, boundaries[1:]):
                    indexes = [j for j, g in enumerate(glyphs.__shapeData__) if g.cluster == start]
                    chunk = glyphs[min(indexes):max(indexes) + 1]
                    length = sum(g.x_advance for g in chunk.__shapeData__) * self.style.fontSize / 1000
                    parts.append((text[start:end], font, chunk, length))
            elif advance > width:
                parts = [(c, font, c, pdfmetrics.stringWidth(c, font, self.style.fontSize)) for c in text]
            for part in parts:
                if x and x + part[3] > width:
                    self.lines.append([])
                    x = 0
                if x or not part[0].isspace():
                    self.lines[-1].append((x, part))
                    x += part[3]
        self.width, self.height = width, len(self.lines) * self.style.leading
        return self.width, self.height

    def draw(self):
        canvas = self.canv
        size = self.style.fontSize
        canvas.setFillColor(self.style.textColor)
        for i, line in enumerate(self.lines):
            for x, (text, font, glyphs, _) in line:
                canvas.setFont(font, size)
                if font == "AquaHindi":
                    glyphs.logical_text = text
                    # Preserve Unicode source order for extractors that support ActualText.
                    encoded = text.encode("utf-16-be").hex()
                    canvas.addLiteral(f"/Span << /ActualText <FEFF{encoded}> >> BDC")
                canvas.drawString(x, self.height - (i + 1) * self.style.leading + 2, glyphs)
                if font == "AquaHindi":
                    canvas.addLiteral("EMC")


def _paragraph(text, style):
    if _SCRIPT.search(text):
        return _Multilingual(text, style)
    return ReportParagraph(text, style)


def _page(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(colors.HexColor(THEME["muted_text"]))
    canvas.setFont(FONT, 8)
    canvas.drawString(0.55 * inch, 0.35 * inch, "AquaSense - Smarter Water. Better Decisions.")
    canvas.drawRightString(doc.pagesize[0] - 0.55 * inch, 0.35 * inch, f"Page {doc.page}")
    canvas.restoreState()


def generate_pdf_report(rows, *, report_type="Complete mode report", mode="Dataset Mode", profile="River Water Quality", source="Unknown", alerts=None, activity=None, quality=None, filters=None, interpretation=None):
    """Generate a readable PDF from the supplied records; never queries other modes."""
    df = pd.DataFrame(rows or [])
    filters = filters or {}
    if report_type == "Station-wise report" and not df.empty and filters.get("station") not in (None, "All stations"):
        df = df.loc[df.station == filters["station"]]
    if report_type == "Parameter-wise report" and filters.get("parameter") not in (None, "All parameters"):
        params = [filters["parameter"]]
    else:
        params = PARAMETERS
    selected = df.to_dict("records")
    interpretation = build_interpretation(selected, profile) if filters.get("station") else (
        interpretation or build_interpretation(selected, profile))
    alerts = [dict(a, station=r["station"], timestamp=r["timestamp"]) for r in selected
              for a in r.get("alerts", []) if a["parameter"] in params] if filters.get("station") else alerts
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(letter), rightMargin=0.48*inch, leftMargin=0.48*inch, topMargin=0.6*inch, bottomMargin=0.62*inch, title=f"AquaSense — {report_type}", author="AquaSense")
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="AquaTitle", parent=styles["Title"], textColor=CYAN, alignment=TA_CENTER, fontSize=22, leading=27, fontName=FONT_BOLD))
    styles.add(ParagraphStyle(name="AquaSmall", parent=styles["BodyText"], fontSize=8, leading=10, fontName=FONT))
    for style_name in ("Normal", "BodyText", "Title", "Heading1", "Heading2"):
        styles[style_name].fontName = FONT
        styles[style_name].textColor = colors.HexColor(THEME["heading"])
    def wrapped(table):
        return [[_paragraph(escape(str(cell)), styles["AquaSmall"]) for cell in row] for row in table]

    story = [_paragraph("AquaSense", styles["AquaTitle"]), _paragraph("Smarter Water. Better Decisions.", styles["Heading2"]), _paragraph(report_type, styles["Heading1"]), Spacer(1, 8)]
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    story.append(_paragraph(f"Generated: {generated} | Mode: {mode} | Assessment profile: {profile}", styles["BodyText"]))
    source_type = "synthetic sample/demo observations" if "Sample" in source else "uploaded observations (source not independently authenticated)" if "Upload" in source or "CPCB" in source else "manually entered observations" if "Manual" in source or "Entry" in source else "provided observations; measurement origin is not verified"
    story.append(_paragraph(f"Source: {escape(source)} | Source type: {source_type}", styles["BodyText"]))
    if filters.get("date_range"):
        story.append(_paragraph(f"Date filter: {filters['date_range']}", styles["BodyText"]))
    story.append(Spacer(1, 8))
    story.append(_paragraph("Method: four Mesa agents validate observations, apply profile rules and flag exceptions. "
                           "References: CPCB designated best use Class B (pH and dissolved oxygen), BIS IS 10500:2012 "
                           "Table 1 (pH and turbidity). The 5 NTU allowance applies only without an alternate source. "
                           "The overall interpretation uses all applicable criteria, even in a parameter detail report.",
                           styles["AquaSmall"]))
    story.append(_paragraph("Water Quality Interpretation &amp; Suitability", styles["Heading1"]))
    status_color = colors.HexColor(STATUS_COLORS.get(interpretation["status"], THEME["muted_text"]))
    story.append(_paragraph(f"<font color='{status_color.hexval()}'><b>{interpretation['status']}</b></font> - {interpretation['title']}", styles["Heading2"]))
    story.append(_paragraph(interpretation["explanation"], styles["BodyText"]))
    interp_rows = [["Parameter", "Value", "Selected criterion", "Status", "Interpretation"]]
    for item in interpretation["parameters"]:
        value = "Not available" if item["value"] is None else f"{item['value']} {item['unit']}".strip()
        interp_rows.append([item["parameter"], value, item["limit"], item["status"], item["explanation"]])
    interp_style = [("BACKGROUND",(0,0),(-1,0),TABLE_HEAD),("TEXTCOLOR",(0,0),(-1,0),colors.HexColor(THEME["heading"])),("TEXTCOLOR",(0,1),(-1,-1),PALE),("GRID",(0,0),(-1,-1),.3,GRID),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.HexColor(THEME["card_bg"]),WHITE]),("FONTSIZE",(0,0),(-1,-1),7),("VALIGN",(0,0),(-1,-1),"TOP"),("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5)]
    status_colors = {name: colors.HexColor(value) for name, value in STATUS_COLORS.items()}
    for index, item in enumerate(interpretation["parameters"], start=1):
        interp_style.append(("TEXTCOLOR", (3,index), (3,index), status_colors.get(item["status"], colors.HexColor(THEME["muted_text"]))))
    story.append(Table(wrapped(interp_rows), repeatRows=1, colWidths=[1.45*inch, 1.05*inch, 2.0*inch, .9*inch, 4.2*inch], style=TableStyle(interp_style)))
    story.append(_paragraph(f"Meeting criteria: {interpretation['meeting']}", styles["BodyText"]))
    story.append(_paragraph(f"Requires attention: {interpretation['attention']}", styles["BodyText"]))
    story.append(_paragraph(f"Missing or insufficient: {interpretation['missing']}", styles["BodyText"]))
    story.append(_paragraph(f"Recommended next steps: {interpretation['next_steps']}", styles["BodyText"]))
    story.append(_paragraph(f"Limitations: {interpretation['limitations']}", styles["AquaSmall"]))
    if df.empty:
        story.extend([Spacer(1, 20), _paragraph("No observations are available for this report and filter selection.", styles["Heading2"])])
    else:
        story.append(Spacer(1, 10))
        story.append(_paragraph(f"Observations: {len(df)} | Stations: {df.station.nunique() if 'station' in df else 0}", styles["Heading2"]))
        if "station" in df:
            stations = ", ".join(escape(name) for name in sorted(df.station.dropna().astype(str).unique())[:20])
            story.append(_paragraph(f"Included stations (first 20): {stations or 'unavailable'}", styles["BodyText"]))
        summary = [["Parameter", "Unit", "Average", "Minimum", "Maximum", "Valid", "Missing"]]
        units = {"pH": "", "Temperature (°C)": "°C", "Dissolved Oxygen (mg/L)": "mg/L", "Turbidity (NTU)": "NTU", "Electrical Conductivity (µS/cm)": "µS/cm"}
        for param in params:
            values = pd.to_numeric(df[param], errors="coerce") if param in df else pd.Series(dtype=float)
            valid = values.dropna()
            summary.append([param, units.get(param, ""), f"{valid.mean():.3f}" if len(valid) else "—", f"{valid.min():.3f}" if len(valid) else "—", f"{valid.max():.3f}" if len(valid) else "—", str(len(valid)), str(len(df)-len(valid))])
        table = Table(wrapped(summary), repeatRows=1, colWidths=[2.12*inch, .75*inch, .9*inch, .9*inch, .9*inch, .65*inch, .65*inch])
        table.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), TABLE_HEAD), ("TEXTCOLOR", (0,0), (-1,0), colors.HexColor(THEME["heading"])), ("TEXTCOLOR", (0,1), (-1,-1), PALE), ("GRID", (0,0), (-1,-1), .35, GRID), ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.HexColor(THEME["card_bg"]), WHITE]), ("FONTSIZE", (0,0), (-1,-1), 8), ("VALIGN", (0,0), (-1,-1), "MIDDLE"), ("TOPPADDING", (0,0), (-1,-1), 6), ("BOTTOMPADDING", (0,0), (-1,-1), 6)]))
        story.extend([table, Spacer(1, 12)])
        status_counts = df.get("overall_status", pd.Series(dtype=str)).value_counts()
        story.append(_paragraph("Assessment status counts: " + " | ".join(f"{k}: {v}" for k, v in status_counts.items()), styles["BodyText"]))
        if quality:
            story.append(_paragraph("Data quality: " + " · ".join(f"{k.replace('_',' ')}: {v}" for k, v in quality.items()), styles["AquaSmall"]))
        story.append(_paragraph("Observation detail (up to 50 most recent readings, export the full selection as CSV)", styles["Heading2"]))
        detail = df.sort_values("timestamp").tail(50).reindex(columns=["timestamp", "station", *params])
        story.append(Table(wrapped([detail.columns.tolist()] + detail.fillna("—").values.tolist()),
                           repeatRows=1, colWidths=[115, 126] + [444 / len(params)] * len(params),
                           style=TableStyle([("BACKGROUND", (0,0), (-1,0), TABLE_HEAD),
                                             ("GRID", (0,0), (-1,-1), .3, GRID)])))
        if not alerts and report_type != "Alert summary report":
            story.append(_paragraph("No screening alerts supplied for this selection.", styles["BodyText"]))
        if alerts or report_type == "Alert summary report":
            story.append(_paragraph("Screening alerts", styles["Heading2"]))
            alert_rows = [["Timestamp", "Station", "Parameter", "Status", "Value", "Reason"]]
            story.append(_paragraph(f"{len(alerts or [])} screening flags. Showing up to 100.", styles["AquaSmall"]))
            for a in (alerts or [])[:100]:
                alert_rows.append([str(a.get("timestamp", "")), str(a.get("station", "")), str(a.get("parameter", "")), str(a.get("status", "")), str(a.get("value", "")), str(a.get("reason", ""))])
            if len(alert_rows) == 1:
                story.append(_paragraph("No saved alerts are available for this mode.", styles["BodyText"]))
            else:
                story.append(Table(wrapped(alert_rows), repeatRows=1, colWidths=[1.4*inch, 1.3*inch, 1.6*inch, .8*inch, .6*inch, 3.6*inch], style=TableStyle([("BACKGROUND",(0,0),(-1,0),TABLE_HEAD),("TEXTCOLOR",(0,0),(-1,0),colors.HexColor(THEME["heading"])),("TEXTCOLOR",(0,1),(-1,-1),PALE),("GRID",(0,0),(-1,-1),.3,GRID),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.HexColor(THEME["card_bg"]),WHITE]),("FONTSIZE",(0,0),(-1,-1),7),("VALIGN",(0,0),(-1,-1),"TOP")])))
        if params and params[0] in df:
            parameter = next((p for p in params if p in df and df[p].notna().any()), params[0])
            trend = df[["timestamp", parameter]].copy()
            trend["timestamp"] = pd.to_datetime(trend.timestamp, errors="coerce", utc=True)
            trend[parameter] = pd.to_numeric(trend[parameter], errors="coerce")
            trend = trend.dropna().sort_values("timestamp")
            if not trend.empty:
                trend["month"] = trend.timestamp.dt.strftime("%Y-%m")
                monthly = trend.groupby("month")[parameter].mean().tail(12)
                drawing = Drawing(690, 220)
                drawing.add(String(12, 202, f"Monthly average trend - {parameter}", fontName=FONT_BOLD, fontSize=10, fillColor=CYAN))
                chart = VerticalBarChart()
                chart.x, chart.y, chart.width, chart.height = 55, 30, 610, 155
                chart.data = [tuple(float(value) for value in monthly.values)]
                chart.categoryAxis.categoryNames = monthly.index.tolist()
                chart.categoryAxis.labels.angle = 35
                chart.categoryAxis.labels.fontName = FONT
                chart.categoryAxis.labels.fontSize = 7
                chart.valueAxis.labels.fontName = FONT
                chart.valueAxis.labels.fontSize = 7
                chart.valueAxis.valueMin = min(0, float(monthly.min()))
                chart.valueAxis.valueMax = float(monthly.max()) * 1.1 if float(monthly.max()) > 0 else 1
                chart.valueAxis.valueStep = max((chart.valueAxis.valueMax - chart.valueAxis.valueMin) / 5, .1)
                chart.bars[0].fillColor = CYAN
                drawing.add(chart)
                story.extend([_paragraph("Observed data summary chart", styles["Heading2"]), drawing])
                if df.station.nunique() > 1:
                    story.append(_paragraph("Chart combines selected stations. Choose one station for projections.", styles["AquaSmall"]))
                forecast_rows = [["Forecast horizon", "Estimated timestamp (UTC)", "Estimated value", "Method"]]
                for horizon, hours in (("24 hours", 24), ("7 days", 168), ("30 days", 720)):
                    if df.station.nunique() > 1:
                        break
                    estimates, message = forecast_series(trend, parameter, hours)
                    if hours == 24 or "Warning" in message:
                        story.append(_paragraph(escape(message), styles["AquaSmall"]))
                    if not estimates.empty:
                        endpoint = estimates.iloc[-1]
                        forecast_rows.append([horizon, str(endpoint["timestamp"]), f"{endpoint['forecast']:.3f}", "Linear trend estimate"])
                story.append(_paragraph("Forecast estimates (uncertainty is not quantified)", styles["Heading2"]))
                if len(forecast_rows) == 1 and df.station.nunique() == 1:
                    story.append(_paragraph("Insufficient valid history for forecasts; at least five valid observations are needed.", styles["BodyText"]))
                elif len(forecast_rows) > 1:
                    story.append(Table(wrapped(forecast_rows), repeatRows=1, colWidths=[1.2*inch, 2.8*inch, 1.3*inch, 2*inch], style=TableStyle([("BACKGROUND",(0,0),(-1,0),TABLE_HEAD),("TEXTCOLOR",(0,0),(-1,0),colors.HexColor(THEME["heading"])),("TEXTCOLOR",(0,1),(-1,-1),PALE),("GRID",(0,0),(-1,-1),.3,GRID),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.HexColor(THEME["card_bg"]),WHITE]),("FONTSIZE",(0,0),(-1,-1),8)])))
        if activity:
            story.append(_paragraph("Session activity for this mode (all selections)", styles["Heading2"]))
            activity_rows = [["Agent", "Logged actions"]] + [[str(k), str(v)] for k, v in activity.items()]
            story.append(Table(wrapped(activity_rows), style=TableStyle([("BACKGROUND",(0,0),(-1,0),TABLE_HEAD),("TEXTCOLOR",(0,0),(-1,0),colors.HexColor(THEME["heading"])),("TEXTCOLOR",(0,1),(-1,-1),PALE),("GRID",(0,0),(-1,-1),.3,GRID),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.HexColor(THEME["card_bg"]),WHITE]),("FONTSIZE",(0,0),(-1,-1),8)])))
        if "timestamp" in df:
            latest = pd.to_datetime(df.timestamp, errors="coerce", utc=True).max()
            story.append(Spacer(1, 10))
            story.append(_paragraph(f"Latest included observation timestamp (UTC): {latest if pd.notna(latest) else 'unavailable'}", styles["AquaSmall"]))
    # ReportLab shares dynamic font subset state across documents.
    with _BUILD_LOCK:
        doc.build(story, onFirstPage=_page, onLaterPages=_page)
    return buffer.getvalue()
