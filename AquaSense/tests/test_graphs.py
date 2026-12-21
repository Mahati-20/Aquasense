import unittest

import pandas as pd

import app
from aquasense.engine import assess_observation
from aquasense.standards import PARAMETERS
from aquasense.theme import PARAMETER_COLORS


def record(profile, station, timestamp, ph, turbidity):
    row = {"station": station, "timestamp": pd.Timestamp(timestamp, tz="UTC"), "pH": ph, "Temperature (°C)": 20, "Dissolved Oxygen (mg/L)": 6, "Turbidity (NTU)": turbidity, "Electrical Conductivity (µS/cm)": 300}
    row["assessment"] = assess_observation(row, profile)
    return row


class AnalyticsGraphTests(unittest.TestCase):
    def test_parameter_graph_has_units_theme_color_legend_and_valid_thresholds(self):
        previous = app.profile.value
        try:
            app.profile.value = "Drinking Water Quality"
            frame = pd.DataFrame([record(app.profile.value, "A", "2026-01-01", 7.0, .5), record(app.profile.value, "A", "2026-01-02", 7.4, 1.2), record(app.profile.value, "B", "2026-01-02", 7.1, 2.0)])
            ph_fig = app.build_parameter_figure(frame, "pH")
            self.assertIn("pH", ph_fig.layout.title.text)
            self.assertEqual(ph_fig.layout.xaxis.title.text, "Observation timestamp (UTC)")
            self.assertEqual(ph_fig.layout.yaxis.title.text, "pH")
            self.assertEqual(ph_fig.data[0].line.color, PARAMETER_COLORS["pH"])
            self.assertEqual(len(ph_fig.layout.shapes), 2)
            turbidity_fig = app.build_parameter_figure(frame, "Turbidity (NTU)")
            self.assertEqual(turbidity_fig.data[0].line.color, PARAMETER_COLORS["Turbidity (NTU)"])
            self.assertEqual(len(turbidity_fig.layout.shapes), 2)
            self.assertEqual(turbidity_fig.layout.legend.title.text, "Station")
        finally:
            app.profile.value = previous

    def test_empty_graph_and_explanation_use_filtered_observations(self):
        empty = pd.DataFrame(columns=["timestamp", "station", "pH"])
        self.assertIsNone(app.build_parameter_figure(empty, "pH"))
        frame = pd.DataFrame([record("River Water Quality", "A", "2026-01-01", 7.0, 1), record("River Water Quality", "A", "2026-01-02", 8.0, 1)])
        explanation = app.parameter_trend_explanation(frame, "pH")
        self.assertIn("increasing", explanation)
        self.assertIn("2 valid filtered readings", explanation)


if __name__ == "__main__":
    unittest.main()
