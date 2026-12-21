"""Dataset sources. CPCB endpoint deliberately not guessed or scraped."""
from pathlib import Path
import pandas as pd
from .engine import validate_frame
from .standards import PARAMETERS

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_PATH = ROOT / "data" / "sample_water_quality.csv"
CPCB_URL = "https://rtwqmsdb1.cpcb.gov.in/"

def load_sample():
    df = pd.read_csv(SAMPLE_PATH)
    return validate_frame(df), "Sample/Demo Data"

def load_upload(file_bytes, filename, source_label="Uploaded Dataset"):
    name = filename.lower()
    if not name.endswith((".csv", ".xlsx", ".xls")):
        raise ValueError("Please upload a CSV or Excel file.")
    if not file_bytes:
        raise ValueError("The uploaded file is empty.")
    try:
        if name.endswith(".csv"):
            df = pd.read_csv(__import__("io").BytesIO(file_bytes))
        else:
            df = pd.read_excel(__import__("io").BytesIO(file_bytes))
    except pd.errors.EmptyDataError as exc:
        raise ValueError("The uploaded file is empty or has no header row.") from exc
    except pd.errors.ParserError as exc:
        raise ValueError(f"Unable to parse the uploaded file: {exc}") from exc
    if df.empty:
        raise ValueError("The uploaded file contains no observation rows.")
    if source_label not in ("Uploaded Dataset", "Uploaded CPCB observations (file)"):
        raise ValueError("Unsupported uploaded source label.")
    return validate_frame(df), source_label


def deduplicate_observations(frame):
    """Drop exact repeated readings while preserving distinct values at the same station and time."""
    keys = ["station", "timestamp"] + [
        column for column in PARAMETERS if column in frame.columns
    ] + [column for column in ("latitude", "longitude") if column in frame.columns]
    duplicate_mask = frame.duplicated(subset=keys, keep="first")
    return frame.loc[~duplicate_mask].copy(), int(duplicate_mask.sum())


def cpcb_connection_status():
    return {
        "label": "CPCB public dashboard",
        "url": CPCB_URL,
        "status": "Public dashboard link available; machine-readable endpoint not verified",
        "automatic_fetch_enabled": False,
    }
