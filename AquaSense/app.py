
import json, io, os
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import solara

from aquasense.standards import PARAMETERS, PROFILES
from aquasense.sources import load_sample, load_upload, deduplicate_observations, cpcb_connection_status
from aquasense.engine import overall_status, forecast_series, validate_frame
from aquasense.agents import AquaSenseModel
from aquasense.database import init_db, save_run, read_table, clear_mode
from aquasense.theme import THEME, STATUS_COLORS, PARAMETER_COLORS, css_variables
from aquasense.analytics import DATE_RANGES, filter_observations, monthly_summary, seasonal_summary
from aquasense.interpretation import build_interpretation
from aquasense.reports import generate_pdf_report

init_db()

css = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap');
:root {{ {css_variables()} color-scheme: light; }}
html, body, #root, .solara {{ margin:0 !important; padding:0 !important; background:var(--aqua-app-bg) !important; color:var(--aqua-text) !important; color-scheme:light; font-family:'DM Sans',sans-serif; }}
h1,h2,h3,h4 {{ color:var(--aqua-heading) !important; font-family:'Space Grotesk',sans-serif; }}
p, label, .v-label, .v-card-text {{ color:var(--aqua-text); }}
.v-application, .v-main, .v-container {{ background:var(--aqua-app-bg) !important; color:var(--aqua-text) !important; }}
.v-toolbar, .v-app-bar {{ background:var(--aqua-secondary-bg) !important; color:var(--aqua-text) !important; }}
.v-toolbar .v-btn, .v-toolbar .v-icon, .v-app-bar .v-btn, .v-app-bar .v-icon {{ color:var(--aqua-heading) !important; }}
.v-navigation-drawer {{ background:var(--aqua-sidebar-bg) !important; border-right:1px solid var(--aqua-sidebar-border) !important; color:var(--aqua-text) !important; }}
.v-navigation-drawer .v-btn {{ color:var(--aqua-text) !important; }}
.v-navigation-drawer .v-btn--active {{ background:var(--aqua-active-nav) !important; color:var(--aqua-heading) !important; }}
.v-card, .v-sheet, .v-table, .v-data-table {{ background:var(--aqua-card-bg) !important; color:var(--aqua-text) !important; border-color:var(--aqua-card-border) !important; }}
.v-field, .v-input__control, .v-select__menu, .v-overlay__content, .v-list {{ background:var(--aqua-input-bg) !important; color:var(--aqua-input-text) !important; }}
.v-field {{ border:1px solid var(--aqua-border) !important; border-radius:9px; }}
.v-field__outline__start, .v-field__outline__notch, .v-field__outline__end {{ border-color:var(--aqua-border) !important; }}
.v-btn {{ color:var(--aqua-brand-cyan); }}
.v-btn--variant-elevated, .v-btn--variant-flat {{ color:var(--aqua-button-text) !important; }}
.aqua-card {{ background:var(--aqua-card-bg); color:var(--aqua-text); border:1px solid var(--aqua-card-border); border-radius:16px; padding:18px; margin:8px 0; box-shadow:0 4px 16px #12304a12; }}
.aqua-muted {{ color:var(--aqua-muted-text); }}
.aqua-pill {{ display:inline-block; padding:5px 10px; border-radius:20px; background:var(--aqua-card-alt); color:var(--aqua-deep-turquoise); font-size:12px; }}
.aqua-hero {{ background:linear-gradient(130deg,var(--aqua-card-elevated),var(--aqua-secondary-bg)); border:1px solid var(--aqua-border); border-radius:24px; padding:42px 32px; }}
.aqua-interpretation {{ background:var(--aqua-card-bg); border:1px solid var(--aqua-border); border-left:5px solid var(--aqua-brand-cyan); border-radius:12px; padding:18px; margin:14px 0; }}
.aqua-nav-group {{ color:var(--aqua-muted-text); font-weight:700; letter-spacing:.06em; text-transform:uppercase; margin:14px 0 4px; }}
.landing-page {{ position:relative; box-sizing:border-box; width:100vw; height:100vh; height:100dvh; min-height:540px; overflow:hidden; background:#53C5EB; }}
.landing-art-frame {{ position:absolute; inset:0; width:100%; height:100%; overflow:hidden; background:linear-gradient(180deg,#A5E3FA,#41BCE5 72%,#159DCE); }}
.landing-art-frame img, .landing-art-frame .solara-image {{ display:block; width:100% !important; height:100% !important; max-width:none; object-fit:cover; object-position:center center; }}
.landing-explore {{ position:absolute; z-index:3; left:50%; top:66%; transform:translate(-50%,-50%); }}
.landing-explore .v-btn {{ min-width:178px; min-height:54px; padding:0 34px !important; border:1px solid #BDF7F0 !important; border-radius:999px; background:linear-gradient(110deg,#0784C7,#008F83) !important; color:#FFFFFF !important; font-size:18px; font-weight:800; letter-spacing:.12em; box-shadow:0 8px 28px #063D6580,inset 0 1px 0 #FFFFFF70; transition:transform .18s ease,box-shadow .18s ease,filter .18s ease; }}
.landing-explore:hover {{ transform:translate(-50%,calc(-50% - 3px)); }}
.landing-explore .v-btn:hover {{ filter:brightness(1.08); box-shadow:0 12px 32px #063D65A0,inset 0 1px 0 #FFFFFF80; }}
.landing-explore .v-btn:active {{ transform:scale(.97); }}
.landing-brand-accessible {{ position:absolute; width:1px; height:1px; padding:0; margin:-1px; overflow:hidden; clip:rect(0,0,0,0); white-space:nowrap; border:0; }}
.mode-selection {{ box-sizing:border-box; display:flex; align-items:center; justify-content:center; width:100vw; min-height:100vh; min-height:100dvh; padding:clamp(24px,6vw,88px); background:radial-gradient(ellipse at 50% 0%,#FFFFFF 0%,#EAF7FF 45%,#D2ECFC 100%); color:#12304A; }}
.mode-selection-inner {{ width:min(100%,1040px); margin:0 auto; }}
.mode-selection-heading {{ margin:0 auto 42px; text-align:center; }}
.mode-selection-heading h1 {{ margin:0 0 12px; color:#12304A; font-size:clamp(34px,5vw,58px); letter-spacing:-.035em; }}
.mode-selection-heading p {{ margin:0; color:#405F78; font-size:clamp(17px,2vw,21px); }}
.mode-choice-grid {{ display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:clamp(16px,3vw,30px); }}
.mode-choice-card {{ display:flex !important; width:100%; min-height:265px; padding:0 !important; overflow:hidden; border:1px solid #A9CDE5 !important; border-radius:24px !important; background:#F8FCFF !important; color:#12304A !important; text-align:left; white-space:normal !important; box-shadow:0 14px 40px #17496B18; transition:transform .2s ease,border-color .2s ease,box-shadow .2s ease; }}
.mode-choice-card:hover {{ transform:translateY(-5px); border-color:#0784C7 !important; box-shadow:0 20px 44px #0784C72A; }}
.mode-choice-card:focus-visible, .mode-choice-card.v-btn--active {{ outline:3px solid #0784C7; outline-offset:3px; border-color:#0784C7 !important; }}
.mode-choice-card:active {{ transform:translateY(-1px) scale(.995); }}
.mode-choice-card .v-btn__content {{ display:block; width:100%; height:100%; white-space:normal; }}
.mode-choice-card .solara-markdown {{ height:100%; }}
.mode-choice-card-body {{ display:flex; flex-direction:column; align-items:flex-start; justify-content:center; min-height:265px; padding:clamp(22px,4vw,42px); border-top:6px solid var(--mode-accent); }}
.mode-choice-icon {{ display:grid; place-items:center; width:62px; height:62px; margin-bottom:22px; border-radius:18px; background:color-mix(in srgb,var(--mode-accent) 13%,white); color:var(--mode-accent); font-size:31px; }}
.mode-choice-title {{ margin:0 0 11px; color:#12304A; font-size:clamp(21px,2.4vw,29px); font-weight:800; letter-spacing:.04em; }}
.mode-choice-description {{ margin:0; color:#405F78; font-size:17px; line-height:1.55; }}
.mode-choice-arrow {{ margin-top:22px; color:var(--mode-accent); font-size:14px; font-weight:800; letter-spacing:.08em; }}
@media (max-width:720px) {{ .landing-page {{ min-height:480px; }} .landing-art-frame {{ inset:0 0 auto; height:auto; aspect-ratio:16/9; }} .landing-art-frame img, .landing-art-frame .solara-image {{ width:100% !important; height:auto !important; object-fit:contain; }} .landing-explore {{ top:37.5vw; }} .landing-explore .v-btn {{ min-width:148px; min-height:46px; font-size:15px; }} .mode-selection {{ align-items:flex-start; padding:44px 18px; }} .mode-selection-heading {{ margin-bottom:28px; }} .mode-choice-grid {{ grid-template-columns:1fr; gap:15px; }} .mode-choice-card, .mode-choice-card-body {{ min-height:195px; }} .mode-choice-card-body {{ padding:22px; }} .mode-choice-icon {{ width:50px; height:50px; margin-bottom:14px; font-size:26px; }} }}
</style>
"""

# --------------------------------------------------
# GLOBAL REACTIVE VARIABLES
# --------------------------------------------------

page = solara.reactive("Landing")
profile = solara.reactive("River Water Quality")
mode = solara.reactive("Dataset Mode")

dataset_frame = solara.reactive(None)
dataset_results = solara.reactive([])
dataset_source = solara.reactive("Not loaded")
dataset_loaded = solara.reactive(False)

manual_rows = solara.reactive([])
manual_station = solara.reactive("My Monitoring Point")

manual_values = {
    p: solara.reactive(0.0)
    for p in PARAMETERS
}

custom_rules = solara.reactive({})

sim_status = solara.reactive("Idle")
sim_scenario = solara.reactive("Low dissolved oxygen")
simulation_step = solara.reactive(0)
simulation_playback = solara.reactive([])
sim_result = solara.reactive(None)

sim_custom = {
    p: solara.reactive(0.0)
    for p in PARAMETERS
}

notice = solara.reactive("")

# Analytics reactive variables are global.
# This prevents conditional hook errors during navigation.
analytics_parameter = solara.reactive(PARAMETERS[0])
analytics_horizon = solara.reactive("24 hours")
analytics_date_range = solara.reactive("All available dates")
analytics_stations = solara.reactive(None)
analytics_start = solara.reactive("2026-01-01")
analytics_end = solara.reactive("2026-12-31")
report_type = solara.reactive("Complete mode report")
report_station = solara.reactive("All stations")
report_parameter = solara.reactive("All parameters")


# --------------------------------------------------
# DATA PROCESSING
# --------------------------------------------------

def process_frame(df, source, selected_profile, target_mode):

    valid = df.loc[df.get("timestamp_valid", pd.Series(True, index=df.index)).fillna(False)].copy()
    clean, duplicate_count = deduplicate_observations(valid)

    model = AquaSenseModel(
        selected_profile,
        custom_rules.value
    )

    results = []

    for _, s in clean.iterrows():

        row = s.to_dict()
        row["timestamp"] = str(row["timestamp"])

        result = model.process_observation(row)

        result["overall_status"] = overall_status(
            result["assessment"]
        )

        results.append(result)

    save_run(
        target_mode,
        source,
        selected_profile,
        results,
        model.activity,
        duplicate_count
    )

    return results, model.activity, duplicate_count


# --------------------------------------------------
# DATASET MODE
# --------------------------------------------------

def load_dataset():

    if dataset_loaded.value and dataset_results.value:
        return

    df, src = load_sample()

    results, activity, dup = process_frame(
        df,
        src,
        profile.value,
        "Dataset"
    )

    dataset_frame.value = df
    dataset_results.value = results
    dataset_source.value = src
    dataset_loaded.value = True

    notice.value = (
        f"Processed {len(results)} observations. "
        f"Flagged {dup} duplicate station/timestamp rows."
    )


def reprocess_dataset():

    if dataset_frame.value is not None:

        results, _, dup = process_frame(
            dataset_frame.value,
            dataset_source.value,
            profile.value,
            "Dataset"
        )

        dataset_results.value = results

        notice.value = (
            f"Reprocessed {len(results)} observations; "
            f"{dup} duplicate rows excluded from analysis."
        )


def upload_dataset(file_info):

    try:

        content = file_info["file_obj"].read()

        df, src = load_upload(
            content,
            file_info.get("name", "upload.csv")
        )

        dataset_frame.value = df
        dataset_source.value = src

        results, _, dup = process_frame(
            df,
            src,
            profile.value,
            "Dataset"
        )

        dataset_results.value = results
        dataset_loaded.value = True

        notice.value = (
            f"Uploaded and processed {len(results)} observations; "
            f"{dup} duplicates flagged."
        )

    except Exception as e:

        notice.value = f"Upload failed: {e}"


# --------------------------------------------------
# MANUAL MODE
# --------------------------------------------------

def add_manual():

    row = {
        "station": manual_station.value.strip() or "Manual Station",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **{
            p: v.value
            for p, v in manual_values.items()
        }
    }

    row["record_id"] = (
        "manual-" +
        datetime.now().strftime("%Y%m%d%H%M%S%f")
    )

    model = AquaSenseModel(
        profile.value,
        custom_rules.value
    )

    result = model.process_observation(row)

    result["overall_status"] = overall_status(
        result["assessment"]
    )

    manual_rows.value = manual_rows.value + [result]

    save_run(
        "Manual",
        "Manual Entry",
        profile.value,
        [result],
        model.activity
    )

    notice.value = (
        f"Manual reading processed. "
        f"Overall status: {result['overall_status']}."
    )


# --------------------------------------------------
# NAVIGATION
# --------------------------------------------------

def select_mode(m):

    mode.value = m

    if m == "Dataset Mode":
        load_dataset()

    page.value = "Overview"


def nav_to(p):
    page.value = p


def explore():
    """Move from the website landing screen to mode selection."""
    nav_to("Choose Mode")


def status_color(status):
    return STATUS_COLORS.get(status, "#8b9bb0")


def mode_interpretation(rows=None):
    return build_interpretation(rows if rows is not None else current_results(), profile.value, custom_rules.value)


def render_interpretation(rows=None):
    result = mode_interpretation(rows)
    solara.Markdown(f"""
    <div class="aqua-interpretation">
    <h3>Water Quality Interpretation &amp; Suitability</h3>
    <h2 style="color:{status_color(result['status'])} !important">{result['title']}</h2>
    <p><b>Profile:</b> {result['profile']} &nbsp; <b>Screening status:</b> {result['status']}
    &nbsp; <b>Observations:</b> {result['observation_count']}</p>
    <p>{result['explanation']}</p>
    </div>
    """)
    table = [{"Parameter": item["parameter"], "Value": "Not available" if item["value"] is None else f"{item['value']} {item['unit']}", "Status": item["status"], "Selected criterion": item["limit"], "Interpretation": item["explanation"]} for item in result["parameters"]]
    solara.DataFrame(pd.DataFrame(table), items_per_page=10)
    solara.Markdown(f"**Meeting criteria:** {result['meeting']}\n\n**Requires attention:** {result['attention']}\n\n**Missing or insufficient:** {result['missing']}\n\n**Recommended next steps:** {result['next_steps']}\n\n**Limitations:** {result['limitations']}")


def _apply_chart_theme(fig, title=None):
    fig.update_layout(
        title=title or fig.layout.title.text,
        paper_bgcolor=THEME["card_bg"], plot_bgcolor=THEME["card_bg"],
        font={"color": THEME["text"], "family": "DM Sans, sans-serif"},
        legend={"title": {"font": {"color": THEME["heading"]}}, "font": {"color": THEME["text"]}},
        hoverlabel={"bgcolor": THEME["card_elevated"], "font": {"color": THEME["text"]}},
        margin={"l": 48, "r": 20, "t": 56, "b": 48},
    )
    fig.update_xaxes(color=THEME["axis"], gridcolor=THEME["grid"], zerolinecolor=THEME["grid"])
    fig.update_yaxes(color=THEME["axis"], gridcolor=THEME["grid"], zerolinecolor=THEME["grid"])
    return fig


def build_parameter_figure(frame, parameter):
    if frame is None or frame.empty or parameter not in frame:
        return None
    plot = frame[[column for column in ("timestamp", parameter, "station") if column in frame]].copy()
    plot["timestamp"] = pd.to_datetime(plot["timestamp"], errors="coerce", utc=True)
    plot[parameter] = pd.to_numeric(plot[parameter], errors="coerce")
    plot = plot.dropna(subset=["timestamp", parameter]).sort_values("timestamp")
    if plot.empty:
        return None
    fig = px.line(plot, x="timestamp", y=parameter, color="station" if "station" in plot else None,
                  markers=True, color_discrete_sequence=[PARAMETER_COLORS[parameter]],
                  labels={"timestamp": "Observation timestamp (UTC)", parameter: parameter, "station": "Station"},
                  title=f"{parameter} over time")
    if "station" not in plot or plot.station.nunique() <= 1:
        fig.update_traces(line_color=PARAMETER_COLORS[parameter], name=parameter, showlegend=True)
        fig.update_layout(legend_title_text="Parameter")
    else:
        fig.update_layout(legend_title_text="Station")
    rule = PROFILES[profile.value]["rules"].get(parameter)
    if rule:
        for value in (rule.get("min"), rule.get("max"), rule.get("permissible")):
            if value is not None:
                fig.add_hline(y=value, line_dash="dash", line_color=THEME["muted_text"], annotation_text=f"Criterion {value}")
    return _apply_chart_theme(fig)


def parameter_trend_explanation(frame, parameter):
    values = pd.to_numeric(frame.get(parameter, pd.Series(dtype=float)), errors="coerce").dropna()
    count = len(values)
    if count < 2:
        return f"The filtered selection contains {count} valid filtered reading(s); at least two are needed to describe a trend."
    delta = values.iloc[-1] - values.iloc[0]
    direction = "increasing" if delta > 0 else "decreasing" if delta < 0 else "stable"
    return f"The filtered observations show an {direction} pattern across {count} valid filtered readings. This is descriptive and does not establish a cause."


# --------------------------------------------------
# COMMON UI COMPONENTS
# --------------------------------------------------

def card(title, value, subtitle=""):

    solara.Markdown(
        f'''
        <div class="aqua-card">
            <div class="aqua-muted">{title}</div>
            <h2 style="margin:6px 0;color:{THEME['heading']}">
                {value}
            </h2>
            <div class="aqua-muted">{subtitle}</div>
        </div>
        '''
    )


def heading(title, subtitle=""):

    solara.Markdown(f"## {title}")

    if subtitle:
        solara.Markdown(
            f'<div class="aqua-muted">{subtitle}</div>'
        )


# --------------------------------------------------
# LANDING PAGE
# --------------------------------------------------

def render_landing():
    hero_path = Path(__file__).resolve().parent / "assets" / "aquasense-landing-hero.png"
    if not hero_path.is_file():
        solara.Error(f"Landing artwork is missing: {hero_path}")
        return

    with solara.Div(classes=["landing-page"]):
        solara.Markdown('<h1 class="landing-brand-accessible">AquaSense &mdash; Monitor &bull; Analyze &bull; Protect</h1>')
        with solara.Div(classes=["landing-art-frame"]):
            solara.Image(hero_path, width="100%", classes=["landing-hero-art"])
            with solara.Div(classes=["landing-explore"]):
                solara.Button("EXPLORE", on_click=explore, color="primary", classes=["landing-explore-button"])


# --------------------------------------------------
# MODE SELECTION
# --------------------------------------------------
def render_mode_choice():
    with solara.Div(classes=["mode-selection"]):
        with solara.Div(classes=["mode-selection-inner"]):
            solara.Markdown('''<header class="mode-selection-heading"><h1>Welcome to AquaSense</h1><p>Choose how you want to monitor water quality.</p></header>''')
            with solara.Div(classes=["mode-choice-grid"]):
                dataset_card = solara.Markdown('''<div class="mode-choice-card-body"><span class="mode-choice-icon" aria-hidden="true">&#9673;</span><h2 class="mode-choice-title">DATASET MODE</h2><p class="mode-choice-description">Explore and analyse water-quality datasets.</p><span class="mode-choice-arrow">SELECT DATASET MODE&nbsp; &rarr;</span></div>''')
                solara.Button(label="", children=[dataset_card], on_click=lambda: select_mode("Dataset Mode"), classes=["mode-choice-card"], style={"--mode-accent": "#0784C7"}, block=True)

                user_card = solara.Markdown('''<div class="mode-choice-card-body"><span class="mode-choice-icon" aria-hidden="true">&#9998;</span><h2 class="mode-choice-title">USER MODE</h2><p class="mode-choice-description">Enter readings and monitor water quality manually.</p><span class="mode-choice-arrow">SELECT USER MODE&nbsp; &rarr;</span></div>''')
                solara.Button(label="", children=[user_card], on_click=lambda: select_mode("Manual Mode"), classes=["mode-choice-card"], style={"--mode-accent": "#008F83"}, block=True)

def current_results():

    if mode.value == "Dataset Mode":
        return dataset_results.value

    return manual_rows.value


# --------------------------------------------------
# SIDEBAR
# --------------------------------------------------

def render_sidebar():

    with solara.Sidebar():

        solara.Markdown("## 💧 AquaSense")

        solara.Markdown(
            '<span class="aqua-muted">'
            'Smarter Water. Better Decisions.'
            '</span>'
        )

        solara.Select(
            label="Assessment profile",
            value=profile,
            values=list(PROFILES.keys())
        )

        solara.Markdown("---")

        groups = {
            "Workspace": ["Overview", "Live Monitoring", "Station Comparison"],
            "Intelligence": ["Analytics & Trends", "Agent Network"],
            "Operations": ["Alerts & Notifications", "Simulation Controls"],
            "Data & Reporting": ["Reports & Exports", "Data Source"],
        }
        for group, items in groups.items():
            solara.Markdown(f'<div class="aqua-nav-group">{group}</div>')
            for item in items:
                solara.Button(item, on_click=lambda item=item: nav_to(item), text=(page.value != item),
                              color="primary" if page.value == item else "default", block=True)

        solara.Markdown("---")

        solara.Button(
            "Change Mode",
            on_click=lambda: nav_to("Choose Mode"),
            text=True
        )

        solara.Button(
            "Landing Page",
            on_click=lambda: nav_to("Landing"),
            text=True
        )


# --------------------------------------------------
# OVERVIEW
# --------------------------------------------------

def render_overview():

    heading(
        f"{mode.value} — Overview",
        "Five-parameter monitoring through a transparent MESA pipeline."
    )

    rows = current_results()

    if not rows:

        solara.Warning("No processed readings yet.")

        if mode.value == "Dataset Mode":

            solara.Button(
                "Load and process dataset",
                on_click=load_dataset
            )

        return

    render_interpretation(rows)

    df = pd.DataFrame(rows)

    counts = pd.Series(
        [r["overall_status"] for r in rows]
    ).value_counts().to_dict()

    with solara.Columns([1, 1, 1, 1]):

        card(
            "Observations processed",
            str(len(rows)),
            dataset_source.value if mode.value == "Dataset Mode" else "Manual entries"
        )

        card(
            "Good",
            str(counts.get("Good", 0)),
            "Overall status"
        )

        card(
            "Moderate",
            str(counts.get("Moderate", 0)),
            "Overall status"
        )

        card(
            "Critical",
            str(counts.get("Critical", 0)),
            "Overall status"
        )

    solara.Markdown("### Latest observations")

    view = df[
        ["station", "timestamp", "overall_status"] + PARAMETERS
    ].tail(15)

    solara.DataFrame(view, items_per_page=10)

    if mode.value == "Dataset Mode":

        solara.Button(
            "Reprocess Dataset",
            on_click=reprocess_dataset,
            color="primary"
        )


# --------------------------------------------------
# LIVE MONITORING
# --------------------------------------------------

def render_live():

    heading(
        "Live Monitoring",
        "Latest available observations. Dashboard refresh does not imply a new sensor measurement."
    )

    rows = current_results()

    if not rows:

        solara.Warning("No observations available.")
        return

    render_interpretation(rows)

    df = pd.DataFrame(rows).sort_values("timestamp")

    solara.Markdown(
        f"**Latest observation timestamp:** {df.iloc[-1]['timestamp']}"
    )

    solara.Markdown(
        f"**Source:** {dataset_source.value if mode.value == 'Dataset Mode' else 'Manual Entry'}"
    )

    solara.DataFrame(
        df.tail(30)[
            ["station", "timestamp", "overall_status"] + PARAMETERS
        ],
        items_per_page=10
    )


# --------------------------------------------------
# STATION COMPARISON
# --------------------------------------------------

def render_station_comparison():

    heading(
        "Station Comparison",
        "Station names are derived from the selected dataset or manual records."
    )

    rows = current_results()

    if not rows:
        return

    df = pd.DataFrame(rows)

    if mode.value == "Dataset Mode":

        coords = (
            df.dropna(subset=["latitude", "longitude"])
            if "latitude" in df
            else pd.DataFrame()
        )

        if not coords.empty:

            fig = px.scatter_mapbox(
                coords.drop_duplicates("station"),
                lat="latitude",
                lon="longitude",
                hover_name="station",
                color="overall_status",
                color_discrete_map=STATUS_COLORS,
                zoom=3,
                height=480
            )

            fig.update_layout(
                mapbox_style="open-street-map",
                paper_bgcolor=THEME["card_bg"],
                font_color=THEME["text"],
                margin=dict(l=0, r=0, t=0, b=0)
            )
            _apply_chart_theme(fig)

            solara.FigurePlotly(fig)

        else:

            solara.Info(
                "No valid station coordinates are available, "
                "so stations cannot be plotted on the map. "
                "No locations are guessed."
            )

    else:

        solara.Info(
            "Manual Mode map is optional. A station appears on the map "
            "only when valid coordinates are supplied in a future "
            "manual-location extension."
        )

    summary = (
        df.groupby("station")[PARAMETERS]
        .mean(numeric_only=True)
        .reset_index()
    )

    solara.DataFrame(summary)


# --------------------------------------------------
# ANALYTICS AND TRENDS
# --------------------------------------------------

def render_analytics():

    heading(
        "Analytics & Trends",
        "Historical summaries and non-ML statistical forecasts."
    )

    rows = current_results()

    if not rows:
        return

    df = pd.DataFrame(rows)
    station_values = sorted(df.station.dropna().astype(str).unique()) if "station" in df else []
    if analytics_stations.value is None or any(item not in station_values for item in analytics_stations.value):
        analytics_stations.value = station_values
    solara.Select("Date range", value=analytics_date_range, values=DATE_RANGES)
    if station_values:
        solara.SelectMultiple("Stations", values=station_values, all_values=analytics_stations.value,
                              on_value=lambda selected: setattr(analytics_stations, "value", selected))
    if analytics_date_range.value == "Custom date range":
        solara.InputText("Start date (YYYY-MM-DD)", value=analytics_start)
        solara.InputText("End date (YYYY-MM-DD)", value=analytics_end)
    try:
        df = filter_observations(df, analytics_date_range.value, analytics_stations.value,
                                 analytics_start.value if analytics_date_range.value == "Custom date range" else None,
                                 analytics_end.value if analytics_date_range.value == "Custom date range" else None)
    except ValueError as error:
        solara.Warning(str(error))
        return
    solara.Markdown(f"Showing **{len(df)}** filtered observations from **{df.station.nunique() if 'station' in df else 0}** station(s).")

    solara.Select(
        "Parameter",
        value=analytics_parameter,
        values=PARAMETERS
    )

    if not df.empty:
        fig = build_parameter_figure(df, analytics_parameter.value)
        if fig is not None:
            solara.Markdown(parameter_trend_explanation(df, analytics_parameter.value))
        solara.FigurePlotly(fig)
    else:
        solara.Info("No observations match the selected filters.")

    solara.Markdown("### Parameter statistics")

    if not df.empty:
        solara.DataFrame(df[PARAMETERS].describe().round(3))
        solara.Markdown("### Monthly summaries")
        monthly = monthly_summary(df)
        solara.DataFrame(monthly, items_per_page=12)
        solara.Markdown("### Seasonal summary")
        seasonal = seasonal_summary(df, analytics_parameter.value)
        solara.DataFrame(seasonal, items_per_page=12)

    solara.Markdown("### Forecasts")

    solara.Select(
        "Forecast horizon",
        value=analytics_horizon,
        values=["24 hours", "7 days", "30 days"]
    )

    hours = {
        "24 hours": 24,
        "7 days": 168,
        "30 days": 720
    }[analytics_horizon.value]

    forecast, message = forecast_series(
        df.assign(
            timestamp=pd.to_datetime(
                df["timestamp"],
                utc=True
            )
        ),
        analytics_parameter.value,
        hours
    )

    solara.Markdown(message)

    if not forecast.empty:

        f = px.line(
            forecast,
            x="timestamp",
            y="forecast",
            title="Estimated future trend"
        )

        _apply_chart_theme(f)
        solara.FigurePlotly(f)


# --------------------------------------------------
# AGENT NETWORK
# --------------------------------------------------

def render_agents():

    heading(
        "Agent Network",
        "The four agents below are actual Mesa Agent instances used by the processing pipeline."
    )

    rows = current_results()

    activity = read_table(
        """
        SELECT timestamp,agent,action,record_id
        FROM agent_activity
        WHERE mode=?
        ORDER BY id DESC
        LIMIT 250
        """,
        (
            "Dataset" if mode.value == "Dataset Mode" else "Manual",
        )
    )

    agents = [
        "Sensor Agent",
        "Data Agent",
        "Analysis Agent",
        "Alert Agent"
    ]

    with solara.Columns([1, 1, 1, 1]):

        for name in agents:

            n = sum(
                1 for a in activity
                if a["agent"] == name
            )

            solara.Markdown(
                f'''
                <div class="aqua-card">
                    <h3>{name}</h3>
                    <div class="aqua-pill">Pipeline agent</div>
                    <h2>{n}</h2>
                    <span class="aqua-muted">logged actions</span>
                </div>
                '''
            )

    solara.Markdown("### Agent activity flow")

    solara.Markdown(
        "`Sensor Agent` → `Data Agent` → "
        "`Analysis Agent` → `Alert Agent`"
    )

    solara.DataFrame(
        pd.DataFrame(activity),
        items_per_page=15
    )


# --------------------------------------------------
# ALERTS
# --------------------------------------------------

def render_alerts():

    heading(
        "Alerts & Notifications",
        "Alerts are generated by explicit rule checks, not machine learning."
    )

    rows = current_results()

    alerts = []

    for r in rows:

        for a in r.get("alerts", []):

            alerts.append({
                "station": r.get("station"),
                "timestamp": r.get("timestamp"),
                **a
            })

    if alerts:

        solara.DataFrame(
            pd.DataFrame(alerts),
            items_per_page=15
        )

    else:

        solara.Success(
            "No Moderate or Critical alerts in the currently loaded records."
        )

    saved = read_table(
        """
        SELECT id,station,timestamp,parameter,status,value,
        reason,acknowledged,resolved
        FROM alerts
        WHERE mode=?
        ORDER BY id DESC
        LIMIT 300
        """,
        (
            "Dataset" if mode.value == "Dataset Mode" else "Manual",
        )
    )

    if saved:

        solara.Markdown("### Saved alert history")

        solara.DataFrame(
            pd.DataFrame(saved),
            items_per_page=15
        )


# --------------------------------------------------
# SIMULATION CONTROLS
# --------------------------------------------------

SIMULATION_PRESETS = {
    "Low dissolved oxygen": [7.2, 28, 2.0, 3.0, 450],
    "High turbidity": [7.1, 27, 6.0, 18.0, 500],
    "Acidic pH": [5.2, 29, 6.5, 2.0, 420],
    "High conductivity": [7.3, 30, 6.0, 4.0, 2200],
    "Multiple abnormal parameters": [5.0, 34, 1.8, 20.0, 2400],
}


def process_simulation(scenario, selected_profile=None):
    values = SIMULATION_PRESETS[scenario]
    row = {"station": f"SIMULATED: {scenario}", "timestamp": datetime.now(timezone.utc).isoformat(), "record_id": f"simulation-{datetime.now(timezone.utc).timestamp()}"}
    row.update(dict(zip(PARAMETERS, values)))
    model = AquaSenseModel(selected_profile or profile.value, custom_rules.value)
    result = model.process_observation(row)
    result["overall_status"] = overall_status(result["assessment"])
    save_run("Simulation", f"Scenario: {scenario}", selected_profile or profile.value, [result], model.activity)
    return result


def simulation_action(action):
    if action == "Reset":
        simulation_step.value = 0
        simulation_playback.value = []
        sim_result.value = None
        sim_status.value = "Idle"
        return None
    if action == "Pause":
        sim_status.value = "Paused"
        return sim_result.value
    if action not in ("Start", "Resume", "Single step"):
        raise ValueError(f"Unknown simulation action: {action}")
    result = process_simulation(sim_scenario.value, profile.value)
    simulation_step.value += 1
    simulation_playback.value = simulation_playback.value + [result]
    sim_result.value = result
    sim_status.value = "Running" if action in ("Start", "Resume") else "Step complete"
    return result


def create_export_files(rows, source):
    frame = pd.DataFrame(rows or [])
    columns = ["station", "timestamp", "overall_status", "source"] + PARAMETERS
    for column in columns:
        if column not in frame:
            frame[column] = source if column == "source" else None
    frame["source"] = source
    csv_data = frame[columns].to_csv(index=False).encode("utf-8")
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        frame[columns].to_excel(writer, index=False, sheet_name="Observations")
    return csv_data, buffer.getvalue()

def render_simulation():

    heading(
        "Simulation Controls",
        "Experiments are synthetic and are kept separate from Dataset and Manual records."
    )

    solara.Select(
        "Predefined scenario",
        value=sim_scenario,
        values=[
            "Low dissolved oxygen",
            "High turbidity",
            "Acidic pH",
            "High conductivity",
            "Multiple abnormal parameters"
        ]
    )

    solara.Markdown("### Scenario values")

    values = SIMULATION_PRESETS[sim_scenario.value]

    solara.Markdown(
        "| Parameter | Scenario value |\n"
        "|---|---:|\n" +
        "\n".join(
            f"| {p} | {v} |"
            for p, v in zip(PARAMETERS, values)
        )
    )

    solara.Button(
        "Start",
        on_click=lambda: simulation_action("Start"),
        color="primary"
    )
    solara.Button("Pause", on_click=lambda: simulation_action("Pause"))
    solara.Button("Resume", on_click=lambda: simulation_action("Resume"))
    solara.Button("Single step", on_click=lambda: simulation_action("Single step"))
    solara.Button("Reset controls", on_click=lambda: simulation_action("Reset"))
    solara.Markdown(f"**Simulation step:** {simulation_step.value}")
    if sim_result.value:
        render_interpretation([sim_result.value])

    solara.Markdown(
        f"**Last simulation status:** {sim_status.value}"
    )


# --------------------------------------------------
# REPORTS AND EXPORTS
# --------------------------------------------------

def render_reports():

    heading(
        "Reports & Exports",
        "Complete mode-specific reports and data exports."
    )

    rows = current_results()
    solara.Select("Report type", value=report_type, values=["Complete mode report", "Station-wise report", "Parameter-wise report", "Alert summary report", "Analytics and trends report"])

    if not rows:

        solara.Warning("No data to export yet.")
        return

    df = pd.DataFrame(rows)

    export_df = df[
        ["station", "timestamp", "overall_status"] + PARAMETERS
    ]

    csv_bytes = export_df.to_csv(
        index=False
    ).encode("utf-8")

    solara.FileDownload(
        data=csv_bytes,
        filename=(
            f"aquasense_{mode.value.lower().replace(' ', '_')}.csv"
        ),
        label="Download complete CSV"
    )

    buffer = io.BytesIO()

    with pd.ExcelWriter(
        buffer,
        engine="openpyxl"
    ) as writer:

        export_df.to_excel(
            writer,
            index=False,
            sheet_name="Observations"
        )

    solara.FileDownload(
        data=buffer.getvalue(),
        filename=(
            f"aquasense_{mode.value.lower().replace(' ', '_')}.xlsx"
        ),
        label="Download complete Excel"
    )

    solara.Markdown("### Report contents")

    solara.Markdown(
        "- Five parameter readings and overall status\n"
        "- Station and timestamp details\n"
        "- Mode and source identity\n"
        "- Historical observations currently loaded"
    )

    stations = ["All stations"] + sorted(df.station.dropna().astype(str).unique().tolist()) if "station" in df else ["All stations"]
    filters = {}
    if report_type.value == "Station-wise report":
        solara.Select("Station", value=report_station, values=stations)
        filters["station"] = report_station.value
    if report_type.value == "Parameter-wise report":
        solara.Select("Parameter", value=report_parameter, values=["All parameters"] + PARAMETERS)
        filters["parameter"] = report_parameter.value
    app_mode = "Dataset" if mode.value == "Dataset Mode" else "Manual"
    alerts = read_table("SELECT station,timestamp,parameter,status,value,reason FROM alerts WHERE mode=? ORDER BY id DESC", (app_mode,))
    activity_rows = read_table("SELECT agent,COUNT(*) AS count FROM agent_activity WHERE mode=? GROUP BY agent", (app_mode,))
    activity = {item["agent"]: item["count"] for item in activity_rows}
    interpretation_rows = rows
    if report_type.value == "Station-wise report" and report_station.value != "All stations":
        interpretation_rows = [row for row in rows if row.get("station") == report_station.value]
    interpretation = build_interpretation(interpretation_rows, profile.value, custom_rules.value)
    pdf = generate_pdf_report(
        rows, report_type=report_type.value, mode=mode.value, profile=profile.value,
        source=dataset_source.value if mode.value == "Dataset Mode" else "Manual Entry",
        alerts=alerts, activity=activity, quality={"observations": len(rows)},
        filters=filters, interpretation=interpretation,
    )
    solara.FileDownload(data=pdf, filename=f"aquasense_{mode.value.lower().replace(' ', '_')}_{report_type.value.lower().replace(' ', '_')}.pdf", label="Download PDF report")


# --------------------------------------------------
# DATA SOURCE
# --------------------------------------------------

def render_source():

    heading(
        "Data Source & Quality",
        "AquaSense distinguishes source identity from the processing results."
    )

    status = cpcb_connection_status()

    solara.Markdown(
        f"**CPCB dashboard:** [{status['url']}]({status['url']})"
    )

    solara.Warning(status["status"])

    solara.Markdown(
        f"**Current Dataset Mode source:** {dataset_source.value}"
    )

    solara.Markdown(
        "**Sample data:** synthetic, generated only to demonstrate the application."
    )

    solara.Markdown(
        "**Observation frequency:** actual CPCB RTWQMS readings are generally hourly. "
        "Refreshing this interface does not create new measurements."
    )

    solara.Markdown("### Upload CSV or Excel")

    solara.Markdown(
        "Required columns: `station`, `timestamp`, and the five parameter "
        "column names exactly as shown in the Manual Mode form. "
        "Optional: `latitude`, `longitude`."
    )

    try:

        solara.FileDrop(
            label="Drop CSV or Excel file here",
            on_file=upload_dataset
        )

    except Exception:

        solara.Info(
            "If file-drop is unavailable in your Solara version, "
            "place the file in the data folder and use the source adapter "
            "in aquasense/sources.py."
        )

    solara.Markdown("### Data-quality rules")

    solara.Markdown(
        "- Missing values remain missing and are excluded from calculations that require them.\n"
        "- Duplicate station/timestamp rows are flagged; the first row is used in analysis.\n"
        "- Original uploaded files are not modified."
    )


# --------------------------------------------------
# MANUAL MODE PAGE
# --------------------------------------------------

def render_manual():

    heading(
        "User Mode",
        "Enter one observation. It is processed immediately and saved to the separate Manual history."
    )

    solara.InputText(
        "Station / location name",
        value=manual_station
    )

    solara.Markdown("### Five parameter values")

    for p in PARAMETERS:

        solara.InputFloat(
            p,
            value=manual_values[p]
        )

    solara.Button(
        "Process and save reading",
        on_click=add_manual,
        color="primary"
    )

    if manual_rows.value:

        latest = manual_rows.value[-1]
        render_interpretation(manual_rows.value)

        solara.Markdown(
            f"### Latest result — {latest['overall_status']}"
        )

        for p, res in latest["assessment"].items():

            solara.Markdown(
                f"- **{p}:** "
                f"{res['value'] if res['value'] is not None else 'N/A'} "
                f"— {res['status']} — {res['explanation']}"
            )

        solara.Markdown("### Manual history")

        solara.DataFrame(
            pd.DataFrame([
                {
                    k: r.get(k)
                    for k in [
                        "station",
                        "timestamp",
                        "overall_status"
                    ] + PARAMETERS
                }
                for r in manual_rows.value
            ]),
            items_per_page=10
        )


# --------------------------------------------------
# MAIN APPLICATION PAGE
# --------------------------------------------------

@solara.component
def Layout(children=[]):
    """Use a standalone shell on Landing and the normal dashboard shell elsewhere."""
    if page.value in ("Landing", "Choose Mode"):
        return children[0] if children else solara.Div()
    return solara.AppLayout(children=children, toolbar_dark=False, color=None)

@solara.component
def Page():

    solara.Markdown(css)

    if page.value == "Landing":

        render_landing()
        return

    if page.value == "Choose Mode":

        render_mode_choice()
        return

    render_sidebar()

    if (
        mode.value == "Manual Mode"
        and page.value in (
            "Overview",
            "Live Monitoring",
            "Station Comparison",
            "Analytics & Trends",
            "Agent Network",
            "Alerts & Notifications",
            "Reports & Exports"
        )
    ):

        if page.value == "Overview":

            render_manual()

        elif page.value == "Live Monitoring":

            render_live()

        elif page.value == "Station Comparison":

            render_station_comparison()

        elif page.value == "Analytics & Trends":

            render_analytics()

        elif page.value == "Agent Network":

            render_agents()

        elif page.value == "Alerts & Notifications":

            render_alerts()

        elif page.value == "Reports & Exports":

            render_reports()

    else:

        routes = {
            "Overview": render_overview,
            "Live Monitoring": render_live,
            "Station Comparison": render_station_comparison,
            "Analytics & Trends": render_analytics,
            "Agent Network": render_agents,
            "Alerts & Notifications": render_alerts,
            "Simulation Controls": render_simulation,
            "Reports & Exports": render_reports,
            "Data Source": render_source,
        }

        routes.get(
            page.value,
            render_overview
        )()

    if notice.value:

        solara.Info(notice.value)


app = Page
