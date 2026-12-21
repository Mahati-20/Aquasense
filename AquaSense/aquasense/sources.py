"""Dataset sources. CPCB endpoint deliberately not guessed or scraped."""
import csv
from pathlib import Path
from io import BytesIO, TextIOWrapper
from zipfile import ZipFile

MAX_ROWS = 5000
MAX_BYTES = 5 * 1024 * 1024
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
    if len(file_bytes) > MAX_BYTES:
        raise ValueError("Split the file into uploads of at most 5 MiB.")
    stream = BytesIO(file_bytes)
    options = dict(nrows=MAX_ROWS + 1, keep_default_na=False, dtype=object)
    try:
        if name.endswith(".csv"):
            if b"\x00" in file_bytes:
                raise ValueError("Save as UTF-8 CSV.")
            with TextIOWrapper(BytesIO(file_bytes), encoding="utf-8-sig", newline="") as text:
                reader = csv.reader(text, strict=True)
                header = next((row for row in reader if row), [])
                if len(header) > 64 or len(set(header)) != len(header):
                    raise ValueError("Only unique column names and up to 64 columns are supported.")
                if any(row and len(row) != len(header) for row in reader):
                    raise ValueError("Row length does not match header.")
            df = pd.read_csv(stream, **options)
        elif name.endswith(".xlsx"):
            with ZipFile(stream) as book:
                if len(book.infolist()) > 512 or sum(f.file_size for f in book.infolist()) > 25000000:
                    raise ValueError("Workbook expands beyond the 25 MB limit. Save one sheet as CSV.")
            stream.seek(0)
            df = pd.read_excel(stream, engine="openpyxl", **options)
        else:
            df = pd.read_excel(stream, engine="xlrd", **options)
    except pd.errors.EmptyDataError as exc:
        raise ValueError("The uploaded file is empty or has no header row.") from exc
    except Exception as exc:
        raise ValueError("Cannot read file. Check the extension and matching row lengths, use up to 64 unique CSV columns, or save one sheet as UTF-8 CSV (5 MiB, 25 MB expanded).") from exc
    if len(df) > MAX_ROWS:
        raise ValueError(f"Split uploads into at most {MAX_ROWS} rows.")
    if not isinstance(df.index, pd.RangeIndex):
        raise ValueError("Check CSV column counts against the header.")
    if df.empty:
        raise ValueError("The uploaded file contains no observation rows.")
    if source_label not in ("Uploaded Dataset", "Uploaded CPCB observations (file)"):
        raise ValueError("Unsupported uploaded source label.")
    validated = validate_frame(df)
    valid = validated.loc[validated.row_valid].copy()
    if valid.empty:
        raise ValueError(f"All {len(df)} rows rejected. Check station, ISO timestamps, coordinate pairs and measurement ranges.")
    clean, duplicates = deduplicate_observations(valid)
    clean.attrs["quality"] = {
        "Received": len(df), "Accepted": len(clean), "Rejected": len(df) - len(valid),
        "Duplicates": duplicates, "Missing measurements": int(validated.missing_parameter_count.sum()),
        "Invalid parameter cells": int(validated.invalid_parameter_cells.sum()),
        "Invalid timestamps": int((~validated.timestamp_valid).sum()),
        "Invalid stations": int((~validated.station_valid).sum()),
        "Invalid coordinates": int((~validated.coordinates_valid).sum()),
    }
    return clean.sort_values("timestamp", kind="stable"), source_label


def spreadsheet_frame(frame, source, profile):
    output = frame.copy()
    output["source"] = source
    output["profile"] = profile
    output["timestamp"] = pd.to_datetime(output.timestamp, utc=True).map(lambda t: t.isoformat())
    output["station"] = output.station.map(
        lambda name: "'" + name if name.lstrip().startswith(("=", "+", "-", "@")) else name
    )
    return output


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
