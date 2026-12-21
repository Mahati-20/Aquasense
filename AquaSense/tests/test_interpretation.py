import unittest

from aquasense.engine import assess_observation, overall_status
from aquasense.interpretation import build_interpretation
from aquasense.standards import PARAMETERS


def assessed(profile, **values):
    row = {"station": "Test station", "timestamp": "2026-01-01T00:00:00Z"}
    row.update(dict(zip(PARAMETERS, [7.0, 20.0, 6.0, 0.5, 300.0])))
    row.update(values)
    row["assessment"] = assess_observation(row, profile)
    row["overall_status"] = overall_status(row["assessment"])
    return row


class WaterQualityInterpretationTests(unittest.TestCase):
    def test_drinking_profile_meets_available_criteria_with_limitations(self):
        result = build_interpretation([assessed("Drinking Water Quality")], "Drinking Water Quality")
        self.assertEqual(result["title"], "Meets Available Drinking Water Screening Criteria")
        self.assertIn("does not establish potability", result["limitations"])
        self.assertEqual(next(x for x in result["parameters"] if x["parameter"] == "Temperature (°C)")["status"], "Not Rated")

    def test_drinking_profile_failure_names_values_limits_and_safe_next_step(self):
        result = build_interpretation([assessed("Drinking Water Quality", **{"pH": 9.2, "Turbidity (NTU)": 6.0})], "Drinking Water Quality")
        self.assertEqual(result["title"], "Does Not Meet Drinking Water Screening Criteria")
        self.assertIn("pH", result["attention"])
        self.assertIn("9.2", result["attention"])
        self.assertIn("verified safe water source", result["next_steps"])

    def test_drinking_profile_missing_values_are_not_passes(self):
        result = build_interpretation([assessed("Drinking Water Quality", **{"pH": None, "Turbidity (NTU)": None})], "Drinking Water Quality")
        self.assertEqual(result["status"], "Insufficient Data")
        self.assertEqual(result["title"], "Drinking Water Suitability Cannot Be Determined")
        self.assertNotIn("pH", result["meeting"])

    def test_river_profile_good_attention_and_insufficient_results(self):
        good = build_interpretation([assessed("River Water Quality")], "River Water Quality")
        bad = build_interpretation([assessed("River Water Quality", **{"pH": 9.0, "Dissolved Oxygen (mg/L)": 3.0})], "River Water Quality")
        missing = build_interpretation([assessed("River Water Quality", **{"pH": None, "Dissolved Oxygen (mg/L)": None})], "River Water Quality")
        self.assertEqual(good["title"], "Good River Water Quality Under Selected Screening Criteria")
        self.assertEqual(bad["title"], "River Water Quality Requires Attention")
        self.assertIn("Dissolved Oxygen", bad["attention"])
        self.assertEqual(missing["title"], "River Water Quality Cannot Be Fully Assessed")
        self.assertNotIn("potable", good["title"].lower())

    def test_mode_scoped_rows_remain_independent(self):
        dataset = [assessed("River Water Quality")]
        manual = [assessed("River Water Quality", **{"pH": 5.0})]
        dataset_result = build_interpretation(dataset, "River Water Quality")
        manual_result = build_interpretation(manual, "River Water Quality")
        self.assertEqual(dataset_result["status"], "Good")
        self.assertEqual(manual_result["status"], "Critical")
        self.assertEqual(dataset_result["observation_count"], 1)


if __name__ == "__main__":
    unittest.main()
