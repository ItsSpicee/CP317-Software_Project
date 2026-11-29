"""Stable filesystem locations, independent of a module's package depth."""

from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent.parent
USER_DATA_FOLDER = APP_ROOT / "User Data"
INVENTORY_FILE = USER_DATA_FOLDER / "inventory.json"
ENV_FILE = APP_ROOT / ".env" / "variables.env"
