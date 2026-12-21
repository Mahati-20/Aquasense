from io import BytesIO
from pathlib import Path
import os
import sqlite3
import time

import pandas as pd
import pytest
import xlwt
from pypdf import PdfReader
from streamlit.testing.v1 import AppTest

from aquasense import database as db
from aquasense.agents import AquaSenseModel
from aquasense.engine import forecast_series
from aquasense.privacy import store, bind_session, backup, expire
from aquasense.reports import generate_pdf_report
from aquasense.sources import load_sample, load_upload, spreadsheet_frame, MAX_ROWS, MAX_BYTES
from aquasense.standards import PARAMETERS


def example():
    frame, _ = load_sample()
    return frame[["station", "timestamp", *PARAMETERS, "latitude", "longitude"]].iloc[:1].copy()


def csv(frame):
    return frame.to_csv(index=False).encode()


def test_quality_and_limits():
    row = example()
    dirty = pd.concat([row, row, row.assign(station=" "), row.assign(pH="bad"),
                       row.assign(latitude=91), row.assign(timestamp="bad"), row.assign(pH=None)])
    result, _ = load_upload(csv(dirty), "data.csv")
    quality = result.attrs["quality"]
    assert (quality["Received"], quality["Accepted"], quality["Rejected"], quality["Duplicates"]) == (7, 2, 4, 1)
    assert quality["Missing measurements"] == quality["Invalid parameter cells"] == 1
    for value in ["NaN", "inf", 15, -1]:
        with pytest.raises(ValueError):
            load_upload(csv(row.assign(pH=value)), "bad.csv")
    with pytest.raises(ValueError):
        load_upload(b"x" * (MAX_BYTES + 1), "big.csv")
    big = row.iloc[[0] * (MAX_ROWS + 1)].copy()
    big["station"] = [str(i) for i in range(len(big))]
    with pytest.raises(ValueError):
        load_upload(csv(big), "big.csv")
    assert len(load_upload(csv(big.iloc[:-1]), "full.csv")[0]) == MAX_ROWS


def test_excel_and_exports():
    row = example().assign(station="=Station")
    out = spreadsheet_frame(row, "Uploaded Dataset", "River Water Quality")
    assert out.station.iloc[0].startswith("'")
    stream = BytesIO()
    out.to_excel(stream, index=False)
    assert len(load_upload(stream.getvalue(), "input.xlsx")[0]) == 1
    book = xlwt.Workbook()
    sheet = book.add_sheet("observations")
    for i, values in enumerate([list(out.columns), out.iloc[0].tolist()]):
        for j, value in enumerate(values):
            sheet.write(i, j, value)
    stream = BytesIO()
    book.save(stream)
    assert len(load_upload(stream.getvalue(), "input.xls")[0]) == 1


def test_private_files_backup_and_expiry(tmp_path, monkeypatch):
    monkeypatch.setenv("AQUASENSE_DATA_DIR", str(tmp_path))
    token = store.set(None)
    try:
        first, other = {}, {}
        bind_session(first)
        model = AquaSenseModel()
        result = model.process_observation(example().assign(pH=4).iloc[0].to_dict())
        for mode in ["Dataset", "Manual", "Simulation"]:
            db.save_run(mode, "test", model.profile, [result], model.activity)
        original = store.get()
        bind_session(other)
        db.init_db()
        assert store.get() != original
        for table in ["observations", "alerts", "agent_activity", "processing_runs"]:
            assert db.read_table(f"SELECT * FROM {table}") == []
        db.update_alert(1, resolved=1)
        bind_session(first)
        assert db.read_table("SELECT resolved FROM alerts WHERE id=1")[0]["resolved"] == 0
        archive = tmp_path / "archive.sqlite3"
        backup(original, archive)
        with sqlite3.connect(archive) as con:
            assert con.execute("SELECT count(*) FROM observations").fetchone()[0] == 3
        con.close()
        os.utime(original, (1, 1))
        expire(tmp_path, time.time())
        assert not original.exists() and archive.exists() and other["_private_store"].exists()
    finally:
        store.reset(token)


def test_projection_and_pdf():
    frame = example().iloc[[0] * 6].copy()
    assert forecast_series(frame, "pH")[0].empty
    frame["timestamp"] = pd.date_range("2025-01-01", periods=6, freq="h", tz="UTC")
    frame["pH"] = range(6)
    assert "Warning" in forecast_series(frame, "pH")[1]
    frame["station"] = "River & <Delta> " + "Z" * 98
    pdf = generate_pdf_report(frame.to_dict("records"))
    text = " ".join(page.extract_text() for page in PdfReader(BytesIO(pdf)).pages)
    assert "River & <Delta>" in text and "CPCB" in text


