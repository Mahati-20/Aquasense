"""Validation, transparent status assessment and non-ML statistical forecasts."""
import math
import numpy as np
import pandas as pd
from .standards import PROFILES, PARAMETERS

def assess_observation(row, profile, custom_rules=None):
    rules = dict(PROFILES[profile]["rules"])
    rules.update(custom_rules or {})
    out = {}
    for param in PARAMETERS:
        value = row.get(param)
        rule = rules.get(param)
        if value is None or pd.isna(value):
            out[param] = {"value": None, "status": "N/A", "reference": rule.get("label") if rule else "No direct reference", "explanation": "No valid observation available."}
            continue
        if not rule:
            out[param] = {"value": value, "status": "Not rated", "reference": "No directly comparable limit configured", "explanation": "Displayed for context; this profile does not assign a regulatory status to this parameter."}
            continue
        kind = rule["kind"]
        if kind == "range":
            if value < rule["min"] or value > rule["max"]:
                status = "Critical"
                explanation = f"Value is outside the configured range {rule['min']}–{rule['max']}."
            else:
                status = "Good"
                explanation = "Value is within the configured reference range."
        elif kind == "min":
            status = "Critical" if value < rule["min"] else "Good"
            explanation = f"Value is {'below' if value < rule['min'] else 'at or above'} the configured minimum {rule['min']}."
        else:
            limit = rule["max"]
            permissible = rule.get("permissible")
            if value <= limit:
                status, explanation = "Good", f"Value is at or below {limit}."
            elif permissible is not None and value <= permissible:
                status, explanation = "Moderate", f"Above acceptable {limit}, but within permissible {permissible}."
            else:
                status, explanation = "Critical", f"Value exceeds the configured limit {permissible or limit}."
        out[param] = {"value": value, "status": status, "reference": rule["label"], "explanation": explanation}
    return out

def overall_status(assessment):
    rated = [v["status"] for v in assessment.values() if v["status"] in ("Good", "Moderate", "Critical")]
    if not rated:
        return "Not rated"
    if "Critical" in rated:
        return "Critical"
    if "Moderate" in rated:
        return "Moderate"
    return "Good"

def validate_frame(df):
    required = ["station", "timestamp"] + PARAMETERS
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(missing))
    out = df.copy()
    out["timestamp"] = pd.to_datetime(out["timestamp"], errors="coerce", utc=True)
    # Keep bad timestamp rows visible so quality reporting can explain exclusions.
    out["timestamp_valid"] = out["timestamp"].notna()
    invalid_cells = 0
    for p in PARAMETERS:
        raw = out[p]
        converted = pd.to_numeric(raw, errors="coerce")
        invalid_cells += int((raw.notna() & converted.isna()).sum())
        out[p] = converted
    if "latitude" not in out: out["latitude"] = pd.NA
    if "longitude" not in out: out["longitude"] = pd.NA
    out["latitude"] = pd.to_numeric(out["latitude"], errors="coerce")
    out["longitude"] = pd.to_numeric(out["longitude"], errors="coerce")
    out["record_id"] = range(1, len(out) + 1)
    out["missing_parameter_count"] = out[PARAMETERS].isna().sum(axis=1)
    out["invalid_parameter_cells"] = invalid_cells
    out["overall_status"] = "Not rated"
    return out

def forecast_series(df, parameter, periods=24):
    """Linear trend extrapolation. Returns estimates, not measured values."""
    if periods <= 0:
        raise ValueError("Forecast periods must be a positive number of hours.")
    series = df[["timestamp", parameter]].dropna().sort_values("timestamp")
    if len(series) < 5:
        return pd.DataFrame(columns=["timestamp", "forecast"]), "At least five valid observations are needed."
    series = series.tail(200)
    x = (series["timestamp"] - series["timestamp"].min()).dt.total_seconds().to_numpy() / 3600
    y = series[parameter].to_numpy(dtype=float)
    slope, intercept = np.polyfit(x, y, 1)
    # The horizon is expressed in hours. Emit hourly estimates so 24 h, 7 d,
    # and 30 d selectors mean those durations regardless of sample frequency.
    future_x = x[-1] + np.arange(1, periods + 1)
    future_y = slope * future_x + intercept
    future_ts = [series["timestamp"].max() + pd.Timedelta(i, unit="h") for i in range(1, periods+1)]
    return pd.DataFrame({"timestamp": future_ts, "forecast": future_y}), "Linear trend estimate; uncertainty is not quantified."
