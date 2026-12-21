"""Landing page only. Previewing a dataset never saves a run."""
from base64 import b64encode
from html import escape
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from .agents import AquaSenseModel
from .analytics import filter_observations
from .engine import overall_status
from .interpretation import build_interpretation
from .sources import load_sample, spreadsheet_frame
from .standards import PARAMETERS, PROFILES
from .theme import STATUS_COLORS

COLORS = ["#047ccc", "#e07628", "#009886", "#805ace", "#238548"]
SHORT = ["pH", "Temp", "DO", "Turbidity", "EC"]
PATHS = {
    "drop": "M12 2Q4 11 4 14a8 8 0 0 0 16 0Q20 11 12 2Z M8 14q0 3 4 4",
    "pulse": "M2 12h5l3-9 4 18 3-9h5",
    "network": "M9 3h6v5H9z M3 16h6v5H3z M15 16h6v5h-6z M12 8v4H6v4 M12 12h6v4",
    "chart": "M3 3v18h18 M6 15l5-6 4 3 6-8",
    "leaf": "M5 19C-1 5 15 7 21 2Q23 23 5 19L2 22 M5 19l10-9",
    "flask": "M8 3h8 M10 3v7L3 21h18l-7-11V3 M8 14h8",
    "temp": "M9 13V5a3 3 0 0 1 6 0v8a5 5 0 1 1-6 0 M12 9v9 M18 6h3 M18 10h2",
    "air": "M3 15a6 6 0 1 0 12 0a6 6 0 1 0-12 0 M14 6a3 3 0 1 0 6 0a3 3 0 1 0-6 0 M19 16h1",
    "waves": "M2 7q5-4 10 0t10 0 M2 12q5-4 10 0t10 0 M2 17q5-4 10 0t10 0",
    "bolt": "M14 2 4 14h7l-1 8 10-13h-7Z",
    "data": "M4 6a8 3 0 1 0 16 0a8 3 0 1 0-16 0v12a8 3 0 0 0 16 0V6 M4 12a8 3 0 0 0 16 0",
    "bell": "M3 18h18l-2-4v-4a7 7 0 0 0-14 0v4z M10 21h4 M12 2v1",
    "file": "M5 2h9l5 5v15H5z M14 2v6h5 M9 12h6 M9 16h6",
}


def icon(name):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="{PATHS[name]}"/></svg>'
    encoded = b64encode(svg.replace("currentColor", "black").encode()).decode()
    return f'<span class="glyph" style="mask:url(data:image/svg+xml;base64,{encoded}) center/contain no-repeat">&#8203;</span>'


def preview():
    state = st.session_state
    if state.dataset_results:
        rows, source = state.dataset_results, state.dataset_source
    else:
        frame, source = load_sample()
        model = AquaSenseModel(state.selected_profile, state.custom_rules)
        rows = [model.process_observation(row) for row in frame.to_dict("records")]
    data = filter_observations(pd.DataFrame(rows))
    latest = data.iloc[-1]
    station = data[data.station == latest.station]
    result = build_interpretation([latest.to_dict()], state.selected_profile, state.custom_rules)
    alerts = [(row.timestamp, alert) for row in data.itertuples() for alert in row.alerts]
    return source, station, result, alerts, data


def trends(frame, build_figure, compact=False):
    fig = go.Figure()
    for name, label, color in zip(PARAMETERS, SHORT, COLORS):
        series = build_figure(frame, name)
        if series is None:
            continue
        trace = series.data[0]
        values = pd.Series(trace.y, dtype=float)
        spread = values.max() - values.min()
        scaled = (values - values.min()) / spread if spread else [0.5] * len(values)
        fig.add_scatter(x=trace.x, y=scaled, customdata=trace.y, name=label,
                        mode="lines+markers", marker_size=3, line=dict(color=color, width=2),
                        hovertemplate=name + ": %{customdata}<extra></extra>")
    fig.update_layout(
        height=185 if compact else 252, margin=dict(l=42, r=15, t=10, b=40 if compact else 80),
        paper_bgcolor="white", plot_bgcolor="white", hovermode="x unified",
        font=dict(size=11, color="#42617b"), showlegend=True,
        legend=dict(font_size=11, x=1.01, y=1) if compact else dict(orientation="h", y=-0.18, font_size=11),
        xaxis=dict(type="date", nticks=4, tickformat="%d %b<br>%H:%M", hoverformat="%d %b %Y %H:%M UTC"),
        yaxis=dict(tickformat=".0%", gridcolor="#e1eff5", dtick=.25),
    )
    st.plotly_chart(fig, theme=None, key=f"home_chart_{compact}", config={"displayModeBar": False})


