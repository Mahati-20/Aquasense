"""AquaSense — Complete Streamlit Application.

Migrated from Solara while preserving 100% of the backend Mesa agents,
SQLite database, interpretation engine, analytics, alerts, simulation,
and PDF reports.
"""

import base64
import io
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# AquaSense backend imports
from aquasense.standards import PARAMETERS, PROFILES
from aquasense.sources import load_sample, load_upload, deduplicate_observations, cpcb_connection_status
from aquasense.engine import assess_observation, overall_status, forecast_series, validate_frame
from aquasense.agents import AquaSenseModel
from aquasense.database import init_db, save_run, read_table, load_observations, update_alert
from aquasense.theme import THEME, STATUS_COLORS, STATUS_SURFACES, PARAMETER_COLORS, AGENT_COLORS, css_variables
from aquasense.analytics import DATE_RANGES, filter_observations, monthly_summary, seasonal_summary
from aquasense.interpretation import build_interpretation
from aquasense.reports import generate_pdf_report

# Initialize database schema safely without modifying existing records
init_db()

# --------------------------------------------------
# STREAMLIT PAGE CONFIGURATION
# --------------------------------------------------
st.set_page_config(
    page_title="AquaSense — Smarter Water. Better Decisions.",
    page_icon="💧",
    layout="wide",
    initial_sidebar_state="expanded",
)

ROOT_DIR = Path(__file__).resolve().parent
HERO_PATH = ROOT_DIR / "assets" / "aquasense-landing-hero.png"

# Harmonious palette for multi-station comparison charts
STATION_PALETTE = ["#0784C7", "#008F83", "#00A6C7", "#197A45", "#8057B5", "#C08300", "#D45B3F", "#43B9D8"]

# --------------------------------------------------
# SESSION STATE INITIALIZATION
# --------------------------------------------------
if "stage" not in st.session_state:
    st.session_state.stage = "landing"  # "landing" | "mode_selection" | "dashboard"

if "selected_mode" not in st.session_state:
    st.session_state.selected_mode = "Dataset Mode"  # "Dataset Mode" | "User Mode"

if "selected_profile" not in st.session_state:
    st.session_state.selected_profile = "River Water Quality"

if "selected_page" not in st.session_state:
    st.session_state.selected_page = "Overview"

if "dataset_frame" not in st.session_state:
    st.session_state.dataset_frame = None

if "dataset_results" not in st.session_state:
    st.session_state.dataset_results = []

if "dataset_source" not in st.session_state:
    st.session_state.dataset_source = "Not loaded"

if "dataset_loaded" not in st.session_state:
    st.session_state.dataset_loaded = False

if "user_rows" not in st.session_state:
    # Initialize from existing database records if present
    existing_manual = load_observations("Manual")
    if existing_manual:
        recovered = []
        for row in existing_manual:
            payload = dict(row["payload"])
            # Ensure full assessment is populated for recovered records
            if not isinstance(payload.get("assessment"), dict):
                payload["assessment"] = assess_observation(
                    payload, st.session_state.selected_profile, {}
                )
                payload["overall_status"] = overall_status(payload["assessment"])
            recovered.append(payload)
        st.session_state.user_rows = recovered
    else:
        st.session_state.user_rows = []

if "manual_station" not in st.session_state:
    st.session_state.manual_station = "My Monitoring Point"

if "custom_rules" not in st.session_state:
    st.session_state.custom_rules = {}

if "sim_scenario" not in st.session_state:
    st.session_state.sim_scenario = "Low dissolved oxygen"

if "sim_status" not in st.session_state:
    st.session_state.sim_status = "Idle"

if "sim_step" not in st.session_state:
    st.session_state.sim_step = 0

if "sim_playback" not in st.session_state:
    st.session_state.sim_playback = []

if "sim_result" not in st.session_state:
    st.session_state.sim_result = None

if "notice" not in st.session_state:
    st.session_state.notice = None

if "last_uploaded_file_id" not in st.session_state:
    st.session_state.last_uploaded_file_id = None


# --------------------------------------------------
# THEME & CSS INJECTION
# --------------------------------------------------
def inject_custom_css():
    hide_sidebar_css = ""
    if st.session_state.stage in ("landing", "mode_selection"):
        hide_sidebar_css = """
        [data-testid="stSidebar"],
        [data-testid="stSidebarCollapsedControl"],
        section[data-testid="stSidebar"],
        div[data-testid="stSidebarCollapseButton"] {
            display: none !important;
            visibility: hidden !important;
            width: 0 !important;
            min-width: 0 !important;
        }
        .main .block-container {
            max-width: 100% !important;
            padding-top: 1rem !important;
            padding-left: 1.5rem !important;
            padding-right: 1.5rem !important;
            padding-bottom: 2rem !important;
        }
        """
    else:
        hide_sidebar_css = """
        [data-testid="stSidebar"] {
            display: block !important;
            visibility: visible !important;
            background-color: #C6E3FA !important;
            border-right: 1px solid #98C3E5 !important;
        }
        .main .block-container {
            max-width: 1380px !important;
            padding-top: 1.5rem !important;
            padding-left: 2rem !important;
            padding-right: 2rem !important;
            padding-bottom: 3rem !important;
        }
        """

    css = f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700;800&display=swap');
    
    :root {{
        {css_variables()}
    }}

    /* Global base */
    html, body, [data-testid="stAppViewContainer"] {{
        background-color: #DCEEFF !important;
        color: #12304A !important;
        font-family: 'DM Sans', -apple-system, BlinkMacSystemFont, sans-serif;
    }}

    header[data-testid="stHeader"] {{
        background: transparent !important;
    }}

    h1, h2, h3, h4, h5, h6 {{
        color: #12304A !important;
        font-family: 'Space Grotesk', sans-serif !important;
        letter-spacing: -0.02em;
    }}

    p, span, label, div {{
        color: #12304A;
    }}

    /* Hide sidebar in Stage 1 & Stage 2 */
    {hide_sidebar_css}

    /* Cards */
    .aqua-card {{
        background: #F4FAFF;
        color: #12304A;
        border: 1px solid #B4D5EF;
        border-radius: 16px;
        padding: 20px 24px;
        margin: 12px 0 18px 0;
        box-shadow: 0 4px 18px rgba(18, 48, 74, 0.06);
    }}

    .aqua-kpi-card {{
        background: #FFFFFF;
        border: 1px solid #B4D5EF;
        border-radius: 14px;
        padding: 16px 20px;
        text-align: center;
        box-shadow: 0 4px 14px rgba(18, 48, 74, 0.05);
        margin-bottom: 12px;
        transition: transform 0.15s ease, box-shadow 0.15s ease;
    }}
    .aqua-kpi-card:hover {{
        transform: translateY(-2px);
        box-shadow: 0 6px 20px rgba(7, 132, 199, 0.12);
    }}
    .aqua-kpi-title {{
        color: #58748B;
        font-size: 13px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        margin-bottom: 4px;
    }}
    .aqua-kpi-val {{
        color: #0784C7;
        font-size: 34px;
        font-weight: 800;
        font-family: 'Space Grotesk', sans-serif;
        margin: 4px 0;
    }}
    .aqua-kpi-sub {{
        color: #405F78;
        font-size: 12px;
    }}

    /* Interpretation box */
    .aqua-interpretation {{
        background: #F4FAFF;
        border: 1px solid #91BCE0;
        border-left: 6px solid #0784C7;
        border-radius: 14px;
        padding: 20px 26px;
        margin: 16px 0 22px 0;
        box-shadow: 0 4px 18px rgba(18, 48, 74, 0.06);
    }}

    /* Badges */
    .status-badge {{
        display: inline-block;
        padding: 4px 14px;
        border-radius: 999px;
        font-weight: 700;
        font-size: 13px;
        letter-spacing: 0.02em;
    }}
    .status-badge-good {{
        background-color: #DDF3E7;
        color: #197A45;
        border: 1px solid #91D0A8;
    }}
    .status-badge-moderate {{
        background-color: #FFF0D6;
        color: #9A5B00;
        border: 1px solid #E9BD6D;
    }}
    .status-badge-critical {{
        background-color: #FDE3E7;
        color: #C42F43;
        border: 1px solid #E99BA6;
    }}
    .status-badge-insufficient, .status-badge-not-rated {{
        background-color: #E7EEF4;
        color: #60788D;
        border: 1px solid #B6C5D1;
    }}

    /* Pipeline Agents */
    .pipeline-step {{
        display: inline-block;
        padding: 8px 16px;
        background: #FFFFFF;
        border: 1px solid #0784C7;
        border-radius: 12px;
        color: #0784C7;
        font-weight: 700;
        font-size: 14px;
        margin: 4px 6px;
    }}
    .pipeline-arrow {{
        color: #008F83;
        font-size: 18px;
        font-weight: 900;
    }}

    /* Buttons styling */
    div.stButton > button {{
        border-radius: 10px;
        font-weight: 600;
        transition: all 0.18s ease;
        border: 1px solid #91BCE0;
    }}
    div.stButton > button:hover {{
        border-color: #0784C7;
        box-shadow: 0 4px 12px rgba(7, 132, 199, 0.18);
    }}

    /* Landing explore button */
    .landing-explore-btn > button,
    button[key="landing_explore_button"],
    div[data-testid="stButton"] > button:has(div:contains("EXPLORE")) {{
        min-height: 56px !important;
        background: linear-gradient(110deg, #0784C7, #008F83) !important;
        color: #FFFFFF !important;
        font-size: 20px !important;
        font-weight: 800 !important;
        letter-spacing: 0.12em !important;
        border-radius: 999px !important;
        border: 2px solid #BDF7F0 !important;
        box-shadow: 0 8px 28px rgba(6, 61, 101, 0.45) !important;
        padding: 0 40px !important;
    }}
    div[data-testid="stButton"] > button:has(div:contains("EXPLORE")):hover {{
        filter: brightness(1.08);
        transform: translateY(-2px);
        box-shadow: 0 12px 32px rgba(6, 61, 101, 0.6) !important;
    }}

    /* Mode selection card styling */
    .mode-card {{
        background: #F8FCFF;
        border: 2px solid #A9CDE5;
        border-radius: 22px;
        padding: 32px 28px;
        text-align: center;
        box-shadow: 0 10px 30px rgba(18, 48, 74, 0.08);
        transition: all 0.2s ease;
        height: 100%;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
    }}
    .mode-card:hover {{
        transform: translateY(-4px);
        border-color: #0784C7;
        box-shadow: 0 16px 40px rgba(7, 132, 199, 0.2);
    }}
    .mode-icon {{
        font-size: 44px;
        line-height: 1;
        margin-bottom: 16px;
    }}

    /* Sidebar nav buttons */
    .sidebar-brand {{
        text-align: left;
        padding-bottom: 10px;
        border-bottom: 1px solid #98C3E5;
        margin-bottom: 16px;
    }}
    .sidebar-nav-header {{
        color: #58748B;
        font-size: 11px;
        font-weight: 800;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        margin-top: 14px;
        margin-bottom: 4px;
    }}
    .sidebar-mode-badge {{
        display: inline-block;
        padding: 3px 10px;
        border-radius: 12px;
        background: #A9D8F7;
        color: #12304A;
        font-weight: 700;
        font-size: 11px;
        letter-spacing: 0.04em;
        margin-top: 4px;
    }}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)


