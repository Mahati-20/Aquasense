"""Four real Mesa agents implementing a transparent rule-based pipeline."""
from datetime import datetime, timezone
import math
from mesa import Agent, Model

class PipelineAgent(Agent):
    agent_label = "Base Agent"
    def __init__(self, model):
        super().__init__(model)
        self.processed = 0
        self.last_action = "Waiting"
    def log(self, action, record_id=None):
        self.processed += 1
        self.last_action = action
        self.model.activity.append({
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "agent": self.agent_label, "action": action, "record_id": record_id
        })

class SensorAgent(PipelineAgent):
    agent_label = "Sensor Agent"
    def process(self, row):
        self.log("Received observation from source", row.get("record_id"))
        return dict(row)

class DataAgent(PipelineAgent):
    agent_label = "Data Agent"
    def process(self, row):
        clean = dict(row)
        for key in ("pH", "Temperature (°C)", "Dissolved Oxygen (mg/L)", "Turbidity (NTU)", "Electrical Conductivity (µS/cm)", "latitude", "longitude"):
            value = clean.get(key)
            if value in ("", None):
                clean[key] = None
            else:
                try:
                    numeric = float(value)
                    clean[key] = numeric if math.isfinite(numeric) else None
                except (TypeError, ValueError):
                    clean[key] = None
        self.log("Validated and standardised available fields", clean.get("record_id"))
        return clean

class AnalysisAgent(PipelineAgent):
    agent_label = "Analysis Agent"
    def process(self, row):
        from .engine import assess_observation
        result = dict(row)
        result["assessment"] = assess_observation(row, self.model.profile, self.model.custom_rules)
        self.log("Applied selected profile and rule checks", row.get("record_id"))
        return result

class AlertAgent(PipelineAgent):
    agent_label = "Alert Agent"
    def process(self, row):
        result = dict(row)
        result["alerts"] = [
            {"parameter": k, "status": v["status"], "value": v.get("value"), "reason": v["explanation"], "threshold": v["reference"]}
            for k, v in result.get("assessment", {}).items()
            if v["status"] in ("Moderate", "Critical")
        ]
        self.log(f"Generated {len(result['alerts'])} alert(s)", row.get("record_id"))
        return result

class AquaSenseModel(Model):
    def __init__(self, profile="River Water Quality", custom_rules=None):
        super().__init__(rng=7)
        self.profile = profile
        self.custom_rules = custom_rules or {}
        self.activity = []
        self.sensor = SensorAgent(self)
        self.data = DataAgent(self)
        self.analysis = AnalysisAgent(self)
        self.alert = AlertAgent(self)
        self.pipeline = [self.sensor, self.data, self.analysis, self.alert]
    def process_observation(self, row):
        result = dict(row)
        for agent in self.pipeline:
            result = agent.process(result)
        return result
