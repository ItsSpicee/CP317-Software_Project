"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      paths.py
Purpose:     Stable filesystem locations, independent of a module's package
             depth.

Description:
    Supports application initialization and the responsibilities described
    above.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
"""

from pathlib import Path

APP_ROOT = Path(__file__).resolve().parent.parent
USER_DATA_FOLDER = APP_ROOT / "User Data"
INVENTORY_FILE = USER_DATA_FOLDER / "inventory.json"
ENV_FILE = APP_ROOT / ".env" / "variables.env"
