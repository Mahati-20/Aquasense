"""Never run legacy integration tests against local operator data."""
from tempfile import TemporaryDirectory
from pathlib import Path
import os

from aquasense import database
from aquasense.agents import AquaSenseModel
from aquasense.sources import load_sample


def pytest_configure(config):
    config.aqua_directory = TemporaryDirectory()
    root = Path(config.aqua_directory.name)
    database.DB_PATH = root / "legacy.sqlite3"
    os.environ["AQUASENSE_DATA_DIR"] = str(root / "sessions")
    # The preservation test requires a populated pre-upgrade database.
    frame, source = load_sample()
    model = AquaSenseModel()
    rows = [model.process_observation(row) for row in frame.to_dict("records")]
    database.save_run("Dataset", source, model.profile, rows, model.activity)