# --------------------------------------------------
# BACKEND INTEGRATION HELPERS
# --------------------------------------------------
def process_frame_internal(df, source, selected_profile, target_mode):
    """Run data through the 4-agent Mesa pipeline and persist deduplicated run."""
    valid = df.loc[df.get("timestamp_valid", pd.Series(True, index=df.index)).fillna(False)].copy()
    clean, duplicate_count = deduplicate_observations(valid)

    model = AquaSenseModel(selected_profile, st.session_state.custom_rules)
    results = []
    for _, s in clean.iterrows():
        row = s.to_dict()
        row["timestamp"] = str(row["timestamp"])
        result = model.process_observation(row)
        result["overall_status"] = overall_status(result["assessment"])
        results.append(result)

    save_run(target_mode, source, selected_profile, results, model.activity, duplicate_count)
    return results, model.activity, duplicate_count


def ensure_dataset_loaded():
    """Load sample dataset if dataset has not been processed yet."""
    if not st.session_state.dataset_loaded or not st.session_state.dataset_results:
        df, src = load_sample()
        results, activity, dup = process_frame_internal(
            df, src, st.session_state.selected_profile, "Dataset"
        )
        st.session_state.dataset_frame = df
        st.session_state.dataset_results = results
        st.session_state.dataset_source = src
        st.session_state.dataset_loaded = True


def reprocess_current_dataset():
    """Re-evaluate the currently loaded dataset with selected profile rules."""
    if st.session_state.dataset_frame is not None:
        results, _, dup = process_frame_internal(
            st.session_state.dataset_frame,
            st.session_state.dataset_source,
            st.session_state.selected_profile,
            "Dataset",
        )
        st.session_state.dataset_results = results
        st.session_state.notice = f"Reprocessed {len(results)} observations under {st.session_state.selected_profile}; {dup} duplicate rows excluded."


def reprocess_user_rows():
    """Re-evaluate all manual readings in User Mode when profile changes."""
    if st.session_state.user_rows:
        updated = []
        for r in st.session_state.user_rows:
            row_dict = dict(r)
            row_dict["assessment"] = assess_observation(
                row_dict, st.session_state.selected_profile, st.session_state.custom_rules
            )
            row_dict["overall_status"] = overall_status(row_dict["assessment"])
            updated.append(row_dict)
        st.session_state.user_rows = updated
        st.session_state.notice = f"User Mode readings re-assessed under {st.session_state.selected_profile}."


def add_user_reading(station_name, param_dict):
    """Add a manual reading, process via Mesa pipeline, and save to SQLite."""
    row = {
        "station": station_name.strip() or "Manual Station",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **param_dict,
    }
    row["record_id"] = "manual-" + datetime.now().strftime("%Y%m%d%H%M%S%f")

    model = AquaSenseModel(st.session_state.selected_profile, st.session_state.custom_rules)
    result = model.process_observation(row)
    result["overall_status"] = overall_status(result["assessment"])

    st.session_state.user_rows = st.session_state.user_rows + [result]
    save_run("Manual", "Manual Entry", st.session_state.selected_profile, [result], model.activity)
    st.session_state.notice = f"Manual observation recorded for station '{row['station']}'. Status: {result['overall_status']}."


def get_current_mode_results():
    """Return active observation results for currently selected mode."""
    if st.session_state.selected_mode == "Dataset Mode":
        ensure_dataset_loaded()
        return st.session_state.dataset_results

    # For User Mode, guarantee that all rows have a computed assessment
    for r in st.session_state.user_rows:
        if not isinstance(r.get("assessment"), dict):
            r["assessment"] = assess_observation(
                r, st.session_state.selected_profile, st.session_state.custom_rules
            )
            r["overall_status"] = overall_status(r["assessment"])
    return st.session_state.user_rows


def apply_chart_theme(fig, title=None):
    """Apply AquaSense light-blue theme styling to Plotly figures."""
    fig.update_layout(
        title=title or (fig.layout.title.text if fig.layout.title else ""),
        paper_bgcolor=THEME["card_bg"],
        plot_bgcolor="#FFFFFF",
        font={"color": THEME["text"], "family": "DM Sans, sans-serif"},
        legend={"title": {"font": {"color": THEME["heading"]}}, "font": {"color": THEME["text"]}},
        hoverlabel={"bgcolor": THEME["card_elevated"], "font": {"color": THEME["text"]}},
        margin={"l": 48, "r": 24, "t": 56, "b": 48},
    )
    fig.update_xaxes(color=THEME["axis"], gridcolor=THEME["grid"], zerolinecolor=THEME["grid"])
    fig.update_yaxes(color=THEME["axis"], gridcolor=THEME["grid"], zerolinecolor=THEME["grid"])
    return fig


