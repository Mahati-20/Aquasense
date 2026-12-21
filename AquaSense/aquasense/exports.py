"""One immutable export snapshot per visitor, replaced only after a complete build."""
from hashlib import sha256
from io import BytesIO
from pickle import dumps
from typing import NamedTuple

from .reports import generate_pdf_report


class Exports(NamedTuple):
    fingerprint: bytes
    csv: bytes
    excel: bytes
    pdf: bytes


def report_exports(state, frame, rows, **options):
    # Serialize server-side inputs for hashing only. Never deserialize uploaded bytes.
    csv = frame.to_csv(index=False).encode("utf-8")
    digest = sha256(csv)
    digest.update(dumps((rows, options), protocol=5))
    key = digest.digest()
    previous = state.get("_report_exports")
    if previous is not None and previous.fingerprint == key:
        return previous

    excel = BytesIO()
    frame.to_excel(excel, engine="openpyxl", index=False, sheet_name="Observations")
    pdf = generate_pdf_report(rows, **options)
    snapshot = Exports(key, csv, excel.getvalue(), pdf)
    state["_report_exports"] = snapshot
    return snapshot
