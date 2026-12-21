import io
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
import app

from aquasense.standards import PARAMETERS, PROFILES
from aquasense.engine import assess_observation, forecast_series, overall_status, validate_frame
from aquasense.agents import AquaSenseModel
from aquasense import database, sources
from aquasense.analytics import filter_observations, monthly_summary, seasonal_summary
from aquasense.reports import generate_pdf_report
from pypdf import PdfReader


def reading(**overrides):
    row = {"station": "Test", "timestamp": "2026-01-01T00:00:00Z"}
    row.update(dict(zip(PARAMETERS, [7.0, 20.0, 6.0, 0.0, 0.0])))
    row.update(overrides)
    return row


class AssessmentTests(unittest.TestCase):
    def test_both_profiles_assess_only_configured_rules(self):
        row = reading(**{"pH": 9.0, "Turbidity (NTU)": 2.0})
        river = assess_observation(row, "River Water Quality")
        drinking = assess_observation(row, "Drinking Water Quality")
        self.assertEqual(river["pH"]["status"], "Critical")
        self.assertEqual(river["Turbidity (NTU)"]["status"], "Not rated")
        self.assertEqual(drinking["Turbidity (NTU)"]["status"], "Moderate")
        self.assertEqual(len(river), 5)
        self.assertEqual(len(PROFILES), 2)

    def test_missing_and_zero_are_distinct(self):
        result = assess_observation(reading(**{"pH": None, "Turbidity (NTU)": 0}), "Drinking Water Quality")
        self.assertEqual(result["pH"]["status"], "N/A")
        self.assertEqual(result["Turbidity (NTU)"]["status"], "Good")

    def test_overall_status_ignores_not_rated_values(self):
        self.assertEqual(overall_status(assess_observation(reading(), "River Water Quality")), "Good")

    def test_frame_preserves_missing_and_zero_and_flags_bad_timestamp(self):
        frame = validate_frame(pd.DataFrame([reading(**{"pH": None}), reading(**{"pH": 0, "timestamp": "bad"})]))
        self.assertTrue(pd.isna(frame.iloc[0]["pH"]))
        self.assertEqual(frame.iloc[1]["pH"], 0)
        self.assertFalse(frame.iloc[1]["timestamp_valid"])

    def test_forecast_horizon_is_hours_not_sample_intervals(self):
        timestamps = pd.date_range("2026-01-01", periods=6, freq="2h", tz="UTC")
        frame = pd.DataFrame({"timestamp": timestamps, PARAMETERS[0]: np.arange(6.0)})
        forecast, _ = forecast_series(frame, PARAMETERS[0], periods=24)
        self.assertEqual(len(forecast), 24)
        self.assertEqual(forecast.iloc[0]["timestamp"] - timestamps[-1], pd.Timedelta(1, unit="h"))

    def test_short_forecast_explains_insufficient_history(self):
        frame = pd.DataFrame({"timestamp": pd.date_range("2026-01-01", periods=4, tz="UTC"), PARAMETERS[0]: range(4)})
        result, message = forecast_series(frame, PARAMETERS[0])
        self.assertTrue(result.empty)
        self.assertIn("five", message)


class AnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.frame = pd.DataFrame([
            {"station": "A", "timestamp": "2026-01-01T03:00:00Z", "pH": 7.0, "Temperature (°C)": 10, "Dissolved Oxygen (mg/L)": 6, "Turbidity (NTU)": None, "Electrical Conductivity (µS/cm)": 20, "overall_status": "Good"},
            {"station": "B", "timestamp": "2026-01-02T12:00:00Z", "pH": 8.0, "Temperature (°C)": 12, "Dissolved Oxygen (mg/L)": 5, "Turbidity (NTU)": 2, "Electrical Conductivity (µS/cm)": 22, "overall_status": "Critical"},
            {"station": "A", "timestamp": "2026-03-01T00:00:00Z", "pH": None, "Temperature (°C)": 15, "Dissolved Oxygen (mg/L)": 7, "Turbidity (NTU)": 3, "Electrical Conductivity (µS/cm)": 24, "overall_status": "Moderate"},
        ])

    def test_date_and_station_filters_and_custom_validation(self):
        filtered = filter_observations(self.frame, "Custom date range", ["A"], "2026-01-01", "2026-01-01")
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered.iloc[0].station, "A")
        with self.assertRaises(ValueError):
            filter_observations(self.frame, "Custom date range", ["A"], "2026-02-01", "2026-01-01")
        with self.assertRaises(ValueError):
            filter_observations(self.frame, "Custom date range", ["A"])

    def test_relative_date_filter_and_empty_results(self):
        filtered = filter_observations(self.frame, "Last 24 hours", now="2026-01-03T00:00:00Z")
        self.assertEqual(len(filtered), 1)
        empty = filter_observations(self.frame, "Custom date range", ["B"], "2025-01-01", "2025-01-02")
        self.assertTrue(empty.empty)
        self.assertTrue(filter_observations(self.frame, stations=[]).empty)

    def test_monthly_summary_excludes_missing_and_counts_abnormal(self):
        summary = monthly_summary(self.frame)
        jan = summary[(summary.month == "2026-01") & (summary.parameter == "pH")].iloc[0]
        self.assertEqual(jan["average"], 7.5)
        self.assertEqual(jan["observations"], 2)
        self.assertEqual(jan["missing"], 0)
        self.assertEqual(jan["abnormal"], 1)
        turbidity = summary[(summary.month == "2026-01") & (summary.parameter == "Turbidity (NTU)")].iloc[0]
        self.assertEqual(turbidity["missing"], 1)

    def test_seasonal_summary_and_empty(self):
        summary = seasonal_summary(self.frame, "pH")
        self.assertIn("Winter", summary.season.tolist())
        self.assertIn("Pre-monsoon", summary.season.tolist())
        self.assertTrue(seasonal_summary(self.frame.iloc[:0], "pH").empty)


class PdfReportTests(unittest.TestCase):
    def test_pdf_reopens_with_mode_scoped_content(self):
        rows = [{"station": "Dataset Station", "timestamp": "2026-01-01T00:00:00Z", "overall_status": "Good", **dict(zip(PARAMETERS, [7.0, 20.0, 6.0, 1.0, 100.0]))}]
        pdf = generate_pdf_report(rows, mode="Dataset Mode", source="Uploaded Dataset", profile="River Water Quality")
        reader = PdfReader(io.BytesIO(pdf))
        self.assertGreaterEqual(len(reader.pages), 1)
        content = " ".join(page.extract_text() or "" for page in reader.pages)
        self.assertIn("Dataset Station", content)
        self.assertIn("Dataset Mode", content)
        self.assertIn("Water Quality Interpretation", content)

    def test_pdf_empty_report_is_readable(self):
        reader = PdfReader(io.BytesIO(generate_pdf_report([], mode="Manual Mode", report_type="Alert summary report")))
        self.assertIn("No observations", " ".join(page.extract_text() or "" for page in reader.pages))

    def test_station_report_excludes_other_stations(self):
        rows = [{"station": name, "timestamp": "2026-01-01T00:00:00Z", "overall_status": "Good", **dict(zip(PARAMETERS, [7, 20, 6, 1, 100]))} for name in ["Keep", "Exclude"]]
        text = " ".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(generate_pdf_report(rows, report_type="Station-wise report", filters={"station": "Keep"}))).pages)
        self.assertIn("Keep", text)
        self.assertNotIn("Exclude", text)

    def test_pdf_contains_profile_specific_interpretation(self):
        rows = [{"station": "Tap", "timestamp": "2026-01-01T00:00:00Z", "overall_status": "Good", **dict(zip(PARAMETERS, [7.0, 20.0, 6.0, .5, 100.0]))}]
        text = " ".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(generate_pdf_report(rows, mode="Manual Mode", profile="Drinking Water Quality"))).pages)
        self.assertIn("Meets Available Drinking Water Screening Criteria", text)
        self.assertIn("does not establish potability", text)


class SimulationControlsTests(unittest.TestCase):
    def test_controls_advance_pause_resume_and_reset_without_deleting_history(self):
        temp_db = Path.cwd() / "aquasense_sim_controls_test.sqlite3"
        previous = (app.sim_status.value, app.simulation_step.value, list(app.simulation_playback.value), app.sim_result.value)
        try:
            with patch.object(database, "DB_PATH", temp_db):
                app.simulation_action("Reset")
                app.simulation_action("Start")
                self.assertEqual(app.simulation_step.value, 1)
                app.simulation_action("Pause")
                self.assertEqual(app.sim_status.value, "Paused")
                app.simulation_action("Resume")
                self.assertEqual(app.simulation_step.value, 2)
                app.simulation_action("Single step")
                self.assertEqual(app.simulation_step.value, 3)
                self.assertEqual(len(database.load_observations("Simulation")), 3)
                app.simulation_action("Reset")
                self.assertEqual(app.simulation_step.value, 0)
                self.assertEqual(len(database.load_observations("Simulation")), 3)
                self.assertEqual(database.read_table("SELECT COUNT(*) AS n FROM observations WHERE mode='Dataset'")[0]["n"], 0)
                self.assertEqual(database.read_table("SELECT COUNT(*) AS n FROM observations WHERE mode='Manual'")[0]["n"], 0)
        finally:
            app.sim_status.value, app.simulation_step.value, app.simulation_playback.value, app.sim_result.value = previous
            temp_db.unlink(missing_ok=True)


