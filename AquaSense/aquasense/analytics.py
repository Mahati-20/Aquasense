"""Pure, non-mutating analytics filters and summaries for observations."""
import pandas as pd

from .standards import PARAMETERS


DATE_RANGES = ["All available dates", "Last 24 hours", "Last 7 days", "Last 30 days", "Last 90 days", "Custom date range"]
SEASONS = {"Winter": (12, 1, 2), "Pre-monsoon": (3, 4, 5), "Monsoon": (6, 7, 8, 9), "Post-monsoon": (10, 11)}


def filter_observations(frame, date_range="All available dates", stations=None, start=None, end=None, now=None):
    """Return a filtered copy; custom end dates include the full UTC day."""
    df = frame.copy()
    if df.empty:
        return df
    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce", utc=True)
    df = df.loc[df.timestamp.notna()].copy()
    if stations is not None:
        df = df.loc[df.station.isin(stations)].copy()
    if date_range in ("Last 24 hours", "Last 7 days", "Last 30 days", "Last 90 days"):
        hours = {"Last 24 hours": 24, "Last 7 days": 168, "Last 30 days": 720, "Last 90 days": 2160}[date_range]
        end_time = pd.Timestamp(now or pd.Timestamp.now(tz="UTC"))
        end_time = end_time.tz_localize("UTC") if end_time.tzinfo is None else end_time.tz_convert("UTC")
        df = df.loc[df.timestamp.between(end_time - pd.Timedelta(value=hours, unit="h"), end_time)].copy()
    elif date_range == "Custom date range":
        if not start or not end:
            raise ValueError("Select both a start date and an end date.")
        first, last = pd.Timestamp(start), pd.Timestamp(end)
        if last < first:
            raise ValueError("End date must be on or after start date.")
        first = first.tz_localize("UTC") if first.tzinfo is None else first.tz_convert("UTC")
        last = last.tz_localize("UTC") if last.tzinfo is None else last.tz_convert("UTC")
        last_exclusive = last + pd.Timedelta(1, unit="D")
        df = df.loc[(df.timestamp >= first) & (df.timestamp < last_exclusive)].copy()
    return df.sort_values("timestamp").reset_index(drop=True)


def monthly_summary(frame):
    """Monthly per-parameter stats, excluding missing/invalid values."""
    if frame.empty:
        return pd.DataFrame(columns=["month", "parameter", "average", "minimum", "maximum", "observations", "missing", "abnormal"])
    df = frame.copy()
    df["timestamp"] = pd.to_datetime(df.timestamp, errors="coerce", utc=True)
    df = df.loc[df.timestamp.notna()].copy()
    df["month"] = df.timestamp.dt.strftime("%Y-%m")
    records = []
    for month, group in df.groupby("month", sort=True):
        for param in PARAMETERS:
            values = pd.to_numeric(group[param], errors="coerce")
            if "assessment" in group:
                statuses = group["assessment"].map(lambda assessment: (assessment or {}).get(param, {}).get("status") if isinstance(assessment, dict) else None)
                abnormal = int(statuses.isin(["Moderate", "Critical"]).sum())
            else:
                abnormal = int(group.loc[values.notna(), "overall_status"].isin(["Moderate", "Critical"]).sum()) if "overall_status" in group else 0
            records.append({"month": month, "parameter": param, "average": values.mean(), "minimum": values.min(), "maximum": values.max(), "observations": int(values.notna().sum()), "missing": int(values.isna().sum()), "abnormal": abnormal})
    return pd.DataFrame(records)


def seasonal_summary(frame, parameter):
    if parameter not in PARAMETERS:
        raise ValueError("Choose one of the five monitored parameters.")
    columns = ["season_year", "season", "parameter", "average", "minimum", "maximum", "observations", "missing", "abnormal"]
    if frame.empty:
        return pd.DataFrame(columns=columns)
    df = frame.copy()
    df["timestamp"] = pd.to_datetime(df.timestamp, errors="coerce", utc=True)
    df = df.loc[df.timestamp.notna()].copy()
    month = df.timestamp.dt.month
    df["season"] = ""
    for name, months in SEASONS.items():
        df.loc[month.isin(months), "season"] = name
    # December belongs to the winter that continues into the next calendar year.
    df["season_year"] = df.timestamp.dt.year + (month == 12).astype(int)
    values = pd.to_numeric(df[parameter], errors="coerce")
    df["_value"] = values
    rows = []
    for (year, season), group in df.groupby(["season_year", "season"], sort=True):
        valid = group._value.dropna()
        if "assessment" in group:
            statuses = group["assessment"].map(lambda assessment: (assessment or {}).get(parameter, {}).get("status") if isinstance(assessment, dict) else None)
            abnormal = int(statuses.isin(["Moderate", "Critical"]).sum())
        else:
            abnormal = int(group.loc[group._value.notna(), "overall_status"].isin(["Moderate", "Critical"]).sum()) if "overall_status" in group else 0
        rows.append({"season_year": year, "season": season, "parameter": parameter, "average": valid.mean(), "minimum": valid.min(), "maximum": valid.max(), "observations": int(valid.size), "missing": int(group._value.isna().sum()), "abnormal": abnormal})
    return pd.DataFrame(rows, columns=columns)
