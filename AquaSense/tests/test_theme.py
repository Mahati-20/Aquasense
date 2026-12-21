import unittest

from aquasense.theme import (
    THEME, STATUS_COLORS, STATUS_SURFACES, PARAMETER_COLORS,
    AGENT_COLORS, css_variables,
)


class ThemeContractTests(unittest.TestCase):
    def test_core_palette_matches_the_selected_style(self):
        self.assertEqual(THEME["app_bg"], "#DCEEFF")
        self.assertEqual(THEME["secondary_bg"], "#EAF5FF")
        self.assertEqual(THEME["sidebar_bg"], "#C6E3FA")
        self.assertEqual(THEME["panel_bg"], "#D2E9FC")
        self.assertEqual(THEME["card_bg"], "#F4FAFF")
        self.assertEqual(THEME["card_elevated"], "#FFFFFF")
        self.assertEqual(THEME["input_bg"], "#FFFFFF")
        self.assertEqual(THEME["brand_cyan"], "#0784C7")
        self.assertEqual(THEME["turquoise"], "#008F83")
        self.assertEqual(THEME["heading"], "#12304A")

    def test_surface_palette_is_light_and_text_remains_dark(self):
        for key in ("app_bg", "secondary_bg", "sidebar_bg", "panel_bg", "card_bg", "card_elevated", "input_bg"):
            rgb = [int(THEME[key][index:index + 2], 16) for index in (1, 3, 5)]
            self.assertGreater(sum(rgb) / 3, 200, key)
        for key in ("heading", "text", "secondary_text"):
            rgb = [int(THEME[key][index:index + 2], 16) for index in (1, 3, 5)]
            self.assertLess(sum(rgb) / 3, 110, key)

    def test_status_parameter_and_agent_colors_are_fixed(self):
        self.assertEqual(STATUS_COLORS["Good"], "#197A45")
        self.assertEqual(STATUS_COLORS["Moderate"], "#9A5B00")
        self.assertEqual(STATUS_COLORS["Critical"], "#C42F43")
        self.assertEqual(STATUS_SURFACES["Critical"], {"background": "#FDE3E7", "border": "#E99BA6"})
        self.assertEqual(PARAMETER_COLORS["pH"], "#0784C7")
        self.assertEqual(PARAMETER_COLORS["Temperature (°C)"], "#C08300")
        self.assertEqual(PARAMETER_COLORS["Dissolved Oxygen (mg/L)"], "#16834A")
        self.assertEqual(PARAMETER_COLORS["Turbidity (NTU)"], "#8057B5")
        self.assertEqual(PARAMETER_COLORS["Electrical Conductivity (µS/cm)"], "#D45B3F")
        self.assertEqual(AGENT_COLORS["Data Agent"], "#008F83")

    def test_css_variables_are_derived_from_theme(self):
        variables = css_variables()
        self.assertIn("--aqua-app-bg: #DCEEFF;", variables)
        self.assertIn("--aqua-sidebar-bg: #C6E3FA;", variables)
        self.assertIn("--aqua-status-critical-bg: #FDE3E7;", variables)
        self.assertIn("--aqua-param-turbidity: #8057B5;", variables)
        self.assertIn("--aqua-agent-alert: #9A5B00;", variables)
        self.assertNotIn("--aqua-status-n/a", variables)


if __name__ == "__main__":
    unittest.main()
