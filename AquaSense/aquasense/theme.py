"""Single source of truth for AquaSense's light-blue visual identity."""

THEME = {
    "app_bg": "#DCEEFF",
    "secondary_bg": "#EAF5FF",
    "sidebar_bg": "#C6E3FA",
    "panel_bg": "#D2E9FC",
    "card_bg": "#F4FAFF",
    "card_alt": "#E7F3FE",
    "card_elevated": "#FFFFFF",
    "input_bg": "#FFFFFF",
    "brand_cyan": "#0784C7",
    "secondary_cyan": "#008EAD",
    "turquoise": "#008F83",
    "deep_turquoise": "#00766E",
    "soft_cyan": "#43B9D8",
    "heading": "#12304A",
    "text": "#12304A",
    "secondary_text": "#405F78",
    "muted_text": "#58748B",
    "disabled_text": "#647E93",
    "input_text": "#183A55",
    "placeholder_text": "#71879A",
    "table_text": "#193B55",
    "border": "#91BCE0",
    "card_border": "#B4D5EF",
    "sidebar_border": "#98C3E5",
    "hover_border": "#0784C7",
    "grid": "#C6DCEF",
    "axis": "#405E78",
    "button_text": "#FFFFFF",
    "disabled_bg": "#D6E5F1",
    "active_nav": "#A9D8F7",
    "nav_hover": "#D9EDFC",
    "nav_icon": "#0878B5",
    "secondary_button_border": "#8EBCE0",
}

STATUS_COLORS = {
    "Good": "#197A45",
    "Moderate": "#9A5B00",
    "Critical": "#C42F43",
    "Insufficient Data": "#60788D",
    "Not rated": THEME["muted_text"],
    "N/A": THEME["disabled_text"],
}

STATUS_SURFACES = {
    "Good": {"background": "#DDF3E7", "border": "#91D0A8"},
    "Moderate": {"background": "#FFF0D6", "border": "#E9BD6D"},
    "Critical": {"background": "#FDE3E7", "border": "#E99BA6"},
    "Insufficient Data": {"background": "#E7EEF4", "border": "#B6C5D1"},
}

PARAMETER_COLORS = {
    "pH": "#0784C7",
    "Temperature (°C)": "#C08300",
    "Dissolved Oxygen (mg/L)": "#16834A",
    "Turbidity (NTU)": "#8057B5",
    "Electrical Conductivity (µS/cm)": "#D45B3F",
}

AGENT_COLORS = {
    "Sensor Agent": "#0784C7",
    "Data Agent": "#008F83",
    "Analysis Agent": "#008EAD",
    "Alert Agent": "#9A5B00",
}


def css_variables():
    """Return CSS custom properties generated from THEME."""
    names = {
        "app_bg": "app-bg", "secondary_bg": "secondary-bg", "sidebar_bg": "sidebar-bg",
        "panel_bg": "panel-bg", "card_bg": "card-bg", "card_alt": "card-alt",
        "card_elevated": "card-elevated", "input_bg": "input-bg", "brand_cyan": "brand-cyan",
        "secondary_cyan": "secondary-cyan", "turquoise": "turquoise", "deep_turquoise": "deep-turquoise",
        "soft_cyan": "soft-cyan", "heading": "heading", "text": "text",
        "secondary_text": "secondary-text", "muted_text": "muted-text", "disabled_text": "disabled-text",
        "input_text": "input-text", "placeholder_text": "placeholder-text", "table_text": "table-text",
        "border": "border", "card_border": "card-border", "sidebar_border": "sidebar-border", "hover_border": "hover-border",
        "grid": "grid", "axis": "axis", "button_text": "button-text", "disabled_bg": "disabled-bg",
        "active_nav": "active-nav", "nav_hover": "nav-hover", "nav_icon": "nav-icon",
        "secondary_button_border": "secondary-button-border",
    }
    lines = [f"--aqua-{names[key]}: {value};" for key, value in THEME.items()]
    for status, color in STATUS_COLORS.items():
        slug = {"Not rated": "not-rated", "N/A": "na", "Insufficient Data": "insufficient-data"}.get(status, status.lower())
        lines.append(f"--aqua-status-{slug}: {color};")
        if status in STATUS_SURFACES:
            lines.append(f"--aqua-status-{slug}-bg: {STATUS_SURFACES[status]['background']};")
            lines.append(f"--aqua-status-{slug}-border: {STATUS_SURFACES[status]['border']};")
    parameter_names = {"pH": "ph", "Temperature (°C)": "temperature", "Dissolved Oxygen (mg/L)": "dissolved-oxygen", "Turbidity (NTU)": "turbidity", "Electrical Conductivity (µS/cm)": "conductivity"}
    lines.extend(f"--aqua-param-{parameter_names[name]}: {color};" for name, color in PARAMETER_COLORS.items())
    agent_names = {"Sensor Agent": "sensor", "Data Agent": "data", "Analysis Agent": "analysis", "Alert Agent": "alert"}
    lines.extend(f"--aqua-agent-{agent_names[name]}: {color};" for name, color in AGENT_COLORS.items())
    return "\n".join(lines)
