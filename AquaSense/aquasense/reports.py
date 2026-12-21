"""PDF report builder. Inputs are already mode-scoped by the application."""
from datetime import datetime, timezone
from io import BytesIO
from html import escape

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.graphics.shapes import Drawing, String
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont, TTFError

from .standards import PARAMETERS
from .engine import forecast_series
from .interpretation import build_interpretation
from .theme import THEME, STATUS_COLORS

CYAN = colors.HexColor(THEME["brand_cyan"])
TABLE_HEAD = colors.HexColor(THEME["card_alt"])
PALE = colors.HexColor(THEME["text"])
WHITE = colors.HexColor(THEME["card_elevated"])
GRID = colors.HexColor(THEME["border"])
FONT = "Helvetica"
FONT_BOLD = "Helvetica-Bold"
try:
    # Arial is present on Windows and covers the units used by AquaSense.
    pdfmetrics.registerFont(TTFont("AquaSans", r"C:\Windows\Fonts\arial.ttf"))
    pdfmetrics.registerFont(TTFont("AquaSans-Bold", r"C:\Windows\Fonts\arialbd.ttf"))
    FONT, FONT_BOLD = "AquaSans", "AquaSans-Bold"
except (OSError, TTFError):
    pass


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
        return [[Paragraph(escape(str(cell)), styles["AquaSmall"]) for cell in row] for row in table]

    story = [Paragraph("AquaSense", styles["AquaTitle"]), Paragraph("Smarter Water. Better Decisions.", styles["Heading2"]), Paragraph(report_type, styles["Heading1"]), Spacer(1, 8)]
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    story.append(Paragraph(f"Generated: {generated} | Mode: {mode} | Assessment profile: {profile}", styles["BodyText"]))
    source_type = "synthetic sample/demo observations" if "Sample" in source else "uploaded observations (source not independently authenticated)" if "Upload" in source or "CPCB" in source else "manually entered observations" if "Manual" in source or "Entry" in source else "provided observations; measurement origin is not verified"
    story.append(Paragraph(f"Source: {escape(source)} | Source type: {source_type}", styles["BodyText"]))
    if filters.get("date_range"):
        story.append(Paragraph(f"Date filter: {filters['date_range']}", styles["BodyText"]))
    story.append(Spacer(1, 8))
    story.append(Paragraph("Method: four Mesa agents validate observations, apply profile rules and flag exceptions. "
                           "References: CPCB designated best use Class B (pH and dissolved oxygen), BIS IS 10500:2012 "
                           "Table 1 (pH and turbidity). The 5 NTU allowance applies only without an alternate source. "
                           "The overall interpretation uses all applicable criteria, even in a parameter detail report.",
                           styles["AquaSmall"]))
    story.append(Paragraph("Water Quality Interpretation &amp; Suitability", styles["Heading1"]))
    status_color = colors.HexColor(STATUS_COLORS.get(interpretation["status"], THEME["muted_text"]))
    story.append(Paragraph(f"<font color='{status_color.hexval()}'><b>{interpretation['status']}</b></font> - {interpretation['title']}", styles["Heading2"]))
    story.append(Paragraph(interpretation["explanation"], styles["BodyText"]))
    interp_rows = [["Parameter", "Value", "Selected criterion", "Status", "Interpretation"]]
    for item in interpretation["parameters"]:
        value = "Not available" if item["value"] is None else f"{item['value']} {item['unit']}".strip()
        interp_rows.append([item["parameter"], value, item["limit"], item["status"], item["explanation"]])
    interp_style = [("BACKGROUND",(0,0),(-1,0),TABLE_HEAD),("TEXTCOLOR",(0,0),(-1,0),colors.HexColor(THEME["heading"])),("TEXTCOLOR",(0,1),(-1,-1),PALE),("GRID",(0,0),(-1,-1),.3,GRID),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.HexColor(THEME["card_bg"]),WHITE]),("FONTSIZE",(0,0),(-1,-1),7),("VALIGN",(0,0),(-1,-1),"TOP"),("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5)]
    status_colors = {name: colors.HexColor(value) for name, value in STATUS_COLORS.items()}
    for index, item in enumerate(interpretation["parameters"], start=1):
        interp_style.append(("TEXTCOLOR", (3,index), (3,index), status_colors.get(item["status"], colors.HexColor(THEME["muted_text"]))))
    story.append(Table(wrapped(interp_rows), repeatRows=1, colWidths=[1.45*inch, 1.05*inch, 2.0*inch, .9*inch, 4.2*inch], style=TableStyle(interp_style)))
    story.append(Paragraph(f"Meeting criteria: {interpretation['meeting']}", styles["BodyText"]))
    story.append(Paragraph(f"Requires attention: {interpretation['attention']}", styles["BodyText"]))
    story.append(Paragraph(f"Missing or insufficient: {interpretation['missing']}", styles["BodyText"]))
    story.append(Paragraph(f"Recommended next steps: {interpretation['next_steps']}", styles["BodyText"]))
    story.append(Paragraph(f"Limitations: {interpretation['limitations']}", styles["AquaSmall"]))
    if df.empty:
        story.extend([Spacer(1, 20), Paragraph("No observations are available for this report and filter selection.", styles["Heading2"])])
    else:
        story.append(Spacer(1, 10))
        story.append(Paragraph(f"Observations: {len(df)} | Stations: {df.station.nunique() if 'station' in df else 0}", styles["Heading2"]))
        if "station" in df:
            stations = ", ".join(escape(name) for name in sorted(df.station.dropna().astype(str).unique())[:20])
            story.append(Paragraph(f"Included stations (first 20): {stations or 'unavailable'}", styles["BodyText"]))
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
        story.append(Paragraph("Assessment status counts: " + " | ".join(f"{k}: {v}" for k, v in status_counts.items()), styles["BodyText"]))
        if quality:
            story.append(Paragraph("Data quality: " + " · ".join(f"{k.replace('_',' ')}: {v}" for k, v in quality.items()), styles["AquaSmall"]))
        story.append(Paragraph("Observation detail (up to 50 most recent readings, export the full selection as CSV)", styles["Heading2"]))
        detail = df.sort_values("timestamp").tail(50).reindex(columns=["timestamp", "station", *params])
        story.append(Table(wrapped([detail.columns.tolist()] + detail.fillna("—").values.tolist()),
                           repeatRows=1, colWidths=[115, 126] + [444 / len(params)] * len(params),
                           style=TableStyle([("BACKGROUND", (0,0), (-1,0), TABLE_HEAD),
                                             ("GRID", (0,0), (-1,-1), .3, GRID)])))
        if not alerts and report_type != "Alert summary report":
            story.append(Paragraph("No screening alerts supplied for this selection.", styles["BodyText"]))
        if alerts or report_type == "Alert summary report":
            story.append(Paragraph("Screening alerts", styles["Heading2"]))
            alert_rows = [["Timestamp", "Station", "Parameter", "Status", "Value", "Reason"]]
            story.append(Paragraph(f"{len(alerts or [])} screening flags. Showing up to 100.", styles["AquaSmall"]))
            for a in (alerts or [])[:100]:
                alert_rows.append([str(a.get("timestamp", "")), str(a.get("station", "")), str(a.get("parameter", "")), str(a.get("status", "")), str(a.get("value", "")), str(a.get("reason", ""))])
            if len(alert_rows) == 1:
                story.append(Paragraph("No saved alerts are available for this mode.", styles["BodyText"]))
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
                story.extend([Paragraph("Observed data summary chart", styles["Heading2"]), drawing])
                if df.station.nunique() > 1:
                    story.append(Paragraph("Chart combines selected stations. Choose one station for projections.", styles["AquaSmall"]))
                forecast_rows = [["Forecast horizon", "Estimated timestamp (UTC)", "Estimated value", "Method"]]
                for horizon, hours in (("24 hours", 24), ("7 days", 168), ("30 days", 720)):
                    if df.station.nunique() > 1:
                        break
                    estimates, message = forecast_series(trend, parameter, hours)
                    if hours == 24 or "Warning" in message:
                        story.append(Paragraph(escape(message), styles["AquaSmall"]))
                    if not estimates.empty:
                        endpoint = estimates.iloc[-1]
                        forecast_rows.append([horizon, str(endpoint["timestamp"]), f"{endpoint['forecast']:.3f}", "Linear trend estimate"])
                story.append(Paragraph("Forecast estimates (uncertainty is not quantified)", styles["Heading2"]))
                if len(forecast_rows) == 1 and df.station.nunique() == 1:
                    story.append(Paragraph("Insufficient valid history for forecasts; at least five valid observations are needed.", styles["BodyText"]))
                elif len(forecast_rows) > 1:
                    story.append(Table(forecast_rows, repeatRows=1, colWidths=[1.2*inch, 2.8*inch, 1.3*inch, 2*inch], style=TableStyle([("BACKGROUND",(0,0),(-1,0),TABLE_HEAD),("TEXTCOLOR",(0,0),(-1,0),colors.HexColor(THEME["heading"])),("TEXTCOLOR",(0,1),(-1,-1),PALE),("GRID",(0,0),(-1,-1),.3,GRID),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.HexColor(THEME["card_bg"]),WHITE]),("FONTSIZE",(0,0),(-1,-1),8)])))
        if activity:
            story.append(Paragraph("Session activity for this mode (all selections)", styles["Heading2"]))
            activity_rows = [["Agent", "Logged actions"]] + [[str(k), str(v)] for k, v in activity.items()]
            story.append(Table(activity_rows, style=TableStyle([("BACKGROUND",(0,0),(-1,0),TABLE_HEAD),("TEXTCOLOR",(0,0),(-1,0),colors.HexColor(THEME["heading"])),("TEXTCOLOR",(0,1),(-1,-1),PALE),("GRID",(0,0),(-1,-1),.3,GRID),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.HexColor(THEME["card_bg"]),WHITE]),("FONTSIZE",(0,0),(-1,-1),8)])))
        if "timestamp" in df:
            latest = pd.to_datetime(df.timestamp, errors="coerce", utc=True).max()
            story.append(Spacer(1, 10))
            story.append(Paragraph(f"Latest included observation timestamp (UTC): {latest if pd.notna(latest) else 'unavailable'}", styles["AquaSmall"]))
    doc.build(story, onFirstPage=_page, onLaterPages=_page)
    return buffer.getvalue()
