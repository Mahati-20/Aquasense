import unittest
from pathlib import Path
from unittest.mock import patch

import solara
from ipywidgets import Widget

from aquasense import database


@solara.component
def ApplicationRoot():
    """Use the same page-dependent layout selected by Solara's router."""
    import app
    return app.Layout(children=[app.Page()])


def rendered_widget_content(root):
    """Collect text and HTML from the widget tree returned by Solara."""
    parts, pending, seen = [], [root], set()
    while pending:
        item = pending.pop()
        if id(item) in seen:
            continue
        seen.add(id(item))
        if isinstance(item, str):
            parts.append(item)
        elif isinstance(item, Widget):
            for name in ("template", "value", "description", "label"):
                value = getattr(item, name, None)
                if isinstance(value, str):
                    if name == "template" and "<template>" in value:
                        value = value.split("<template>", 1)[1].split("</template>", 1)[0]
                    parts.append(value)
            pending.extend(getattr(item, "children", ()) or ())
    return "\n".join(parts)


def rendered_widgets(root):
    widgets, pending, seen = [], [root], set()
    while pending:
        item = pending.pop()
        if id(item) in seen:
            continue
        seen.add(id(item))
        if isinstance(item, Widget):
            widgets.append(item)
            pending.extend(getattr(item, "children", ()) or ())
    return widgets


class SolaraRouteTests(unittest.TestCase):
    def test_light_theme_overrides_global_and_component_surfaces(self):
        import app
        self.assertIn("color-scheme:light", app.css)
        self.assertIn("#root", app.css)
        self.assertIn(".v-navigation-drawer", app.css)
        self.assertIn(".v-toolbar, .v-app-bar", app.css)
        self.assertIn(".v-field", app.css)
        self.assertIn(".v-field__outline__start", app.css)
        self.assertIn(".v-card, .v-sheet", app.css)
        self.assertIn("var(--aqua-app-bg) !important", app.css)

    def test_landing_page_component_tree_is_standalone_and_loads_supplied_art(self):
        import app
        previous_page = app.page.value
        try:
            app.page.value = "Landing"
            root, context = solara.render_fixed(ApplicationRoot(), handle_error=False)
            try:
                content = rendered_widget_content(root)
                self.assertNotIn("Workspace", content)
                self.assertNotIn("Data & Reporting", content)
                self.assertIn("--aqua-app-bg: #DCEEFF", content)
                self.assertIn("EXPLORE", content)
                self.assertIn("width:100vw", content)
                self.assertIn("height:100dvh", content)
                self.assertIn("top:66%", content)
                for removed_feature in ("Smart Monitoring", "AI-Powered Analysis", "Early Alerts", "Data-Driven Decisions"):
                    self.assertNotIn(removed_feature, content)
                hero_bytes = (Path(app.__file__).parent / "assets" / "aquasense-landing-hero.png").read_bytes()
                self.assertTrue(any(
                    getattr(widget, "format", None) == "png" and bytes(getattr(widget, "value", b"")) == hero_bytes
                    for widget in rendered_widgets(root)
                ))
                self.assertIn("max-width:720px", content)
                self.assertIn("object-fit:cover", content)
                self.assertIn("object-fit:contain", content)
                explore_buttons = [widget for widget in rendered_widgets(root)
                                   if "landing-explore-button" in str(getattr(widget, "class_", ""))]
                self.assertEqual(len(explore_buttons), 1)
                self.assertIn("click", getattr(explore_buttons[0], "_events", []))
                self.assertEqual(context.tracebacks, [])
            finally:
                context.close()
        finally:
            app.page.value = previous_page

    def test_explore_uses_existing_mode_selection_route(self):
        import app
        previous_page = app.page.value
        try:
            app.page.value = "Landing"
            app.explore()
            self.assertEqual(app.page.value, "Choose Mode")
        finally:
            app.page.value = previous_page

    def test_mode_selection_has_two_clickable_choices_without_sidebar(self):
        import app
        previous_page = app.page.value
        try:
            app.page.value = "Choose Mode"
            root, context = solara.render_fixed(ApplicationRoot(), handle_error=False)
            try:
                content = rendered_widget_content(root)
                self.assertIn("Welcome to AquaSense", content)
                self.assertIn("Choose how you want to monitor water quality.", content)
                self.assertIn("Explore and analyse water-quality datasets.", content)
                self.assertIn("Enter readings and monitor water quality manually.", content)
                self.assertNotIn("Workspace", content)
                self.assertNotIn("Data & Reporting", content)
                self.assertIn("width:100vw", content)
                self.assertIn("min-height:100dvh", content)
                cards = [widget for widget in rendered_widgets(root)
                         if "mode-choice-card" in str(getattr(widget, "class_", ""))]
                self.assertEqual(len(cards), 2)
                self.assertTrue(all("click" in getattr(widget, "_events", []) for widget in cards))
                self.assertEqual(context.tracebacks, [])
            finally:
                context.close()
        finally:
            app.page.value = previous_page

    def test_all_pages_render_for_dataset_and_manual_modes(self):
        import app

        test_db = Path.cwd() / "aquasense_routes_test.sqlite3"
        pages = [
            "Landing", "Choose Mode", "Overview", "Live Monitoring",
            "Station Comparison", "Analytics & Trends", "Agent Network",
            "Alerts & Notifications", "Simulation Controls", "Reports & Exports",
            "Data Source",
        ]
        try:
            with patch.object(database, "DB_PATH", test_db):
                app.dataset_loaded.value = False
                app.dataset_results.value = []
                app.dataset_frame.value = None
                app.manual_rows.value = []
                app.select_mode("Dataset Mode")
                for page in pages:
                    app.page.value = page
                    root, context = solara.render_fixed(ApplicationRoot(), handle_error=False)
                    try:
                        self.assertIsNotNone(root, page)
                        self.assertEqual(context.tracebacks, [], page)
                        content = rendered_widget_content(root)
                        if page not in ("Landing", "Choose Mode"):
                            self.assertIn("Workspace", content, page)
                        if page == "Choose Mode":
                            self.assertIn("Welcome to AquaSense", content)
                        if page == "Overview":
                            self.assertIn("Water Quality Interpretation", content)
                        if page == "Analytics & Trends":
                            self.assertIn("Monthly summaries", content)
                        if page == "Reports & Exports":
                            self.assertIn("Download PDF report", content)
                    finally:
                        context.close()

                app.select_mode("Manual Mode")
                app.page.value = "Overview"
                root, context = solara.render_fixed(ApplicationRoot(), handle_error=False)
                try:
                    self.assertIsNotNone(root, "empty Manual Overview")
                finally:
                    context.close()
                app.add_manual()
                for page in pages[2:]:
                    app.page.value = page
                    root, context = solara.render_fixed(ApplicationRoot(), handle_error=False)
                    try:
                        self.assertIsNotNone(root, page)
                        self.assertEqual(context.tracebacks, [], page)
                        content = rendered_widget_content(root)
                        self.assertIn("Workspace", content, page)
                        if page == "Overview":
                            self.assertIn("Water Quality Interpretation", content)
                    finally:
                        context.close()
        finally:
            test_db.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
