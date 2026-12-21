"""Plain-language summaries derived only from AquaSense assessment results."""
import pandas as pd

from .engine import assess_observation
from .standards import PARAMETERS, PROFILES

UNITS = {
    "pH": "",
    "Temperature (°C)": "°C",
    "Dissolved Oxygen (mg/L)": "mg/L",
    "Turbidity (NTU)": "NTU",
    "Electrical Conductivity (µS/cm)": "µS/cm",
}
RIVER_LIMITATION = "This is an indicative screening against the configured CPCB Class B checks for pH and dissolved oxygen only. It is not a complete river-class assessment and does not establish bathing, ecological, or drinking safety."
DRINKING_LIMITATION = "This screening covers only the parameters assessed by AquaSense. It does not establish potability or rule out microbiological contamination or other chemical contaminants. Appropriate laboratory testing is required before confirming that water is safe to drink."


def build_interpretation(rows, profile, custom_rules=None):
    """Summarize the exact per-observation engine assessments supplied by the caller."""
    if profile not in PROFILES:
        raise ValueError(f"Unknown assessment profile: {profile}")
    records = []
    for source_row in rows or []:
        row = dict(source_row)
        assessment = row.get("assessment")
        if not isinstance(assessment, dict):
            assessment = assess_observation(row, profile, custom_rules)
        records.append((row, assessment))

    configured = [p for p in PARAMETERS if PROFILES[profile]["rules"].get(p) is not None]
    parameter_results = []
    for parameter in PARAMETERS:
        values, statuses, references, explanations, measurements = [], [], [], [], []
        missing = 0
        applicable = parameter in configured
        for row, assessment in records:
            item = assessment.get(parameter, {})
            value = item.get("value", row.get(parameter))
            status = item.get("status", "N/A")
            if status in ("Good", "Moderate", "Critical"):
                applicable = True
            if status == "Not rated" and item.get("reference") not in (None, "No directly comparable limit configured", "No direct reference"):
                applicable = True
            if value is None or pd.isna(value) or status == "N/A":
                missing += 1
            else:
                values.append(value)
                if status in ("Good", "Moderate", "Critical"):
                    statuses.append(status)
                    measurements.append((value, status, str(item.get("explanation") or "")))
            if item.get("reference") and item["reference"] not in ("No directly comparable limit configured", "No direct reference"):
                references.append(str(item["reference"]))
            if item.get("explanation"):
                explanations.append(str(item["explanation"]))

        if not applicable:
            summary_status = "Not Rated"
        elif not statuses:
            summary_status = "Insufficient Data"
        elif "Critical" in statuses:
            summary_status = "Critical"
        elif "Moderate" in statuses:
            summary_status = "Moderate"
        else:
            summary_status = "Good"
        if measurements:
            severity = {"Good": 0, "Moderate": 1, "Critical": 2}
            selected_severity = max(severity[item[1]] for item in measurements)
            selected_status = next(item[1] for item in reversed(measurements) if severity[item[1]] == selected_severity)
            selected_value, _, selected_explanation = next(item for item in reversed(measurements) if item[1] == selected_status and severity[item[1]] == selected_severity)
        else:
            selected_value = values[-1] if values else None
            selected_explanation = explanations[-1] if explanations else ""
        unique_refs = list(dict.fromkeys(references))
        parameter_results.append({
            "parameter": parameter,
            "unit": UNITS[parameter],
            "applicable": applicable,
            "value": selected_value,
            "valid_count": len(values),
            "missing_count": missing,
            "status": summary_status,
            "limit": "; ".join(unique_refs) if unique_refs else "No directly comparable criterion configured",
            "explanation": selected_explanation or (explanations[-1] if explanations else ("No valid measurement is available." if applicable else "This profile does not rate this parameter.")),
        })

    assessed = [item for item in parameter_results if item["applicable"]]
    required_missing = [item["parameter"] for item in assessed if item["status"] == "Insufficient Data"]
    good = [item["parameter"] for item in assessed if item["status"] == "Good"]
    attention = [item for item in assessed if item["status"] in ("Moderate", "Critical")]
    missing_partial = [f"{item['parameter']} ({item['missing_count']} missing)" for item in assessed if item["missing_count"]]
    if not records or not assessed or required_missing:
        overall = "Insufficient Data"
    elif any(item["status"] == "Critical" for item in attention):
        overall = "Critical"
    elif attention:
        overall = "Moderate"
    else:
        overall = "Good"

    drinking = profile == "Drinking Water Quality"
    if overall == "Insufficient Data":
        title = "Drinking Water Suitability Cannot Be Determined" if drinking else "River Water Quality Cannot Be Fully Assessed"
        missing_names = ", ".join(required_missing or [item["parameter"] for item in assessed]) or "the profile's applicable measurements"
        explanation = f"Valid measurements are missing or insufficient for {missing_names}. Collect valid measurements for every applicable parameter before interpreting this profile."
        next_steps = "Repeat the missing measurements using a suitable, calibrated method; for drinking-water decisions, arrange comprehensive laboratory testing."
    elif attention:
        title = "Does Not Meet Drinking Water Screening Criteria" if drinking else "River Water Quality Requires Attention"
        details = "; ".join(f"{item['parameter']}: an assessed value of {item['value']} {item['unit']} requires attention ({item['limit']}; {item['status']})" for item in attention)
        explanation = f"One or more applicable measurements require attention: {details}."
        if not drinking:
            explanation = f"In the configured CPCB Class B organised outdoor bathing screening context, one or more measured criteria require attention: {details}. This does not determine whether bathing is safe."
        next_steps = ("Do not consider this water safe to drink based on this assessment. Use a verified safe water source until appropriate testing and assessment are completed; arrange laboratory testing." if drinking else "Repeat and confirm the flagged measurements, investigate possible sources, and consult the responsible water-quality authority. This screening does not determine river-use safety.")
    else:
        title = "Meets Available Drinking Water Screening Criteria" if drinking else "Good River Water Quality Under Selected Screening Criteria"
        explanation = ("The measured applicable parameters are within the selected screening limits." if drinking else "Under the configured CPCB Class B organised outdoor bathing screening context, the available applicable measurements meet the criteria used by this profile. This is not a determination that bathing is safe.")
        next_steps = ("This limited screening is not a potability decision. Arrange full laboratory testing before confirming drinking-water suitability." if drinking else "Continue monitoring and use broader, site-appropriate testing for any intended-use decision.")
    limitations = DRINKING_LIMITATION if drinking else RIVER_LIMITATION
    if not good:
        good_summary = "No applicable parameter has enough valid measurements to report as meeting criteria."
    else:
        good_summary = ", ".join(good)
    attention_summary = "; ".join(f"{item['parameter']}: {item['status']} ({item['value']} {item['unit']}; {item['limit']})" for item in attention) or "None identified in the available valid readings."
    missing_summary = ", ".join(missing_partial) or (", ".join(required_missing) if required_missing else "No missing applicable readings in this selection.")
    return {
        "profile": profile,
        "status": overall,
        "title": title,
        "explanation": explanation,
        "meeting": good_summary,
        "attention": attention_summary,
        "missing": missing_summary,
        "required_missing": required_missing,
        "next_steps": next_steps,
        "limitations": limitations,
        "parameters": parameter_results,
        "observation_count": len(records),
        "source_description": "Actual observation records processed by AquaSense; source identity is reported separately.",
    }