def blocks(title, items, kind, anchor):
    cards = ""
    for i, (symbol, name, description) in enumerate(items):
        color = COLORS[[0, 2, 3, 1][i]] if kind == "flow" else COLORS[i]
        cards += f'<article style="--accent:{color}"><i>{icon(symbol)}</i><strong>{name}</strong>{description}</article>'
    st.html(f'<section id="{anchor}"><h2>{title}</h2><div class="tiles {kind}">{cards}</div></section>')


@st.dialog("AquaSense demo")
def demo():
    frame, source = load_sample()
    st.caption(f"{source} · Synthetic observations")
    station = st.selectbox("Choose a demo station", frame.station.unique())
    readings = filter_observations(frame, stations=[station])
    index = st.slider("Step through observations", 1, len(readings), len(readings))
    row = readings.iloc[index - 1].to_dict()
    state = st.session_state
    record = AquaSenseModel(state.selected_profile, state.custom_rules).process_observation(row)
    result = build_interpretation([record], state.selected_profile, state.custom_rules)
    st.write(str(row["timestamp"]))
    st.dataframe(readings.iloc[[index - 1]][PARAMETERS], hide_index=True)
    st.write(result["title"], result["explanation"])
    st.caption("The agents validate each reading, apply the selected profile and flag Moderate or Critical results.")


def metric_strip(frame):
    cards = ""
    for i, (name, symbol) in enumerate(zip(PARAMETERS, ["drop", "temp", "air", "waves", "bolt"])):
        series = pd.to_numeric(frame[name], errors="coerce").tail(14)
        value = series.iloc[-1]
        display = f"{value:g}" if pd.notna(value) else "—"
        diff = series.diff().iloc[-1]
        delta = f'<small>{diff:+.2f}</small>' if pd.notna(diff) else ""
        color = "#008fff" if i % 2 else "#00b4a6"
        span = series.max() - series.min()
        points = " ".join(f"{j*7},{30-26*(v-series.min())/(span or 1):.2f}"
                          for j, v in enumerate(series) if pd.notna(v))
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 92 35"><polyline fill="none" stroke="{color}" stroke-width="1.6" points="{points}"/></svg>'
        spark = b64encode(svg.encode()).decode()
        cards += f"""<div title="Change from previous observation" style="--tone:{color}">
            <strong>{icon(symbol)}{name}</strong><b>{display}</b>{delta}
            <img alt="" src="data:image/svg+xml;base64,{spark}"></div>"""
    st.html(f'<div class="strip">{cards}</div>')


