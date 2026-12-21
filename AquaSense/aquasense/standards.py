"""Explicitly scoped assessment rules. Do not treat these as universal limits."""
from .theme import STATUS_COLORS
PROFILES = {
    "River Water Quality": {
        "description": "Indicative screening against CPCB Class B organised outdoor bathing criteria for directly measured pH and dissolved oxygen. This is not a full class assessment; microbiology and BOD are not measured here.",
        "rules": {
            "pH": {"kind": "range", "min": 6.5, "max": 8.5, "label": "CPCB Class B pH range 6.5–8.5"},
            "Dissolved Oxygen (mg/L)": {"kind": "min", "min": 5.0, "label": "CPCB Class B dissolved oxygen ≥ 5 mg/L"},
            "Temperature (°C)": None,
            "Turbidity (NTU)": None,
            "Electrical Conductivity (µS/cm)": None,
        },
    },
    "Drinking Water Quality": {
        "description": "Indicative BIS IS 10500-style checks only where a directly comparable parameter is specified. This is not a potability certification.",
        "rules": {
            "pH": {"kind": "range", "min": 6.5, "max": 8.5, "label": "pH acceptable range 6.5–8.5"},
            "Turbidity (NTU)": {"kind": "max", "max": 1.0, "permissible": 5.0, "label": "Turbidity acceptable 1 NTU; 5 NTU only without an alternate source"},
            "Temperature (°C)": None,
            "Dissolved Oxygen (mg/L)": None,
            "Electrical Conductivity (µS/cm)": None,
        },
    },
}
PARAMETERS = [
    "pH",
    "Temperature (°C)",
    "Dissolved Oxygen (mg/L)",
    "Turbidity (NTU)",
    "Electrical Conductivity (µS/cm)",
]
