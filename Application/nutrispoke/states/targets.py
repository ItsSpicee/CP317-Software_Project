"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      targets.py
Purpose:     Current target values exposed to Reflex pages.

Description:
    Provides application state and event handling for the responsibilities
    described above.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
"""

import reflex as rx
import math

from ..backend.target_summary import _get_target_values


def _macro_arcs(widths: dict[str, str]) -> list[dict[str, str]]:
    """Calculate SVG segments from the displayed calorie-share percentages.

    Args:
        widths: Displayed protein, carbohydrate, and fat shares as percentage
            strings.

    Returns:
        Macro segment dictionaries with keys, paths, labels, and shares.
    """
    arcs = []
    start = 0.0
    radius = 36
    for key, label in (("protein", "Protein"), ("carbs", "Carbs"), ("fat", "Fat")):
        share = min(100.0, max(0.0, float(widths[key].rstrip("%"))))
        span = share * 3.6
        gap = min(1.4, span / 5)

        def point(angle):
            """Convert an angle to an SVG point on the macro wheel.

            Args:
                angle: Angle in degrees around the macro wheel.

            Returns:
                A space-separated coordinate string on the radius-36 wheel centered at
                (50, 50).
            """
            radians = math.radians(angle)
            return f"{50 + radius * math.cos(radians):.4f} {50 + radius * math.sin(radians):.4f}"

        path = ""
        if share >= 100:
            path = "M 86 50 A 36 36 0 1 1 14 50 A 36 36 0 1 1 86 50"
        elif share > 0:
            visible = span - 2 * gap
            path = f"M {point(start + gap)} A 36 36 0 {int(visible > 180)} 1 {point(start + span - gap)}"
        arcs.append({"key": key, "label": label, "share": f"{share:g}%", "path": path})
        start += span
    return arcs


class TargetState(rx.State):
    calories: str = "0"
    calorie_copy: str = ""
    protein: str = "0 g"
    carbs: str = "0 g"
    fat: str = "0 g"
    fiber: str = "30 g"
    protein_note: str = ""
    carbs_note: str = ""
    fat_note: str = ""
    protein_width: str = "0%"
    carbs_width: str = "0%"
    fat_width: str = "0%"
    goal_description: str = ""
    profile_line: str = ""
    detail_line: str = ""
    wheel_segments: list[dict[str, str]] = []
    has_energy: bool = False

    @rx.event
    def load_targets(self):
        """Load shared nutrition-target display values into the target state."""
        values = _get_target_values()
        self.calories = f"{float(values['calories']):,.0f}"
        self.calorie_copy = str(values["calorie_copy"])
        self.protein = f"{float(values['protein']):.0f} g"
        self.carbs = f"{float(values['carbs']):.0f} g"
        self.fat = f"{float(values['fat']):.0f} g"
        self.fiber = f"{float(values['fiber']):.0f} g"
        self.protein_note = str(values["protein_note"])
        self.carbs_note = str(values["carbs_note"])
        self.fat_note = str(values["fat_note"])
        self.protein_width = str(values["protein_width"])
        self.carbs_width = str(values["carbs_width"])
        self.fat_width = str(values["fat_width"])
        self.goal_description = str(values["goal_description"])
        self.profile_line = str(values["profile_line"])
        self.detail_line = str(values["detail_line"])
        self.wheel_segments = _macro_arcs({key: str(values[f"{key}_width"]) for key in ("protein", "carbs", "fat")})
        self.has_energy = float(values["calories"]) > 0
