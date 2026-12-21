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
                status, explanation = "Moderate", f"Above acceptable {limit}, within {permissible} only if no alternate source is available."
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

# Intake bounds mirror the manual form, not regulatory limits.
INPUT_BOUNDS = dict(zip(PARAMETERS, [(0, 14), (-10, 60), (0, 30), (0, 500), (0, 10000)]))


def valid_station(value):
    return isinstance(value, str) and 0 < len(value.strip()) <= 120 and value.isprintable()


def validate_frame(df):
    required = ["station", "timestamp"] + PARAMETERS
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(missing))
    out = df[required + [k for k in ("latitude", "longitude") if k in df]].copy()
    out["station_valid"] = out.station.map(valid_station)
    out["station"] = out.station.astype("string").str.strip()
    out["timestamp"] = pd.to_datetime(out.timestamp.astype(str), format="ISO8601", errors="coerce", utc=True)
    out["timestamp_valid"] = out.timestamp.notna()
    out["invalid_parameter_cells"] = 0
    out["missing_parameter_count"] = 0
    out["coordinates_valid"] = True
    for key, bounds in {**INPUT_BOUNDS, "latitude": (-90, 90), "longitude": (-180, 180)}.items():
        if key not in out:
            out[key] = np.nan
        raw = out[key]
        blank = raw.isna() | raw.astype(str).str.strip().eq("")
        numeric = pd.to_numeric(raw, errors="coerce")
        invalid = ~blank & (~numeric.between(*bounds) | raw.map(lambda v: isinstance(v, bool)))
        if key in PARAMETERS:
            out["invalid_parameter_cells"] += invalid.astype(int)
            out["missing_parameter_count"] += blank.astype(int)
        else:
            out["coordinates_valid"] &= ~invalid
        out[key] = numeric.mask(invalid | blank).astype(float)
    out["coordinates_valid"] &= out.latitude.isna() == out.longitude.isna()
    out["row_valid"] = (out.timestamp_valid & out.station_valid & out.coordinates_valid
                        & out.invalid_parameter_cells.eq(0) & out.missing_parameter_count.lt(len(PARAMETERS)))
    out["record_id"] = range(1, len(out) + 1)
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
    if series.timestamp.nunique() < 2:
        return pd.DataFrame(columns=["timestamp", "forecast"]), "Distinct observation times are required."
    if series.timestamp.max().value + periods * 3600000000000 > pd.Timestamp.max.value:
        return pd.DataFrame(columns=["timestamp", "forecast"]), "Projection exceeds the supported timestamp range."
    origin = series.timestamp.min()
    x = np.array([(t.value - origin.value) / 3.6e12 for t in series.timestamp])
    y = series[parameter].to_numpy(dtype=float)
    slope, intercept = np.polyfit(x, y, 1)
    # The horizon is expressed in hours. Emit hourly estimates so 24 h, 7 d,
    # and 30 d selectors mean those durations regardless of sample frequency.
    future_x = x[-1] + np.arange(1, periods + 1)
    future_y = slope * future_x + intercept
    future_ts = [series["timestamp"].max() + pd.Timedelta(i, unit="h") for i in range(1, periods+1)]
    message = (f"Linear trend estimate from {len(series)} observations, {series.timestamp.min()} to "
               f"{series.timestamp.max()}. Uncertainty is not quantified.")
    low, high = INPUT_BOUNDS[parameter]
    if not np.isfinite(future_y).all() or future_y.min() < low or future_y.max() > high:
        message += " Warning: extrapolation exceeds the supported measurement range."
    return pd.DataFrame({"timestamp": future_ts, "forecast": future_y}), message