def build_parameter_figure(frame, parameter):
    """Build standardized Plotly line trend figure with threshold criterion lines."""
    if frame is None or frame.empty or parameter not in frame:
        return None
    plot = frame[[col for col in ("timestamp", parameter, "station") if col in frame]].copy()
    plot["timestamp"] = pd.to_datetime(plot["timestamp"], errors="coerce", utc=True)
    plot[parameter] = pd.to_numeric(plot[parameter], errors="coerce")
    plot = plot.dropna(subset=["timestamp", parameter]).sort_values("timestamp")
    if plot.empty:
        return None

    num_stations = plot["station"].nunique() if "station" in plot else 0
    if num_stations > 1:
        fig = px.line(
            plot,
            x="timestamp",
            y=parameter,
            color="station",
            markers=True,
            color_discrete_sequence=STATION_PALETTE,
            labels={"timestamp": "Observation timestamp (UTC)", parameter: parameter, "station": "Station"},
            title=f"{parameter} over time across stations",
        )
        fig.update_layout(legend_title_text="Station")
    else:
        fig = px.line(
            plot,
            x="timestamp",
            y=parameter,
            markers=True,
            labels={"timestamp": "Observation timestamp (UTC)", parameter: parameter},
            title=f"{parameter} over time",
        )
        fig.update_traces(line_color=PARAMETER_COLORS.get(parameter, THEME["brand_cyan"]), name=parameter, showlegend=True)
        fig.update_layout(legend_title_text="Parameter")

    rule = PROFILES[st.session_state.selected_profile]["rules"].get(parameter)
    if rule:
        for val in (rule.get("min"), rule.get("max"), rule.get("permissible")):
            if val is not None:
                fig.add_hline(y=val, line_dash="dash", line_color=THEME["muted_text"], annotation_text=f"Criterion {val}")
    return apply_chart_theme(fig)


