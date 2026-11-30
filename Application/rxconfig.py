"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      rxconfig.py
Purpose:     Configure the NutriSpoke Reflex application.

Description:
    Sets the application name and registers the sitemap, Tailwind, and Radix
    theme plugins.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
"""

import reflex as rx
import os
from pathlib import Path
from reflex.environment import environment

# Vault and temporary-file writes must not restart the development backend:
# its encryption key deliberately exists only in server memory.
_runtime_data_directory = Path(__file__).resolve().parent / "User Data"
_runtime_data_directory.mkdir(exist_ok=True)
# Reflex separates this setting with colons, including on Windows. Use a
# relative path so the drive-letter colon is not interpreted as a separator.
_runtime_reload_path = Path(os.path.relpath(_runtime_data_directory, Path.cwd()))
_reload_exclusions = environment.REFLEX_HOT_RELOAD_EXCLUDE_PATHS.get()
if _runtime_data_directory not in {path.resolve() for path in _reload_exclusions}:
    environment.REFLEX_HOT_RELOAD_EXCLUDE_PATHS.set([*_reload_exclusions, _runtime_reload_path])

config = rx.Config(
    app_name="nutrispoke",
    state_manager_mode="memory",
    plugins=[
        rx.plugins.SitemapPlugin(),
        rx.plugins.TailwindV4Plugin(),
        rx.plugins.RadixThemesPlugin(
            theme=rx.theme(
                appearance="light",
                accent_color="jade",
                gray_color="sand",
                radius="medium",
                panel_background="solid",
            )
        ),
    ],
)
