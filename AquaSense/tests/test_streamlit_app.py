"""Automated end-to-end and unit verification tests for the AquaSense Streamlit application.

Uses Python compilation, direct backend execution, and Streamlit AppTest headless automation.
"""

import io
import unittest
from pathlib import Path
import pandas as pd

from streamlit.testing.v1 import AppTest

from aquasense.standards import PARAMETERS, PROFILES
from aquasense.engine import assess_observation, overall_status, forecast_series, validate_frame
from aquasense.agents import AquaSenseModel, SensorAgent, DataAgent, AnalysisAgent, AlertAgent
from aquasense.database import load_observations, read_table, update_alert, save_run
from aquasense.analytics import filter_observations, monthly_summary, seasonal_summary
from aquasense.interpretation import build_interpretation
from aquasense.reports import generate_pdf_report
from aquasense.sources import load_sample, load_upload, cpcb_connection_status


class StreamlitAppVerificationTests(unittest.TestCase):
    """Test suite covering the Streamlit application integration, state management, and backend functionality."""

    def test_imports_and_assets(self):
        """Test that streamlit_app imports cleanly and required assets exist."""
        import streamlit_app
        self.assertTrue(hasattr(streamlit_app, "main"))
        self.assertTrue(streamlit_app.HERO_PATH.is_file(), f"Missing hero image at {streamlit_app.HERO_PATH}")

    def test_database_records_preserved(self):
        """Test that existing database records remain intact and readable."""
        dataset_obs = load_observations("Dataset")
        manual_obs = load_observations("Manual")
        self.assertGreaterEqual(len(dataset_obs), 1, "Dataset observations must exist in database")
        # Check observation structure
        sample = dataset_obs[0]
        self.assertIn("payload", sample)
        self.assertIn("station", sample["payload"])
        for p in PARAMETERS:
            self.assertIn(p, sample["payload"])

    def test_four_agents_pipeline_execution(self):
        """Test that all four Mesa agents execute sequentially in the pipeline with real data exchange."""
        model = AquaSenseModel(profile="River Water Quality", custom_rules={})
        self.assertEqual(len(model.pipeline), 4)
        agent_names = [agent.agent_label for agent in model.pipeline]
        self.assertEqual(agent_names, ["Sensor Agent", "Data Agent", "Analysis Agent", "Alert Agent"])

        test_row = {
            "station": "Test Station",
            "timestamp": "2026-11-22T10:00:00Z",
            "pH": 7.4,
            "Temperature (°C)": 24.0,
            "Dissolved Oxygen (mg/L)": 6.8,
            "Turbidity (NTU)": 1.2,
            "Electrical Conductivity (µS/cm)": 410.0,
            "record_id": "test-agent-1",
        }
        res = model.process_observation(test_row)
        self.assertIn("assessment", res)
        self.assertIn("alerts", res)
        self.assertGreaterEqual(len(model.activity), 4)
        logged_agents = {a["agent"] for a in model.activity}
        self.assertEqual(logged_agents, {"Sensor Agent", "Data Agent", "Analysis Agent", "Alert Agent"})

    def test_both_water_quality_profiles(self):
        """Test both River Water Quality and Drinking Water Quality assessment rules and boundaries."""
        # 1. Normal values in range
        normal_row = {
            "station": "Clean Station",
            "timestamp": "2026-11-22T10:00:00Z",
            "pH": 7.5,
            "Temperature (°C)": 22.0,
            "Dissolved Oxygen (mg/L)": 6.5,
            "Turbidity (NTU)": 0.8,
            "Electrical Conductivity (µS/cm)": 350.0,
        }
        river_normal = assess_observation(normal_row, "River Water Quality")
        drinking_normal = assess_observation(normal_row, "Drinking Water Quality")
        self.assertEqual(river_normal["pH"]["status"], "Good")
        self.assertEqual(river_normal["Dissolved Oxygen (mg/L)"]["status"], "Good")
        self.assertEqual(drinking_normal["Turbidity (NTU)"]["status"], "Good")

        # 2. Critical values
        critical_row = {
            "station": "Polluted Station",
            "timestamp": "2026-11-22T10:00:00Z",
            "pH": 5.8,  # Below 6.5 -> Critical
            "Temperature (°C)": 28.0,
            "Dissolved Oxygen (mg/L)": 3.0,  # Below 5.0 -> Critical in River
            "Turbidity (NTU)": 6.0,  # Above permissible 5.0 -> Critical in Drinking
            "Electrical Conductivity (µS/cm)": 1500.0,
        }
        river_crit = assess_observation(critical_row, "River Water Quality")
        drinking_crit = assess_observation(critical_row, "Drinking Water Quality")
        self.assertEqual(river_crit["pH"]["status"], "Critical")
        self.assertEqual(river_crit["Dissolved Oxygen (mg/L)"]["status"], "Critical")
        self.assertEqual(drinking_crit["Turbidity (NTU)"]["status"], "Critical")

        # 3. Missing/N/A values
        missing_row = {
            "station": "Sparse Station",
            "timestamp": "2026-11-22T10:00:00Z",
            "pH": None,
            "Temperature (°C)": 20.0,
            "Dissolved Oxygen (mg/L)": None,
            "Turbidity (NTU)": None,
            "Electrical Conductivity (µS/cm)": None,
        }
        river_missing = assess_observation(missing_row, "River Water Quality")
        self.assertEqual(river_missing["pH"]["status"], "N/A")
        self.assertEqual(river_missing["Dissolved Oxygen (mg/L)"]["status"], "N/A")

        # 4. Potability disclaimer verification
        interp = build_interpretation([normal_row], "Drinking Water Quality")
        self.assertIn("does not establish potability", interp["limitations"].lower())

    def test_user_mode_manual_addition_and_persistence(self):
        """Test adding a manual observation, running it through the model, and saving without data loss."""
        from streamlit_app import add_user_reading

        initial_count = len(read_table("SELECT id FROM observations WHERE mode='Manual'"))
        sample_params = {
            "pH": 7.35,
            "Temperature (°C)": 22.0,
            "Dissolved Oxygen (mg/L)": 7.1,
            "Turbidity (NTU)": 0.9,
            "Electrical Conductivity (µS/cm)": 390.0,
        }
        add_user_reading("Unit Test Station", sample_params)
        new_count = len(read_table("SELECT id FROM observations WHERE mode='Manual'"))
        self.assertEqual(new_count, initial_count + 1)

    def test_user_mode_missing_fields_handling(self):
        """Test that manual observations with omitted/None parameters are evaluated cleanly as N/A."""
        from streamlit_app import add_user_reading
        import streamlit as st

        omitted_params = {
            "pH": 7.2,
            "Temperature (°C)": None,
            "Dissolved Oxygen (mg/L)": None,
            "Turbidity (NTU)": 1.2,
            "Electrical Conductivity (µS/cm)": None,
        }
        add_user_reading("Missing Fields Station", omitted_params)
        latest_row = st.session_state.user_rows[-1]
        self.assertIn("assessment", latest_row)
        self.assertEqual(latest_row["assessment"]["Temperature (°C)"]["status"], "N/A")
        self.assertEqual(latest_row["assessment"]["Dissolved Oxygen (mg/L)"]["status"], "N/A")
        self.assertEqual(latest_row["assessment"]["pH"]["status"], "Good")

    def test_analytics_and_forecast_functions(self):
        """Test observation filtering, monthly/seasonal summaries, and trend forecast."""
        df, _ = load_sample()
        filtered = filter_observations(df, date_range="All available dates")
        self.assertFalse(filtered.empty)

        # Monthly summary
        monthly = monthly_summary(filtered)
        self.assertIn("average", monthly.columns)
        self.assertIn("month", monthly.columns)

        # Seasonal summary
        seasonal = seasonal_summary(filtered, "pH")
        self.assertIn("season", seasonal.columns)

        # Forecast
        forecast_df, msg = forecast_series(filtered, "pH", periods=24)
        self.assertEqual(len(forecast_df), 24)
        self.assertIn("forecast", forecast_df.columns)

    def test_simulation_scenarios_and_customization(self):
        """Test simulation run for synthetic presets and custom parameters."""
        from streamlit_app import process_simulation_run, SIMULATION_PRESETS
        for scenario_name in SIMULATION_PRESETS:
            res = process_simulation_run(scenario_name, "River Water Quality")
            self.assertIn("overall_status", res)
            self.assertIn("assessment", res)

        # Test custom parameters
        custom_res = process_simulation_run(
            "Acidic pH", "River Water Quality", custom_values=[4.5, 25.0, 6.0, 2.0, 400.0]
        )
        self.assertEqual(custom_res["pH"], 4.5)
        self.assertEqual(custom_res["assessment"]["pH"]["status"], "Critical")

    def test_all_pdf_report_types_generation(self):
        """Test generating valid PDF reports for all five report categories."""
        df, _ = load_sample()
        rows = df.to_dict(orient="records")

        report_types = [
            "Complete mode report",
            "Station-wise report",
            "Parameter-wise report",
            "Alert summary report",
            "Analytics and trends report",
        ]
        for r_type in report_types:
            pdf_bytes = generate_pdf_report(
                rows,
                report_type=r_type,
                mode="Dataset Mode",
                profile="River Water Quality",
                source="Sample/Demo Data",
            )
            self.assertIsInstance(pdf_bytes, bytes)
            self.assertTrue(pdf_bytes.startswith(b"%PDF"), f"Report {r_type} did not produce a valid PDF")

    def test_alert_update_workflow(self):
        """Test acknowledging and resolving alerts safely."""
        alerts = read_table("SELECT id, acknowledged, resolved FROM alerts LIMIT 1")
        if alerts:
            test_alert = alerts[0]
            alert_id = test_alert["id"]
            # Test update acknowledged
            update_alert(alert_id, acknowledged=1)
            updated = read_table("SELECT acknowledged FROM alerts WHERE id=?", (alert_id,))[0]
            self.assertEqual(updated["acknowledged"], 1)

    def test_cpcb_status(self):
        """Test CPCB connection status reporting."""
        status = cpcb_connection_status()
        self.assertIn("url", status)
        self.assertFalse(status["automatic_fetch_enabled"])

    def test_dataset_upload_validation(self):
        """Test that upload validation catches invalid files and missing columns."""
        # 1. Valid CSV
        valid_csv = "station,timestamp,pH,Temperature (°C),Dissolved Oxygen (mg/L),Turbidity (NTU),Electrical Conductivity (µS/cm)\nStation A,2026-11-22T00:00:00Z,7.2,24,6.5,1.5,450\n"
        df, src = load_upload(valid_csv.encode("utf-8"), "test_valid.csv")
        self.assertEqual(len(df), 1)

        # 2. Missing columns
        invalid_csv = "station,timestamp,pH\nStation B,2026-11-22T00:00:00Z,7.2\n"
        with self.assertRaises(ValueError):
            load_upload(invalid_csv.encode("utf-8"), "test_invalid.csv")

        # 3. Non-tabular format
        with self.assertRaises(ValueError):
            load_upload(b"some random text", "test_bad.txt")

    def test_empty_uploads_have_actionable_validation_errors(self):
        for content, filename in ((b"", "empty.csv"), (b"\n", "blank.csv"), (b"station,timestamp\n", "header_only.csv")):
            with self.subTest(filename=filename), self.assertRaisesRegex(ValueError, "empty|no header|no observation"):
                load_upload(content, filename)

    # --------------------------------------------------
    # STREAMLIT HEADLESS APPTEST AUTOMATION
    # --------------------------------------------------
    def test_headless_apptest_landing_and_navigation(self):
        """Test full headless flow from Landing -> Explore -> Mode Selection -> Dashboard using AppTest."""
        at = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "streamlit_app.py"))
        at.run()
        self.assertFalse(at.exception, f"AppTest raised exception on startup: {at.exception}")

        # Check Landing Page contains explore button
        self.assertEqual(at.session_state["stage"], "landing")
        self.assertGreater(len(at.button), 0)

        # Simulate clicking the EXPLORE button
        explore_btn = next((b for b in at.button if "EXPLORE" in str(b.label)), None)
        self.assertIsNotNone(explore_btn, "EXPLORE button must be present on Landing page")
        explore_btn.click().run()

        # Check that we advanced to Stage 2: Mode Selection
        self.assertEqual(at.session_state["stage"], "mode_selection")

        # Simulate selecting Dataset Mode
        dataset_btn = next((b for b in at.button if "DATASET MODE" in str(b.label)), None)
        self.assertIsNotNone(dataset_btn, "Dataset Mode selection button must be present in Stage 2")
        dataset_btn.click().run()

        # Check that we advanced to Stage 3: Dashboard with Dataset Mode
        self.assertEqual(at.session_state["stage"], "dashboard")
        self.assertEqual(at.session_state["selected_mode"], "Dataset Mode")
        self.assertEqual(at.session_state["selected_page"], "Overview")
        self.assertTrue(at.session_state["dataset_loaded"])
        self.assertFalse(at.exception)


if __name__ == "__main__":
    unittest.main()
