import os
from pathlib import Path
import json

# Base directory of the project
BASE_DIR = Path(__file__).resolve().parent.parent

# Application details
APP_NAME = "Gourity Assistant"
APP_VERSION = "0.1.0"

# Directories
LOGS_DIR = os.path.join(BASE_DIR, "logs")
DB_DIR = os.path.join(BASE_DIR, "database")

# Ensure critical directories exist
os.makedirs(LOGS_DIR, exist_ok=True)
os.makedirs(DB_DIR, exist_ok=True)

# Configuration Directory for Setup State
CONFIG_DIR = os.path.join(BASE_DIR, "config")
os.makedirs(CONFIG_DIR, exist_ok=True)

SETUP_STATE_FILE = os.path.join(CONFIG_DIR, "setup_state.json")

def get_setup_state() -> dict:
    if not os.path.exists(SETUP_STATE_FILE):
        return {}
    try:
        with open(SETUP_STATE_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return {}

def update_setup_state(key: str, value: bool):
    state = get_setup_state()
    state[key] = value
    try:
        with open(SETUP_STATE_FILE, "w") as f:
            json.dump(state, f, indent=4)
    except Exception as e:
        print(f"Error saving config: {e}")

def is_setup_completed() -> bool:
    state = get_setup_state()
    # Setup is complete only if the final validation was reached
    return state.get("setup_completed", False)

# Logging configuration
LOG_LEVEL = "DEBUG"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