@pytest.mark.parametrize("mode", ["dataset", "user"])
def test_streamlit_routes_and_simulation(mode):
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "streamlit_app.py"), default_timeout=60).run()
    app.button(key="homeStart").click().run()
    assert app.session_state.stage == "mode_selection"
    app.button(key="btn_select_" + mode).click().run()
    assert not app.exception
    assert len(app.radio[0].options) == 9
    for page in app.radio[0].options:
        app.radio[0].set_value(page).run()
        assert not app.exception, page
        if page == "Simulation Controls":
            for action, step in [("Start", 1), ("Pause", 1), ("Resume", 2), ("Stop", 2), ("Single Step", 3), ("Reset Controls", 0)]:
                next(b for b in app.button if b.label.endswith(action)).click().run()
                assert not app.exception and app.session_state.sim_step == step


def test_filters_workflow_and_profile_switch():
    script = str(Path(__file__).resolve().parents[1] / "streamlit_app.py")
    app = AppTest.from_file(script, default_timeout=60).run()
    app.button(key="homeAnalytics").click().run()

    def choose(label, value):
        widget = next(w for w in app.selectbox if w.label == label)
        widget.select(value).run()
        assert not app.exception

    choose("Date Range Filter", "Custom date range")
    assert len(app.date_input) == 2
    for parameter in PARAMETERS:
        choose("Parameter", parameter)
        assert len(app.get("plotly_chart")) >= 2
    choose("Assessment Profile", "Drinking Water Quality")
    assert app.session_state.dataset_results[0]["assessment"][PARAMETERS[3]]["status"] != "Not rated"
    app.radio[0].set_value("Alerts & Notifications").run()
    choose("Alert Severity", "Moderate")
    choose("Parameter Filter", PARAMETERS[3])
    assert app.dataframe[-1].value.criterion.str.contains("NTU").all()
    app.button(key="btn_ack").click().run()
    app.button(key="btn_res").click().run()
    choose("Workflow State", "Resolved")
    assert app.dataframe[-1].value["resolved"].eq(1).all()
    app.radio[0].set_value("Reports & Exports").run()
    choose("Report Type", "Station-wise report")
    choose("Filter Report Station", app.session_state.dataset_results[0]["station"])
    choose("Report Type", "Parameter-wise report")
    choose("Filter Report Parameter", PARAMETERS[3])
    assert len(app.get("download_button")) == 3


def test_anonymous_manual_sessions():
    script = str(Path(__file__).resolve().parents[1] / "streamlit_app.py")
    def visitor():
        app = AppTest.from_file(script, default_timeout=60).run()
        app.button(key="homeStart").click().run()
        app.button(key="btn_select_user").click().run()
        return app

    first = visitor()
    first.text_input[0].set_value("Private Test Station")
    next(b for b in first.button if b.label == "Process and Save Reading").click().run()
    assert first.session_state.user_rows[0]["station"] == "Private Test Station"
    second = visitor()
    assert second.session_state.user_rows == []
    assert second.session_state._private_store != first.session_state._private_store
    first.run()
    assert len(first.session_state.user_rows) == 1


def test_independent_upload_activity(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "actions.sqlite3")
    for station in ["A", "B", "B"]:
        model = AquaSenseModel()
        row = example().iloc[0].to_dict()
        record = model.process_observation(dict(row, station=station, record_id=1, pH=4))
        db.save_run("Dataset", "Uploaded Dataset", model.profile, [record], model.activity)
    assert len(db.read_table("SELECT id FROM agent_activity")) == 8
    assert len(db.read_table("SELECT id FROM alerts")) == 2


def test_shortcut_writes_only_to_visitor(tmp_path, monkeypatch):
    legacy = tmp_path / "unused.sqlite3"
    monkeypatch.setattr(db, "DB_PATH", legacy)
    script = str(Path(__file__).resolve().parents[1] / "streamlit_app.py")
    for shortcut in ["homeAlerts", "homeReports", "homeAnalytics", "homeData"]:
        app = AppTest.from_file(script, default_timeout=60).run()
        app.button(key=shortcut).click().run()
        assert not app.exception
        assert not legacy.exists()
        con = sqlite3.connect(app.session_state._private_store)
        try:
            assert con.execute("SELECT COUNT(*) FROM processing_runs").fetchone()[0] == 1
            assert con.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == len(load_sample()[0])
        finally:
            con.close()