class PipelineAndPersistenceTests(unittest.TestCase):
    def test_all_four_mesa_agents_process_and_log_alert(self):
        model = AquaSenseModel("River Water Quality")
        result = model.process_observation(reading(**{"Dissolved Oxygen (mg/L)": 2.0}))
        self.assertEqual([agent.agent_label for agent in model.pipeline], ["Sensor Agent", "Data Agent", "Analysis Agent", "Alert Agent"])
        self.assertEqual(len(model.activity), 4)
        self.assertEqual(result["alerts"][0]["parameter"], "Dissolved Oxygen (mg/L)")
        moderate = AquaSenseModel("Drinking Water Quality").process_observation(reading(**{"Turbidity (NTU)": 2.0}))
        self.assertEqual(moderate["alerts"][0]["status"], "Moderate")

    def test_upload_pipeline_flags_duplicates_and_excludes_invalid_timestamps(self):
        test_db = Path.cwd() / "aquasense_upload_test.sqlite3"
        try:
            with patch.object(database, "DB_PATH", test_db):
                frame = pd.DataFrame([
                    reading(),
                    reading(),
                    reading(**{"pH": 8.0}),
                    reading(timestamp="invalid"),
                ])
                validated = validate_frame(frame)
                results, activity, duplicate_count = app.process_frame(
                    validated, "Uploaded Dataset", "River Water Quality", "Dataset"
                )
                self.assertEqual(len(results), 2)
                self.assertEqual(duplicate_count, 1)
                self.assertEqual(len(activity), 8)
                self.assertEqual(database.read_table("SELECT COUNT(*) AS n FROM observations WHERE mode=?", ("Dataset",))[0]["n"], 2)
        finally:
            test_db.unlink(missing_ok=True)

    def test_database_run_alerts_activity_and_alert_updates(self):
        test_db = Path.cwd() / "aquasense_test.sqlite3"
        try:
            with patch.object(database, "DB_PATH", test_db):
                model = AquaSenseModel()
                result = model.process_observation(reading(**{"Dissolved Oxygen (mg/L)": 2.0}))
                result["overall_status"] = overall_status(result["assessment"])
                database.save_run("Manual", "Manual Entry", "River Water Quality", [result], model.activity)
                self.assertEqual(len(database.load_observations("Manual")), 1)
                alerts = database.read_table("SELECT id,acknowledged,resolved FROM alerts WHERE mode=?", ("Manual",))
                self.assertTrue(alerts)
                database.update_alert(alerts[0]["id"], acknowledged=True, resolved=True)
                updated = database.read_table("SELECT acknowledged,resolved FROM alerts WHERE id=?", (alerts[0]["id"],))[0]
                self.assertEqual((updated["acknowledged"], updated["resolved"]), (1, 1))
                self.assertEqual(database.read_table("SELECT COUNT(*) AS n FROM agent_activity WHERE mode=?", ("Manual",))[0]["n"], 4)
                self.assertEqual(database.read_table("SELECT COUNT(*) AS n FROM observations WHERE mode=?", ("Dataset",))[0]["n"], 0)
                database.update_alert(alerts[0]["id"], acknowledged=True, resolved=True)
        finally:
            test_db.unlink(missing_ok=True)

    def test_sample_and_csv_upload(self):
        frame, source = sources.load_sample()
        self.assertEqual(source, "Sample/Demo Data")
        self.assertEqual(len(frame.columns.intersection(PARAMETERS)), 5)
        csv_bytes = pd.DataFrame([reading()]).to_csv(index=False).encode("utf-8")
        uploaded, label = sources.load_upload(csv_bytes, "test.csv")
        self.assertEqual(label, "Uploaded Dataset")
        cpcb_frame, cpcb_label = sources.load_upload(csv_bytes, "official-export.csv", "Uploaded CPCB observations (file)")
        self.assertEqual(cpcb_label, "Uploaded CPCB observations (file)")
        self.assertEqual(len(cpcb_frame), 1)
        self.assertEqual(len(uploaded), 1)

    def test_dataset_pipeline_processes_sample_and_is_idempotent(self):
        test_db = Path.cwd() / "aquasense_sample_test.sqlite3"
        try:
            with patch.object(database, "DB_PATH", test_db):
                frame, source = sources.load_sample()
                model = AquaSenseModel()
                results = []
                for _, record in frame.loc[frame["timestamp_valid"]].iterrows():
                    result = model.process_observation(record.to_dict())
                    result["overall_status"] = overall_status(result["assessment"])
                    results.append(result)
                database.save_run("Dataset", source, "River Water Quality", results, model.activity)
                database.save_run("Dataset", source, "River Water Quality", results, model.activity)
                self.assertEqual(len(database.load_observations("Dataset")), len(frame))
                self.assertEqual(database.read_table("SELECT COUNT(*) AS n FROM agent_activity WHERE mode=?", ("Dataset",))[0]["n"], len(frame) * 4)
                self.assertEqual(database.read_table("SELECT COUNT(*) AS n FROM observations WHERE mode=?", ("Manual",))[0]["n"], 0)
        finally:
            test_db.unlink(missing_ok=True)

    def test_reprocessing_legacy_measurement_does_not_duplicate_it(self):
        test_db = Path.cwd() / "aquasense_legacy_test.sqlite3"
        try:
            with patch.object(database, "DB_PATH", test_db):
                model = AquaSenseModel()
                result = model.process_observation(reading(**{"Dissolved Oxygen (mg/L)": 2.0}))
                result["overall_status"] = overall_status(result["assessment"])
                database.save_run("Dataset", "Sample/Demo Data", "River Water Quality", [result], model.activity)
                old_payload = {key: value for key, value in result.items() if key not in ("timestamp_valid", "missing_parameter_count", "invalid_parameter_cells")}
                with database.connection() as con:
                    con.execute("UPDATE observations SET payload=?", (json.dumps(old_payload, indent=2),))
                database.save_run("Dataset", "Sample/Demo Data", "River Water Quality", [result], model.activity)
                self.assertEqual(len(database.load_observations("Dataset")), 1)
        finally:
            test_db.unlink(missing_ok=True)

    def test_excel_upload_when_writer_dependency_is_available(self):
        try:
            buffer = io.BytesIO()
            pd.DataFrame([reading()]).to_excel(buffer, index=False)
        except ImportError:
            self.skipTest("openpyxl is not installed in the current interpreter")
        uploaded, label = sources.load_upload(buffer.getvalue(), "test.xlsx")
        self.assertEqual(label, "Uploaded Dataset")
        self.assertEqual(len(uploaded), 1)

    def test_simulation_pipeline_is_persisted_in_its_own_mode(self):
        test_db = Path.cwd() / "aquasense_sim_test.sqlite3"
        try:
            with patch.object(database, "DB_PATH", test_db):
                result = app.process_simulation("Low dissolved oxygen", "River Water Quality")
                self.assertEqual(result["overall_status"], "Critical")
                self.assertEqual(len(database.load_observations("Simulation")), 1)
                self.assertEqual(database.read_table("SELECT COUNT(*) AS n FROM agent_activity WHERE mode=?", ("Simulation",))[0]["n"], 4)
                self.assertEqual(database.read_table("SELECT COUNT(*) AS n FROM observations WHERE mode=?", ("Dataset",))[0]["n"], 0)
        finally:
            test_db.unlink(missing_ok=True)

    def test_csv_and_excel_exports_open_and_contain_measurements(self):
        test_db = Path.cwd() / "aquasense_export_test.sqlite3"
        try:
            with patch.object(database, "DB_PATH", test_db):
                row = app.process_simulation("High turbidity", "Drinking Water Quality")
                csv_bytes, excel_bytes = app.create_export_files([row], "Sample/Demo Data")
                csv = pd.read_csv(io.BytesIO(csv_bytes))
                excel = pd.read_excel(io.BytesIO(excel_bytes), sheet_name="Observations")
                self.assertEqual(csv.loc[0, "source"], "Sample/Demo Data")
                self.assertEqual(excel.loc[0, "Turbidity (NTU)"], 18.0)
                self.assertEqual(list(csv.columns[-5:]), PARAMETERS)
        finally:
            test_db.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
