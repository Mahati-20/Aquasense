"""Root entry point for AquaSense Streamlit Application.
Allows running `streamlit run streamlit_app.py` from the root directory.
"""
import os
import sys
from pathlib import Path

# Add AquaSense to python path
ROOT = Path(__file__).resolve().parent
AQUASENSE_DIR = ROOT / "AquaSense"
if str(AQUASENSE_DIR) not in sys.path:
    sys.path.insert(0, str(AQUASENSE_DIR))

# Change working directory so relative paths (assets, data, sqlite) resolve cleanly
os.chdir(str(AQUASENSE_DIR))

# Import and execute the main application
from streamlit_app import main

if __name__ == "__main__":
    main()