def render_interpretation_card(rows):
    """Render plain-language assessment and regulatory interpretation."""
    if not rows:
        st.info("No observation records available to assess.")
        return

    result = build_interpretation(rows, st.session_state.selected_profile, st.session_state.custom_rules)
    status_slug = result["status"].lower().replace(" ", "-")

    st.markdown(
        f"""
        <div class="aqua-interpretation">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                <span style="font-size: 13px; font-weight: 700; text-transform: uppercase; color: #58748B; letter-spacing: 0.05em;">
                    Water Quality Interpretation &amp; Suitability
                </span>
                <span class="status-badge status-badge-{status_slug}">
                    {result['status']}
                </span>
            </div>
            <h2 style="margin: 0 0 10px 0; color: #12304A; font-size: 24px;">{result['title']}</h2>
            <p style="margin: 0 0 12px 0; color: #294B66; font-size: 15px; line-height: 1.5;">{result['explanation']}</p>
            <div style="font-size: 13px; color: #58748B;">
                <b>Profile:</b> {result['profile']} &nbsp;•&nbsp; 
                <b>Observations Assessed:</b> {result['observation_count']} &nbsp;•&nbsp;
                <b>Source Identity:</b> {st.session_state.dataset_source if st.session_state.selected_mode == 'Dataset Mode' else 'Manual Records'}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Detailed parameter assessment table
    param_table = []
    for item in result["parameters"]:
        val_str = "Not available" if item["value"] is None else f"{item['value']} {item['unit']}".strip()
        param_table.append({
            "Parameter": item["parameter"],
            "Value": val_str,
            "Status": item["status"],
            "Selected Criterion": item["limit"],
            "Interpretation": item["explanation"],
        })
    st.dataframe(pd.DataFrame(param_table), use_container_width=True, hide_index=True)

    # Bullet points summary
    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown(f"**Meeting criteria:** {result['meeting']}")
        st.markdown(f"**Requires attention:** {result['attention']}")
    with col_b:
        st.markdown(f"**Missing or insufficient:** {result['missing']}")
        st.markdown(f"**Recommended next steps:** {result['next_steps']}")

    st.caption(f"**Limitations & Scope:** {result['limitations']}")


# --------------------------------------------------
# STAGE 1 — LANDING PAGE
# --------------------------------------------------
def render_stage_landing():
    """Render Stage 1: Full-screen landing page with hero image and EXPLORE button."""
    if HERO_PATH.is_file():
        with open(HERO_PATH, "rb") as f:
            b64_hero = base64.b64encode(f.read()).decode()

        st.markdown(
            f"""
            <div style="width: 100%; max-width: 1300px; margin: 0 auto; text-align: center;">
                <div style="position: relative; width: 100%; border-radius: 24px; overflow: hidden; box-shadow: 0 16px 48px rgba(7, 132, 199, 0.22); border: 2px solid #B4D5EF;">
                    <img src="data:image/png;base64,{b64_hero}" style="width: 100%; height: auto; display: block;" alt="AquaSense Hero" />
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            """
            <div style="text-align: center; padding: 80px 20px;">
                <h1 style="font-size: 56px; color: #0784C7; font-weight: 800;">💧 AquaSense</h1>
                <p style="font-size: 24px; color: #405F78;">Smarter Water. Better Decisions.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Centered prominent EXPLORE button
    st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns([1, 1.2, 1])
    with c2:
        if st.button("🚀 EXPLORE AQUASENSE", key="landing_explore_button", use_container_width=True):
            st.session_state.stage = "mode_selection"
            st.rerun()


# --------------------------------------------------
# STAGE 2 — MODE SELECTION
# --------------------------------------------------
def render_stage_mode_selection():
    """Render Stage 2: Mode selection between Dataset Mode and User Mode."""
    st.markdown(
        """
        <div style="text-align: center; margin: 40px auto 36px auto; max-width: 800px;">
            <h1 style="font-size: 46px; font-weight: 800; color: #12304A; margin-bottom: 8px;">
                Welcome to AquaSense
            </h1>
            <p style="font-size: 20px; color: #405F78; margin: 0;">
                Choose how you want to monitor water quality.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col1, col2 = st.columns(2, gap="large")

    with col1:
        st.markdown(
            """
            <div class="mode-card">
                <div>
                    <div class="mode-icon" style="color: #0784C7;">◉</div>
                    <h2 style="color: #12304A; font-size: 28px; font-weight: 800; margin-bottom: 12px;">
                        DATASET MODE
                    </h2>
                    <p style="color: #405F78; font-size: 16px; line-height: 1.6; margin-bottom: 18px;">
                        Explore, analyse, and benchmark preloaded water-quality datasets or upload custom CSV/Excel observation batches.
                    </p>
                    <ul style="text-align: left; color: #294B66; font-size: 14px; line-height: 1.7; padding-left: 20px; margin-bottom: 24px;">
                        <li>Demonstration Ganga basin water quality records</li>
                        <li>Multi-station spatial comparison and map plotting</li>
                        <li>Non-ML statistical trends &amp; 30-day linear projections</li>
                        <li>Four-agent Mesa pipeline transparent execution</li>
                    </ul>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("SELECT DATASET MODE →", key="btn_select_dataset", type="primary", use_container_width=True):
            st.session_state.selected_mode = "Dataset Mode"
            st.session_state.stage = "dashboard"
            st.session_state.selected_page = "Overview"
            ensure_dataset_loaded()
            st.rerun()

    with col2:
        st.markdown(
            """
            <div class="mode-card">
                <div>
                    <div class="mode-icon" style="color: #008F83;">✎</div>
                    <h2 style="color: #12304A; font-size: 28px; font-weight: 800; margin-bottom: 12px;">
                        USER MODE
                    </h2>
                    <p style="color: #405F78; font-size: 16px; line-height: 1.6; margin-bottom: 18px;">
                        Enter field readings manually for on-the-spot regulatory screening, rule assessment, and persistent manual record tracking.
                    </p>
                    <ul style="text-align: left; color: #294B66; font-size: 14px; line-height: 1.7; padding-left: 20px; margin-bottom: 24px;">
                        <li>Direct entry of all 5 water quality parameters</li>
                        <li>Immediate CPCB / BIS screening feedback</li>
                        <li>Isolated manual observation database history</li>
                        <li>Real-time alert checking &amp; report export</li>
                    </ul>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("SELECT USER MODE →", key="btn_select_user", type="primary", use_container_width=True):
            st.session_state.selected_mode = "User Mode"
            st.session_state.stage = "dashboard"
            st.session_state.selected_page = "Overview"
            st.rerun()

    st.markdown("<div style='height: 36px;'></div>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns([1, 1, 1])
    with c2:
        if st.button("← Back to Landing Page", key="btn_back_landing", use_container_width=True):
            st.session_state.stage = "landing"
            st.rerun()


# --------------------------------------------------
# STAGE 3 — MAIN DASHBOARD & SIDEBAR
# --------------------------------------------------
def render_stage_dashboard():
    """Render Stage 3: Full-featured Main Dashboard with visible sidebar."""
    # 1. SIDEBAR
    with st.sidebar:
        st.markdown(
            f"""
            <div class="sidebar-brand">
                <div style="font-size: 24px; font-weight: 800; color: #0784C7;">💧 AquaSense</div>
                <div style="font-size: 12px; color: #405F78; font-weight: 500;">Smarter Water. Better Decisions.</div>
                <div class="sidebar-mode-badge">{st.session_state.selected_mode.upper()}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Profile Selector
        profiles_list = list(PROFILES.keys())
        current_profile_idx = profiles_list.index(st.session_state.selected_profile) if st.session_state.selected_profile in profiles_list else 0
        new_profile = st.selectbox(
            "Assessment Profile",
            options=profiles_list,
            index=current_profile_idx,
            help="Switch between CPCB Class B bathing and BIS IS 10500 drinking screening rules",
        )
        if new_profile != st.session_state.selected_profile:
            st.session_state.selected_profile = new_profile
            # Trigger re-assessment across active mode
            if st.session_state.selected_mode == "Dataset Mode":
                reprocess_current_dataset()
            else:
                reprocess_user_rows()
            st.rerun()

        st.markdown("---")

        # Navigation Groups
        nav_options = [
            # Workspace
            "Overview",
            "Live Monitoring",
            "Station Comparison",
            # Intelligence
            "Analytics & Trends",
            "Agent Network",
            # Operations
            "Alerts & Notifications",
            "Simulation Controls",
            # Data & Reporting
            "Reports & Exports",
            "Data Source",
        ]

        st.markdown("<div class='sidebar-nav-header'>Navigation</div>", unsafe_allow_html=True)
        current_page_idx = nav_options.index(st.session_state.selected_page) if st.session_state.selected_page in nav_options else 0
        selected_nav = st.radio(
            "Select Section",
            options=nav_options,
            index=current_page_idx,
            label_visibility="collapsed",
        )
        if selected_nav != st.session_state.selected_page:
            st.session_state.selected_page = selected_nav
            st.rerun()

        st.markdown("---")

        # Mode switching and return buttons
        if st.button("⇄ Switch Mode", use_container_width=True):
            st.session_state.stage = "mode_selection"
            st.rerun()

        if st.button("🏠 Landing Page", use_container_width=True):
            st.session_state.stage = "landing"
            st.rerun()

    # 2. MAIN CONTENT AREA
    if st.session_state.notice:
        st.info(st.session_state.notice)
        st.session_state.notice = None

    page = st.session_state.selected_page

    if page == "Overview":
        render_page_overview()
    elif page == "Live Monitoring":
        render_page_live_monitoring()
    elif page == "Station Comparison":
        render_page_station_comparison()
    elif page == "Analytics & Trends":
        render_page_analytics()
    elif page == "Agent Network":
        render_page_agent_network()
    elif page == "Alerts & Notifications":
        render_page_alerts()
    elif page == "Simulation Controls":
        render_page_simulation()
    elif page == "Reports & Exports":
        render_page_reports()
    elif page == "Data Source":
        render_page_data_source()


# --------------------------------------------------
# SUB-PAGE 1: OVERVIEW
# --------------------------------------------------
def render_page_overview():
    mode = st.session_state.selected_mode

    if mode == "User Mode":
        st.markdown("## User Mode — Manual Observation Entry")
        st.markdown(
            "Enter one observation. It is processed immediately through the Mesa agent pipeline and saved to the separate Manual history in SQLite."
        )

        with st.container():
            st.markdown("<div class='aqua-card'>", unsafe_allow_html=True)
            st.markdown("### 📝 Enter Field Measurements")

            with st.form("manual_entry_form"):
                station_val = st.text_input("Station / Location Name", value=st.session_state.manual_station)

                col1, col2, col3, col4, col5 = st.columns(5)
                with col1:
                    ph_val = st.number_input("pH (0–14)", value=7.2, min_value=0.0, max_value=14.0, step=0.1, format="%.2f")
                    omit_ph = st.checkbox("Omit pH (missing)", key="omit_ph")
                with col2:
                    temp_val = st.number_input("Temp (°C)", value=24.5, min_value=-10.0, max_value=60.0, step=0.5, format="%.1f")
                    omit_temp = st.checkbox("Omit Temp (missing)", key="omit_temp")
                with col3:
                    do_val = st.number_input("DO (mg/L)", value=6.2, min_value=0.0, max_value=30.0, step=0.1, format="%.2f")
                    omit_do = st.checkbox("Omit DO (missing)", key="omit_do")
                with col4:
                    turb_val = st.number_input("Turbidity (NTU)", value=1.5, min_value=0.0, max_value=500.0, step=0.1, format="%.2f")
                    omit_turb = st.checkbox("Omit Turb (missing)", key="omit_turb")
                with col5:
                    ec_val = st.number_input("EC (µS/cm)", value=420.0, min_value=0.0, max_value=10000.0, step=10.0, format="%.1f")
                    omit_ec = st.checkbox("Omit EC (missing)", key="omit_ec")

                submitted = st.form_submit_button("Process and Save Reading", type="primary")

                if submitted:
                    st.session_state.manual_station = station_val
                    param_dict = {
                        "pH": None if omit_ph else ph_val,
                        "Temperature (°C)": None if omit_temp else temp_val,
                        "Dissolved Oxygen (mg/L)": None if omit_do else do_val,
                        "Turbidity (NTU)": None if omit_turb else turb_val,
                        "Electrical Conductivity (µS/cm)": None if omit_ec else ec_val,
                    }
                    add_user_reading(station_val, param_dict)
                    st.rerun()

            st.markdown("</div>", unsafe_allow_html=True)

        rows = get_current_mode_results()
        if rows:
            st.markdown("---")
            render_interpretation_card(rows)

            latest = rows[-1]
            st.markdown(f"### Latest Observation Result — Status: **{latest.get('overall_status', 'Not rated')}**")

            # Parameter breakdown
            cols = st.columns(5)
            assessment = latest.get("assessment", {})
            for idx, p in enumerate(PARAMETERS):
                with cols[idx]:
                    info = assessment.get(p, {})
                    val = info.get("value", latest.get(p))
                    stat = info.get("status", "Not rated")
                    slug = stat.lower().replace(" ", "-")
                    st.markdown(
                        f"""
                        <div class="aqua-kpi-card">
                            <div class="aqua-kpi-title">{p}</div>
                            <div class="aqua-kpi-val" style="font-size: 22px;">{val if val is not None else 'N/A'}</div>
                            <span class="status-badge status-badge-{slug}">{stat}</span>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

            st.markdown("### Manual Entry History")
            history_data = []
            for r in reversed(rows):
                history_data.append({
                    "station": r.get("station"),
                    "timestamp": r.get("timestamp"),
                    "overall_status": r.get("overall_status"),
                    **{p: r.get(p) for p in PARAMETERS},
                })
            st.dataframe(pd.DataFrame(history_data), use_container_width=True, hide_index=True)

            if st.button("🔄 Reprocess Manual Readings Against Current Profile"):
                reprocess_user_rows()
                st.rerun()
        else:
            st.info("No manual observations recorded yet. Enter a reading above to begin.")

    else:
        # Dataset Mode Overview
        st.markdown("## Dataset Mode — Overview")
        st.markdown("Five-parameter monitoring and screening through a transparent MESA multi-agent pipeline.")

        rows = get_current_mode_results()
        if not rows:
            st.warning("No processed readings yet.")
            if st.button("Load and Process Sample Dataset", type="primary"):
                load_sample_dataset_action()
                st.rerun()
            return

        render_interpretation_card(rows)

        df = pd.DataFrame(rows)
        counts = df["overall_status"].value_counts().to_dict() if "overall_status" in df else {}

        k1, k2, k3, k4 = st.columns(4)
        with k1:
            st.markdown(
                f"""
                <div class="aqua-kpi-card">
                    <div class="aqua-kpi-title">Observations Processed</div>
                    <div class="aqua-kpi-val">{len(rows)}</div>
                    <div class="aqua-kpi-sub">{st.session_state.dataset_source}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with k2:
            st.markdown(
                f"""
                <div class="aqua-kpi-card">
                    <div class="aqua-kpi-title">Good Status</div>
                    <div class="aqua-kpi-val" style="color: #197A45;">{counts.get('Good', 0)}</div>
                    <div class="aqua-kpi-sub">Meets screening rules</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with k3:
            st.markdown(
                f"""
                <div class="aqua-kpi-card">
                    <div class="aqua-kpi-title">Moderate Status</div>
                    <div class="aqua-kpi-val" style="color: #9A5B00;">{counts.get('Moderate', 0)}</div>
                    <div class="aqua-kpi-sub">Within permissible limits</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with k4:
            st.markdown(
                f"""
                <div class="aqua-kpi-card">
                    <div class="aqua-kpi-title">Critical Status</div>
                    <div class="aqua-kpi-val" style="color: #C42F43;">{counts.get('Critical', 0)}</div>
                    <div class="aqua-kpi-sub">Exceeds screening limits</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown("### Latest Observations")
        cols_to_show = ["station", "timestamp", "overall_status"] + PARAMETERS
        display_df = df[[c for c in cols_to_show if c in df]].tail(15)
        st.dataframe(display_df, use_container_width=True, hide_index=True)

        if st.button("🔄 Reprocess Dataset Against Current Profile"):
            reprocess_current_dataset()
            st.rerun()


def load_sample_dataset_action():
    ensure_dataset_loaded()


# --------------------------------------------------
# SUB-PAGE 2: LIVE MONITORING
# --------------------------------------------------
def render_page_live_monitoring():
    st.markdown("## Live Monitoring")
    st.markdown("Latest available observations. Dashboard refresh reflects database records and does not imply new physical sensor readings.")

    rows = get_current_mode_results()
    if not rows:
        st.warning("No observations available.")
        return

    render_interpretation_card(rows)

    df = pd.DataFrame(rows).sort_values("timestamp")
    latest_ts = df.iloc[-1].get("timestamp", "N/A")
    src = st.session_state.dataset_source if st.session_state.selected_mode == "Dataset Mode" else "Manual Entry"

    st.markdown(f"**Latest observation timestamp (UTC):** `{latest_ts}` &nbsp;•&nbsp; **Source:** `{src}`")

    st.markdown("### Recent Observations (Last 30)")
    cols_to_show = ["station", "timestamp", "overall_status"] + PARAMETERS
    st.dataframe(df.tail(30)[[c for c in cols_to_show if c in df]], use_container_width=True, hide_index=True)


# --------------------------------------------------
# SUB-PAGE 3: STATION COMPARISON
# --------------------------------------------------
def render_page_station_comparison():
    st.markdown("## Station Comparison")
    st.markdown("Station coordinates and parameter averages derived from the active observations.")

    rows = get_current_mode_results()
    if not rows:
        st.warning("No observations available.")
        return

    df = pd.DataFrame(rows)

    if st.session_state.selected_mode == "Dataset Mode":
        coords = df.dropna(subset=["latitude", "longitude"]) if ("latitude" in df and "longitude" in df) else pd.DataFrame()
        # Verify coordinates are valid latitude and longitude
        if not coords.empty:
            valid_coords = coords[
                coords["latitude"].between(-90, 90) & coords["longitude"].between(-180, 180)
            ].copy()
        else:
            valid_coords = pd.DataFrame()

        if not valid_coords.empty:
            st.markdown("### Geographic Station Distribution")
            stations_map = valid_coords.drop_duplicates("station")
            fig = px.scatter_mapbox(
                stations_map,
                lat="latitude",
                lon="longitude",
                hover_name="station",
                color="overall_status",
                color_discrete_map=STATUS_COLORS,
                zoom=4,
                height=480,
                title="Monitored Water Quality Stations",
            )
            fig.update_layout(
                mapbox_style="open-street-map",
                paper_bgcolor=THEME["card_bg"],
                font_color=THEME["text"],
                margin=dict(l=0, r=0, t=30, b=0),
            )
            apply_chart_theme(fig)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No valid station coordinates (latitude/longitude) are available in this selection. No locations are guessed.")
    else:
        st.info("User Mode GPS mapping is optional. Stations will appear on map when coordinates are supplied.")

    if "station" in df:
        st.markdown("### Station Parameter Averages")
        summary = df.groupby("station")[PARAMETERS].mean(numeric_only=True).round(3).reset_index()
        st.dataframe(summary, use_container_width=True, hide_index=True)


# --------------------------------------------------
# SUB-PAGE 4: ANALYTICS & TRENDS
# --------------------------------------------------
def render_page_analytics():
    st.markdown("## Analytics & Trends")
    st.markdown("Historical summaries, filtered trend analysis, and non-ML linear statistical forecasts.")

    rows = get_current_mode_results()
    if not rows:
        st.warning("No observations available to analyze.")
        return

    df = pd.DataFrame(rows)

    # Filter Controls
    c1, c2, c3 = st.columns([1.2, 1.8, 1])
    with c1:
        date_range_choice = st.selectbox("Date Range Filter", options=DATE_RANGES, index=0)
    with c2:
        station_options = sorted(df["station"].dropna().astype(str).unique().tolist()) if "station" in df else []
        selected_stations = st.multiselect("Filter Stations", options=station_options, default=station_options)
    with c3:
        param_choice = st.selectbox("Parameter", options=PARAMETERS, index=0)

    start_date, end_date = None, None
    if date_range_choice == "Custom date range":
        cc1, cc2 = st.columns(2)
        with cc1:
            start_date = st.text_input("Start date (YYYY-MM-DD)", value="2026-01-01")
        with cc2:
            end_date = st.text_input("End date (YYYY-MM-DD)", value="2026-12-31")

        if start_date and end_date and end_date < start_date:
            st.warning("End date must be on or after start date.")
            return

    try:
        filtered_df = filter_observations(
            df,
            date_range=date_range_choice,
            stations=selected_stations,
            start=start_date,
            end=end_date,
        )
    except ValueError as e:
        st.warning(f"Filter error: {e}")
        return

    st.markdown(
        f"Showing **{len(filtered_df)}** filtered observations from **{filtered_df['station'].nunique() if 'station' in filtered_df else 0}** station(s)."
    )

    if not filtered_df.empty:
        # Plotly time series chart
        fig = build_parameter_figure(filtered_df, param_choice)
        if fig is not None:
            # Trend pattern description
            vals = pd.to_numeric(filtered_df.get(param_choice, pd.Series(dtype=float)), errors="coerce").dropna()
            count = len(vals)
            if count >= 2:
                delta = vals.iloc[-1] - vals.iloc[0]
                direction = "increasing" if delta > 0 else "decreasing" if delta < 0 else "stable"
                st.caption(f"The filtered observations show an {direction} pattern across {count} valid readings. This is descriptive and does not establish causation.")
            st.plotly_chart(fig, use_container_width=True)

        st.markdown("### Parameter Statistics (Filtered)")
        st.dataframe(filtered_df[PARAMETERS].describe().round(3), use_container_width=True)

        col_m, col_s = st.columns(2)
        with col_m:
            st.markdown("### Monthly Summaries")
            monthly = monthly_summary(filtered_df)
            st.dataframe(monthly, use_container_width=True, hide_index=True)
        with col_s:
            st.markdown("### Seasonal Summary")
            seasonal = seasonal_summary(filtered_df, param_choice)
            st.dataframe(seasonal, use_container_width=True, hide_index=True)

        # Forecast section
        st.markdown("---")
        st.markdown("### Statistical Forecasts (Linear Trend Extrapolation)")
        st.caption("Linear trend projection based on historical observations. Uncertainty is not quantified. Estimates only.")

        f_col1, f_col2 = st.columns([1, 3])
        with f_col1:
            horizon_choice = st.selectbox("Forecast Horizon", options=["24 hours", "7 days", "30 days"], index=0)
            hours_map = {"24 hours": 24, "7 days": 168, "30 days": 720}
            horizon_hours = hours_map[horizon_choice]

        forecast_df, f_msg = forecast_series(
            filtered_df.assign(timestamp=pd.to_datetime(filtered_df["timestamp"], utc=True)),
            param_choice,
            periods=horizon_hours,
        )
        st.info(f_msg)

        if not forecast_df.empty:
            fig_fc = px.line(
                forecast_df,
                x="timestamp",
                y="forecast",
                title=f"Projected Linear Trend for {param_choice} ({horizon_choice})",
                labels={"timestamp": "Forecast Timestamp (UTC)", "forecast": f"Estimated {param_choice}"},
            )
            fig_fc.update_traces(line_color=THEME["brand_cyan"], line_dash="dot")
            apply_chart_theme(fig_fc)
            st.plotly_chart(fig_fc, use_container_width=True)
    else:
        st.info("No observations match the selected filters.")


# --------------------------------------------------
# SUB-PAGE 5: AGENT NETWORK
# --------------------------------------------------
def render_page_agent_network():
    st.markdown("## Agent Network")
    st.markdown("The four agents below are actual Mesa Agent instances executing a transparent sequential processing pipeline.")

    # Agent filters
    col_f1, col_f2 = st.columns(2)
    with col_f1:
        mode_options = ["Current Mode", "Dataset", "Manual", "Simulation", "All Modes"]
        chosen_mode_filter = st.selectbox("Filter Activity by Mode", options=mode_options, index=0)
    with col_f2:
        agent_options = ["All Agents", "Sensor Agent", "Data Agent", "Analysis Agent", "Alert Agent"]
        chosen_agent_filter = st.selectbox("Filter by Agent", options=agent_options, index=0)

    # Build SQL based on filters
    where_clauses, sql_params = [], []
    if chosen_mode_filter == "Current Mode":
        current_tag = "Dataset" if st.session_state.selected_mode == "Dataset Mode" else "Manual"
        where_clauses.append("mode=?")
        sql_params.append(current_tag)
    elif chosen_mode_filter != "All Modes":
        where_clauses.append("mode=?")
        sql_params.append(chosen_mode_filter)

    if chosen_agent_filter != "All Agents":
        where_clauses.append("agent=?")
        sql_params.append(chosen_agent_filter)

    where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
    activity = read_table(
        f"""
        SELECT timestamp, agent, action, record_id, mode
        FROM agent_activity
        {where_sql}
        ORDER BY id DESC
        LIMIT 300
        """,
        tuple(sql_params),
    )

    agents = ["Sensor Agent", "Data Agent", "Analysis Agent", "Alert Agent"]

    cols = st.columns(4)
    for idx, name in enumerate(agents):
        count = sum(1 for a in activity if a["agent"] == name)
        color = AGENT_COLORS.get(name, "#0784C7")
        with cols[idx]:
            st.markdown(
                f"""
                <div class="aqua-kpi-card" style="border-top: 4px solid {color};">
                    <div class="aqua-kpi-title">{name}</div>
                    <div class="aqua-kpi-val" style="color: {color};">{count}</div>
                    <div class="aqua-kpi-sub">Logged pipeline actions</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("### Agent Activity Pipeline Flow")
    st.markdown(
        """
        <div style="text-align: center; margin: 18px 0 24px 0;">
            <span class="pipeline-step">📡 Sensor Agent</span>
            <span class="pipeline-arrow">&rarr;</span>
            <span class="pipeline-step">🧹 Data Agent</span>
            <span class="pipeline-arrow">&rarr;</span>
            <span class="pipeline-step">🔬 Analysis Agent</span>
            <span class="pipeline-arrow">&rarr;</span>
            <span class="pipeline-step">🔔 Alert Agent</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("### Recent Agent Execution Log (SQLite Table: `agent_activity`)")
    if activity:
        st.dataframe(pd.DataFrame(activity), use_container_width=True, hide_index=True)
    else:
        st.info("No agent activities match the selected filters.")


# --------------------------------------------------
# SUB-PAGE 6: ALERTS & NOTIFICATIONS
# --------------------------------------------------
def render_page_alerts():
    st.markdown("## Alerts & Notifications")
    st.markdown("Alerts are generated by explicit profile screening rule checks, not machine learning.")

    rows = get_current_mode_results()
    active_alerts = []
    for r in rows or []:
        for a in r.get("alerts", []):
            active_alerts.append({
                "station": r.get("station"),
                "timestamp": r.get("timestamp"),
                **a,
            })

    st.markdown("### Active Observation Alerts (Current Loaded Observations)")
    if active_alerts:
        alert_df = pd.DataFrame(active_alerts)
        st.dataframe(alert_df, use_container_width=True, hide_index=True)
    else:
        st.success("No Moderate or Critical alerts in the currently loaded records.")

    # Saved Alert History in SQLite with interactive filtering
    st.markdown("---")
    st.markdown("### Saved Alert History (SQLite Table: `alerts`)")

    f1, f2, f3, f4 = st.columns(4)
    with f1:
        mode_choices = ["Current Mode", "Dataset", "Manual", "Simulation", "All Modes"]
        chosen_mode = st.selectbox("Alert Mode", options=mode_choices, index=0)
    with f2:
        status_choices = ["All Statuses", "Critical", "Moderate"]
        chosen_status = st.selectbox("Alert Severity", options=status_choices, index=0)
    with f3:
        param_choices = ["All Parameters"] + PARAMETERS
        chosen_param = st.selectbox("Parameter Filter", options=param_choices, index=0)
    with f4:
        workflow_choices = ["All", "Unacknowledged", "Acknowledged", "Resolved"]
        chosen_workflow = st.selectbox("Workflow State", options=workflow_choices, index=0)

    # Build SQL
    where_clauses, sql_params = [], []
    if chosen_mode == "Current Mode":
        current_tag = "Dataset" if st.session_state.selected_mode == "Dataset Mode" else "Manual"
        where_clauses.append("mode=?")
        sql_params.append(current_tag)
    elif chosen_mode != "All Modes":
        where_clauses.append("mode=?")
        sql_params.append(chosen_mode)

    if chosen_status != "All Statuses":
        where_clauses.append("status=?")
        sql_params.append(chosen_status)

    if chosen_param != "All Parameters":
        where_clauses.append("parameter=?")
        sql_params.append(chosen_param)

    if chosen_workflow == "Unacknowledged":
        where_clauses.append("acknowledged=0")
    elif chosen_workflow == "Acknowledged":
        where_clauses.append("acknowledged=1")
    elif chosen_workflow == "Resolved":
        where_clauses.append("resolved=1")

    where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
    saved = read_table(
        f"""
        SELECT id, mode, station, timestamp, parameter, status, value, reason, acknowledged, resolved
        FROM alerts
        {where_sql}
        ORDER BY id DESC
        LIMIT 300
        """,
        tuple(sql_params),
    )

    if saved:
        saved_df = pd.DataFrame(saved)
        st.dataframe(saved_df, use_container_width=True, hide_index=True)

        # Alert Workflow Actions
        unack = [a for a in saved if not a["acknowledged"] or not a["resolved"]]
        if unack:
            with st.expander("⚙️ Manage Alert Workflow (Acknowledge / Resolve)"):
                alert_options = {
                    f"Alert #{a['id']} - {a['station']} ({a['parameter']}: {a['status']}) - Ack: {bool(a['acknowledged'])} Res: {bool(a['resolved'])}": a["id"]
                    for a in unack
                }
                chosen_label = st.selectbox("Select Alert to update", options=list(alert_options.keys()))
                chosen_id = alert_options[chosen_label]
                col_btn1, col_btn2 = st.columns(2)
                with col_btn1:
                    if st.button("Mark Acknowledged", key="btn_ack"):
                        update_alert(chosen_id, acknowledged=1)
                        st.success(f"Alert #{chosen_id} acknowledged.")
                        st.rerun()
                with col_btn2:
                    if st.button("Mark Resolved", key="btn_res"):
                        update_alert(chosen_id, acknowledged=1, resolved=1)
                        st.success(f"Alert #{chosen_id} resolved.")
                        st.rerun()
    else:
        st.info("No saved alert records match the selected filters.")


# --------------------------------------------------
# SUB-PAGE 7: SIMULATION CONTROLS
# --------------------------------------------------
SIMULATION_PRESETS = {
    "Low dissolved oxygen": [7.2, 28.0, 2.0, 3.0, 450.0],
    "High turbidity": [7.1, 27.0, 6.0, 18.0, 500.0],
    "Acidic pH": [5.2, 29.0, 6.5, 2.0, 420.0],
    "High conductivity": [7.3, 30.0, 6.0, 4.0, 2200.0],
    "Multiple abnormal parameters": [5.0, 34.0, 1.8, 20.0, 2400.0],
}


def process_simulation_run(scenario, selected_profile, custom_values=None):
    """Run simulated synthetic scenario through the Mesa model and save to SQLite."""
    values = custom_values if custom_values is not None else SIMULATION_PRESETS[scenario]
    row = {
        "station": f"SIMULATED: {scenario}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "record_id": f"simulation-{datetime.now(timezone.utc).timestamp()}",
    }
    row.update(dict(zip(PARAMETERS, values)))

    model = AquaSenseModel(selected_profile, st.session_state.custom_rules)
    result = model.process_observation(row)
    result["overall_status"] = overall_status(result["assessment"])

    save_run("Simulation", f"Scenario: {scenario}", selected_profile, [result], model.activity)
    return result


def render_page_simulation():
    st.markdown("## Simulation Controls")
    st.markdown("Simulation experiments are synthetic and stored under mode `'Simulation'` separate from Dataset and Manual records.")

    scenario_choice = st.selectbox(
        "Predefined Water Quality Scenario",
        options=list(SIMULATION_PRESETS.keys()),
        index=list(SIMULATION_PRESETS.keys()).index(st.session_state.sim_scenario) if st.session_state.sim_scenario in SIMULATION_PRESETS else 0,
    )
    st.session_state.sim_scenario = scenario_choice

    # Display scenario values
    values = SIMULATION_PRESETS[scenario_choice]
    scenario_table = [{"Parameter": p, "Scenario Value": v} for p, v in zip(PARAMETERS, values)]
    st.dataframe(pd.DataFrame(scenario_table), use_container_width=True, hide_index=True)

    # Optional parameter customization
    with st.expander("🛠 Optional: Customize Parameter Values for Simulation"):
        c_sim1, c_sim2, c_sim3, c_sim4, c_sim5 = st.columns(5)
        with c_sim1:
            c_ph = st.number_input("Sim pH", value=float(values[0]), min_value=0.0, max_value=14.0, step=0.1)
        with c_sim2:
            c_temp = st.number_input("Sim Temp", value=float(values[1]), min_value=-10.0, max_value=60.0, step=0.5)
        with c_sim3:
            c_do = st.number_input("Sim DO", value=float(values[2]), min_value=0.0, max_value=30.0, step=0.1)
        with c_sim4:
            c_turb = st.number_input("Sim Turbidity", value=float(values[3]), min_value=0.0, max_value=500.0, step=0.1)
        with c_sim5:
            c_ec = st.number_input("Sim EC", value=float(values[4]), min_value=0.0, max_value=10000.0, step=10.0)
        custom_sim_vals = [c_ph, c_temp, c_do, c_turb, c_ec]

    # Simulation Action Buttons
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    with c1:
        if st.button("▶ Start", type="primary", use_container_width=True):
            res = process_simulation_run(scenario_choice, st.session_state.selected_profile, custom_sim_vals)
            st.session_state.sim_step += 1
            st.session_state.sim_playback = st.session_state.sim_playback + [res]
            st.session_state.sim_result = res
            st.session_state.sim_status = "Running"
            st.rerun()
    with c2:
        if st.button("⏸ Pause", use_container_width=True):
            st.session_state.sim_status = "Paused"
            st.rerun()
    with c3:
        if st.button("⏹ Stop", use_container_width=True):
            st.session_state.sim_status = "Stopped"
            st.rerun()
    with c4:
        if st.button("⏯ Resume", use_container_width=True):
            res = process_simulation_run(scenario_choice, st.session_state.selected_profile, custom_sim_vals)
            st.session_state.sim_step += 1
            st.session_state.sim_playback = st.session_state.sim_playback + [res]
            st.session_state.sim_result = res
            st.session_state.sim_status = "Running"
            st.rerun()
    with c5:
        if st.button("⏭ Single Step", use_container_width=True):
            res = process_simulation_run(scenario_choice, st.session_state.selected_profile, custom_sim_vals)
            st.session_state.sim_step += 1
            st.session_state.sim_playback = st.session_state.sim_playback + [res]
            st.session_state.sim_result = res
            st.session_state.sim_status = "Step complete"
            st.rerun()
    with c6:
        if st.button("🔄 Reset Controls", use_container_width=True):
            st.session_state.sim_step = 0
            st.session_state.sim_playback = []
            st.session_state.sim_result = None
            st.session_state.sim_status = "Idle"
            st.rerun()

    # Simulation State Indicator
    col_st1, col_st2 = st.columns(2)
    with col_st1:
        st.markdown(f"**Simulation Step Counter:** `{st.session_state.sim_step}`")
    with col_st2:
        st.markdown(f"**Simulation Engine Status:** `{st.session_state.sim_status}`")

    if st.session_state.sim_result:
        st.markdown("---")
        st.markdown("### Simulated Observation Assessment & Interpretation")
        render_interpretation_card([st.session_state.sim_result])

    if st.session_state.sim_playback:
        st.markdown("### Simulation Step History (Current Session)")
        playback_data = []
        for step_idx, step_res in enumerate(st.session_state.sim_playback, start=1):
            playback_data.append({
                "Step": step_idx,
                "Station": step_res.get("station"),
                "Timestamp": step_res.get("timestamp"),
                "Overall Status": step_res.get("overall_status"),
                **{p: step_res.get(p) for p in PARAMETERS},
            })
        st.dataframe(pd.DataFrame(playback_data), use_container_width=True, hide_index=True)


# --------------------------------------------------
# SUB-PAGE 8: REPORTS & EXPORTS
# --------------------------------------------------
def render_page_reports():
    st.markdown("## Reports & Exports")
    st.markdown("Export observation records in CSV, Excel (.xlsx), and generate formal downloadable PDF reports.")

    rows = get_current_mode_results()
    report_types = [
        "Complete mode report",
        "Station-wise report",
        "Parameter-wise report",
        "Alert summary report",
        "Analytics and trends report",
    ]
    selected_report_type = st.selectbox("Report Type", options=report_types, index=0)

    if not rows:
        st.warning("No data available to export yet.")
        return

    df = pd.DataFrame(rows)
    export_cols = ["station", "timestamp", "overall_status"] + PARAMETERS
    export_df = df[[c for c in export_cols if c in df]].copy()

    # Filters for PDF and Exports
    filters = {}
    if selected_report_type == "Station-wise report" and "station" in df:
        station_list = ["All stations"] + sorted(df["station"].dropna().astype(str).unique().tolist())
        chosen_st = st.selectbox("Filter Report Station", options=station_list)
        filters["station"] = chosen_st
        if chosen_st != "All stations":
            export_df = export_df[export_df["station"] == chosen_st]
    if selected_report_type == "Parameter-wise report":
        chosen_p = st.selectbox("Filter Report Parameter", options=["All parameters"] + PARAMETERS)
        filters["parameter"] = chosen_p
        if chosen_p != "All parameters":
            p_cols = ["station", "timestamp", "overall_status", chosen_p]
            export_df = export_df[[c for c in p_cols if c in export_df]]

    st.markdown("### Download Data Files")
    d1, d2, d3 = st.columns(3)

    # 1. CSV Download
    csv_bytes = export_df.to_csv(index=False).encode("utf-8")
    mode_slug = st.session_state.selected_mode.lower().replace(" ", "_")
    with d1:
        st.download_button(
            label="📥 Download CSV",
            data=csv_bytes,
            file_name=f"aquasense_{mode_slug}.csv",
            mime="text/csv",
            use_container_width=True,
        )

    # 2. Excel Download
    excel_buffer = io.BytesIO()
    with pd.ExcelWriter(excel_buffer, engine="openpyxl") as writer:
        export_df.to_excel(writer, index=False, sheet_name="Observations")
    with d2:
        st.download_button(
            label="📊 Download Excel (.xlsx)",
            data=excel_buffer.getvalue(),
            file_name=f"aquasense_{mode_slug}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )

    # 3. PDF Report Generation
    app_mode_tag = "Dataset" if st.session_state.selected_mode == "Dataset Mode" else "Manual"
    alerts = read_table("SELECT station, timestamp, parameter, status, value, reason FROM alerts WHERE mode=? ORDER BY id DESC", (app_mode_tag,))
    activity_rows = read_table("SELECT agent, COUNT(*) AS count FROM agent_activity WHERE mode=? GROUP BY agent", (app_mode_tag,))
    activity_map = {item["agent"]: item["count"] for item in activity_rows}

    interp_rows = rows
    if selected_report_type == "Station-wise report" and filters.get("station") not in (None, "All stations"):
        interp_rows = [r for r in rows if r.get("station") == filters["station"]]
    interpretation = build_interpretation(interp_rows, st.session_state.selected_profile, st.session_state.custom_rules)

    pdf_bytes = generate_pdf_report(
        rows,
        report_type=selected_report_type,
        mode=st.session_state.selected_mode,
        profile=st.session_state.selected_profile,
        source=st.session_state.dataset_source if st.session_state.selected_mode == "Dataset Mode" else "Manual Entry",
        alerts=alerts,
        activity=activity_map,
        quality={"observations": len(rows)},
        filters=filters,
        interpretation=interpretation,
    )
    report_slug = selected_report_type.lower().replace(" ", "_")
    with d3:
        st.download_button(
            label="📄 Download PDF Report",
            data=pdf_bytes,
            file_name=f"aquasense_{mode_slug}_{report_slug}.pdf",
            mime="application/pdf",
            use_container_width=True,
        )

    st.markdown("### Report Details & Summary")
    st.markdown(
        f"""
        - **Report Category:** `{selected_report_type}`
        - **Assessment Profile:** `{st.session_state.selected_profile}`
        - **Mode:** `{st.session_state.selected_mode}`
        - **Total Records Covered:** `{len(export_df)}`
        - **Included Parameters:** {', '.join(PARAMETERS)}
        """
    )


# --------------------------------------------------
# SUB-PAGE 9: DATA SOURCE & QUALITY
# --------------------------------------------------
def render_page_data_source():
    st.markdown("## Data Source & Quality")
    st.markdown("AquaSense distinguishes dataset provenance from algorithmic processing results.")

    cpcb = cpcb_connection_status()
    st.markdown(
        f"""
        <div class="aqua-card">
            <h3>CPCB Connection Status</h3>
            <p><b>Public Dashboard URL:</b> <a href="{cpcb['url']}" target="_blank">{cpcb['url']}</a></p>
            <p><b>Verification Status:</b> {cpcb['status']}</p>
            <p><b>Automatic Live Fetch:</b> {'Enabled' if cpcb['automatic_fetch_enabled'] else 'Disabled (Machine-readable endpoint not publicly verified)'}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(f"**Current Dataset Mode Source:** `{st.session_state.dataset_source}`")
    st.caption("Demonstration observations are synthetic or benchmark samples. Refreshing the dashboard does not imply new physical measurements.")

    # Dataset Selection & Reversion
    col_ds1, col_ds2 = st.columns([2, 1])
    with col_ds1:
        st.markdown("### Dataset Selection")
    with col_ds2:
        if st.button("🔄 Reset to Standard Sample Dataset"):
            df, src = load_sample()
            results, activity, dup = process_frame_internal(
                df, src, st.session_state.selected_profile, "Dataset"
            )
            st.session_state.dataset_frame = df
            st.session_state.dataset_results = results
            st.session_state.dataset_source = src
            st.session_state.dataset_loaded = True
            st.session_state.notice = "Reset active dataset to standard Ganga Basin Sample Data."
            st.rerun()

    # Data Preview
    if st.session_state.dataset_frame is not None:
        with st.expander("👁 View Active Dataset Preview (First 20 Rows)"):
            st.dataframe(st.session_state.dataset_frame.head(20), use_container_width=True)

    st.markdown("---")
    st.markdown("### Upload Custom Observation Dataset")
    st.markdown(
        "Supported formats: **CSV** or **Excel (.xlsx, .xls)**. Required columns: `station`, `timestamp`, and the five parameters (`pH`, `Temperature (°C)`, `Dissolved Oxygen (mg/L)`, `Turbidity (NTU)`, `Electrical Conductivity (µS/cm)`). Optional: `latitude`, `longitude`."
    )

    uploaded_file = st.file_uploader("Upload CSV or Excel file", type=["csv", "xlsx", "xls"], key="uploader_file")
    if uploaded_file is not None:
        file_id = f"{uploaded_file.name}_{uploaded_file.size}"
        if st.session_state.last_uploaded_file_id != file_id:
            try:
                uploaded_file.seek(0)
                content = uploaded_file.read()
                df, src = load_upload(content, uploaded_file.name, source_label="Uploaded Dataset")
                results, activity, dup = process_frame_internal(
                    df, src, st.session_state.selected_profile, "Dataset"
                )
                st.session_state.dataset_frame = df
                st.session_state.dataset_results = results
                st.session_state.dataset_source = src
                st.session_state.dataset_loaded = True
                st.session_state.last_uploaded_file_id = file_id
                st.session_state.notice = f"Successfully processed {len(results)} observations from '{uploaded_file.name}'. Flagged {dup} duplicate rows."
                st.rerun()
            except ValueError as ve:
                st.error(f"Validation Error: {ve}")
            except Exception as e:
                st.error(f"Failed to process uploaded file: {e}")

    st.markdown("### Data-Quality Processing Rules")
    st.markdown(
        """
        - **Missing values:** Handled transparently and excluded from specific mathematical calculations without discarding the record.
        - **Duplicates:** Rows with identical station and timestamp are detected and deduplicated; the first observation is preserved.
        - **Preservation:** Uploaded source bytes and original tables are never destroyed.
        """
    )


# --------------------------------------------------
# MAIN ENTRY ROUTING
# --------------------------------------------------
def main():
    inject_custom_css()

    stage = st.session_state.stage
    if stage == "landing":
        render_stage_landing()
    elif stage == "mode_selection":
        render_stage_mode_selection()
    elif stage == "dashboard":
        render_stage_dashboard()
    else:
        st.session_state.stage = "landing"
        render_stage_landing()


if __name__ == "__main__":
    main()