def analytics_preview(frame, build_figure):
    with st.container(horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
        st.html(f'<strong>{icon("chart")} Analytics Preview</strong>', width="content")
        period = st.segmented_control("Trend period", ["1H", "6H", "24H", "7D", "30D"],
                                      default="30D", label_visibility="collapsed")
    hours = {"1H": 1, "6H": 6, "24H": 24, "7D": 168, "30D": 720}[period or "30D"]
    cutoff = frame.timestamp.max().value - hours * 3_600_000_000_000
    subset = frame[frame.timestamp.map(lambda t: t.value >= cutoff)]
    st.html("<b>Water-Quality Trends</b> · scaled per parameter (constant series at 50%)")
    trends(subset, build_figure, True)
    st.html("<b>pH change from previous reading</b>")
    changes = pd.to_numeric(subset["pH"], errors="coerce").diff()
    if changes.notna().any():
        fig = go.Figure(go.Bar(x=subset.timestamp, y=changes,
                        marker_color=["#08c5a3" if n >= 0 else "#78ceff" for n in changes]))
        fig.update_layout(height=105, margin=dict(l=30, r=10, t=4, b=25),
                          plot_bgcolor="white", font_size=10, xaxis=dict(nticks=6, tickformat="%d %b"),
                          yaxis=dict(gridcolor="#e0edf6", nticks=4))
        st.plotly_chart(fig, theme=None, config={"displayModeBar": False})
    else:
        st.caption("Select a longer period to compare readings.")


def render_home(ensure_dataset_loaded, build_figure):
    state = st.session_state

    def navigate(page=None):
        if page:
            ensure_dataset_loaded()
            state.selected_mode = "Dataset Mode"
            state.selected_page = page
            state.stage = "dashboard"
        else:
            state.stage = "mode_selection"

    def action(label, key, page=None, primary=False, symbol=None):
        st.button(label, key=key, type="primary" if primary else "secondary",
                  icon=f":material/{symbol}:" if symbol else None, on_click=navigate, args=(page,))

    lake = Path(__file__).parents[1] / "assets" / "homepage-lake.png"
    st.html(Path(__file__).with_name("homepage.css"))
    brand = f'<div class="brand">{icon("drop")}<div>Aqua<span>Sense</span></div></div>'
    source, frame, result, alerts, data = preview()
    latest = frame.iloc[-1]
    status = result["status"]
    badge = f'<span class="rating" style="color:{STATUS_COLORS.get(status, "#48617a")}">● {escape(status)}</span>'
    stamp = f'{escape(str(latest.station))} · {latest.timestamp:%d %b %Y, %H:%M} UTC'
    summary = ""
    for param, short, color in zip(PARAMETERS, SHORT, COLORS):
        value = latest[param]
        display = f"{value:g}" if pd.notna(value) else "—"
        summary += f'<div class="reading"><span style="color:{color}">●</span> {param}<b>{display}</b></div>'

    with st.container(key="aquaHome"):
        with st.container(horizontal=True, vertical_alignment="center", key="homeNav"):
            st.html(f'<div id="home">{brand}<small>Academic Water-Quality Monitoring Platform</small></div>', width="content")
            action("Overview", "homeOverview", "Overview", symbol="home")
            action("Live Monitoring", "homeLive", "Live Monitoring", symbol="monitor_heart")
            action("Analytics", "homeAnalytics", "Analytics & Trends", symbol="bar_chart")
            action("Agent Network", "homeNetwork", "Agent Network", symbol="hub")
            action("Alerts", "homeAlerts", "Alerts & Notifications", symbol="notifications")
            action("Reports", "homeReports", "Reports & Exports", symbol="description")
            action("Data Source", "homeData", "Data Source", symbol="database")

        with st.container(key="homeHero"):
            with st.container(key="homeLake"):
                st.image(str(lake), width="stretch", alt="")
            st.html("""<h1>Smarter Water. <span>Better Decisions.</span></h1>
                <div class="intro">Rule-based water-quality monitoring and multi-agent assessment<br>
                for reliable, explainable water insights.</div>""")
            with st.container(horizontal=True):
                action("Open Dashboard", "homeStart", primary=True, symbol="space_dashboard")
                action("Explore Analytics", "homeExplore", "Analytics & Trends", symbol="bar_chart")
            st.html(f"""<div class="heroFacts"><span>{icon("bolt")}{escape(source)}</span> <em></em>
                <span>{icon("network")}Multi-Agent Assessment</span> <em></em><span>{icon("bell")}Rule-Based Alerts</span></div>""")

        metric_strip(frame)
        with st.container(key="homeGrid"):
            left, right = st.columns([40, 60], gap="small")
            with left, st.container(key="homeGraph"):
                analytics_preview(frame, build_figure)
            with right:
                network, notices = st.columns([55, 45], gap="small")
                with network, st.container(key="homeAgents"):
                    st.html(f"""<strong>{icon("network")} Mesa Agent Network <small>4 Agents (Mesa)</small></strong>
                        A multi-agent system for collaborative water-quality assessment.""")
                    blocks("", [
                        ("waves", "Sensor Agent", "Receives source readings"),
                        ("data", "Data Agent", "Validates numeric fields"),
                        ("chart", "Analysis Agent", "Applies rule-based assessment"),
                        ("bell", "Alert Agent", "Generates alerts"),
                    ], "flow", "workflow")
                with notices, st.container(key="homeNotices"):
                    with st.container(horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
                        st.html(f'<strong>{icon("bell")} Recent Alerts</strong>', width="content")
                        action("View All →", "homeAll", "Alerts & Notifications")
                    for date, alert in reversed(alerts[-3:]):
                        st.html(f"""<div class="notice">{icon("bell")}<div><b>{escape(alert['parameter'])}</b>
                            <br>{escape(alert['status'])} · {alert['value']}</div><time>{date:%d %b %Y}</time></div>""")
                    if not alerts:
                        st.caption("No Moderate or Critical alerts in this dataset.")
                with st.container(key="homeTools"):
                    st.html(f'<strong>{icon("data")} Data &amp; Reporting</strong>Access, download and generate reports from the selected dataset.')
                    with st.container(horizontal=True, key="homeActions"):
                        action("View Data", "homeView", "Live Monitoring", symbol="table_chart")
                        export = data.copy()
                        if "overall_status" not in export:
                            export["overall_status"] = export.assessment.map(overall_status)
                        columns = ["station", "timestamp", "overall_status", *PARAMETERS]
                        st.download_button("Export (CSV)", spreadsheet_frame(export[columns], source, state.selected_profile).to_csv(index=False).encode("utf8"),
                                           "aquasense_dataset.csv", "text/csv", icon=":material/download:")
                        action("Generate Report", "homeGenerate", "Reports & Exports", symbol="description")
                        action("Upload Data", "homeUpload", "Data Source", symbol="upload_file")

        st.html(f'<center>{escape(source)} · {stamp} · Changes compare consecutive readings. Alerts cover all stations.</center>')
        with st.container(horizontal=True, horizontal_alignment="center"):
            action("Try AquaSense Now →", "homeTry", primary=True)
            if st.button("Watch Demo", icon=":material/play_circle:"):
                demo()

        blocks("Why AquaSense", [
            ("pulse", "Comprehensive Monitoring", "Compare five indicators across stations and dates."),
            ("network", "Multi-Agent Intelligence", "Follow each reading through four rule-based agents."),
            ("chart", "Actionable Insights", "Trace alerts to the criteria behind them."),
            ("leaf", "Environmental Impact", "Identify changes that deserve field investigation."),
        ], "why", "features")
        rules = PROFILES[state.selected_profile]["rules"]
        details = ["Acidity or alkalinity", "Heat in the water", "Oxygen available to aquatic life",
                   "Cloudiness from suspended particles", "Ability to conduct current through dissolved ions"]
        blocks("Five Core Parameters", [
            (symbol, name, f'{text}<small>{escape((rules[name] or {}).get("label", "No profile limit"))}</small>')
            for symbol, name, text in zip(["flask", "temp", "air", "waves", "bolt"], PARAMETERS, details)
        ], "parameters", "parameters")
        st.html(f'<h2>Live Insights</h2><center>{escape(source)} · {stamp} · Latest available observation</center>')
        with st.container(key="homeInsights"):
            a, b, c = st.columns([1.3, 1, 1])
            with a, st.container(key="homeTrend"):
                st.html("<strong>Parameter Trends</strong>Each line spans its own minimum to maximum. Hover for measurements.")
                trends(frame, build_figure)
            with b, st.container(key="homeSummary"):
                st.html(f"<strong>Parameter Summary</strong>{summary}")
            with c, st.container(key="homeRating"):
                st.html(f"""<strong>Water-Quality Interpretation</strong>{badge}
                    <p>{escape(result['explanation'])}</p>{escape(result['limitations'])}""")

        recent = "No screening flags in this dataset."
        if alerts:
            date, alert = alerts[-1]
            recent = f"{date:%d %b %Y} · {escape(alert['parameter'])} · {escape(alert['status'])}"
        for col, (symbol, heading, text, label, page) in zip(st.columns(3), [
            ("bell", "Alerts", f"{len(alerts)} screening flags (including resolved)<br>{recent}", "View Alerts", "Alerts & Notifications"),
            ("file", "Reports", "Generate a PDF with assessments, trends and screening limitations.", "Generate Report", "Reports & Exports"),
            ("data", "Datasets / Upload", "Dataset Mode supports CSV, XLS and XLSX observation files.", "Upload Data", "Data Source"),
        ]):
            with col, st.container(key=f"home_{symbol}"):
                st.html(f'<div class="operation">{icon(symbol)}<strong>{heading}</strong>{text}</div>')
                action(label + " →", f"open_{symbol}", page)

        with st.container(key="homeFooter"):
            st.html(f"""{brand}Rule-based water-quality screening · {escape(state.selected_profile)}
                <p>{escape(PROFILES[state.selected_profile]['description'])}</p>
                Sample/Demo Data is synthetic. No connected sensors or automatic CPCB feed.
                Results are indicative and do not constitute certification.
                <nav><a href="#home">Home</a><a href="#parameters">Parameters</a><a href="#workflow">Methodology</a></nav>""")
            action("EXPLORE AQUASENSE", "landing_explore_button")
