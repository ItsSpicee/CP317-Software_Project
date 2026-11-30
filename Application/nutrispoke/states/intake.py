"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      intake.py
Purpose:     Overview nutrition totals and the shared daily ring state.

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

import json
import math

import reflex as rx

from ..backend import meal_planner as planner
from ..backend.target_summary import _get_target_values
from ..backend.user_history import data_session


MACRO_KEYS = ("protein", "carbs", "fat", "fiber", "calories")


def _ring_progress(intake: float, goal: float) -> str:
    """Format an intake-to-goal fill ratio capped visually at 100%.

    Args:
        intake: Consumed nutrient amount used for the comparison.
        goal: Target amount in the same units as intake.

    Returns:
        The ratio as a string, or zero when the goal is not positive.
    """
    if goal <= 0:
        return "0"
    return f"{min(1.0, intake / goal):.4f}"


def _made_macro_intake(session_id: str) -> dict[str, float]:
    """Sum today's completed-meal nutrients, tolerating unreadable history.

    Args:
        session_id: Data-session identifier used to select saved records.

    Returns:
        Energy in kilocalories and other nutrient totals in grams; absent data
        is zero.
    """
    totals = {key: 0.0 for key in MACRO_KEYS}
    try:
        data = {"meals": planner.get_made_meals(session_id)}
    except (OSError, ValueError, json.JSONDecodeError):
        return totals

    meals = data.get("meals", [])
    if not isinstance(meals, list):
        return totals

    for meal in meals:
        if not isinstance(meal, dict):
            continue
        for key in MACRO_KEYS:
            try:
                amount = float(meal.get(key, 0))
            except (TypeError, ValueError):
                continue
            if math.isfinite(amount) and amount > 0:
                totals[key] += amount
    return totals


class IntakeDisplayMixin(rx.State, mixin=True):
    """Home nutrition totals from targets and today's dated meal record."""

    calories: str = "0"
    calorie_goal: str = "0"
    calorie_figure: str = "0 / 0 kcal"
    calorie_left: str = "0 kcal left"
    protein_progress: str = "0"
    protein_figure: str = "0 / 0 g"
    protein_left: str = "0 g left"
    carbs_progress: str = "0"
    carbs_figure: str = "0 / 0 g"
    carbs_left: str = "0 g left"
    fat_progress: str = "0"
    fat_figure: str = "0 / 0 g"
    fat_left: str = "0 g left"
    fiber_progress: str = "0"
    fiber_figure: str = "0 / 0 g"
    fiber_left: str = "0 g left"

    def _apply_intake(self, values: dict, intake: dict):
        """Update intake labels, remaining amounts, and progress-ring fills.

        Args:
            values: Daily nutrition targets with calories in kcal and other
                nutrients in grams.
            intake: Consumed energy in kcal and protein, carbohydrate, fat, and
                fiber grams.
        """

        calorie_goal = max(0.0, float(values["calories"]))
        protein_goal = max(0.0, float(values["protein"]))
        carbs_goal = max(0.0, float(values["carbs"]))
        fat_goal = max(0.0, float(values["fat"]))
        fiber_goal = max(0.0, float(values["fiber"]))

        self.calories = f"{calorie_goal:,.0f}"
        self.calorie_goal = f"{calorie_goal:,.0f}"
        self.calorie_figure = f'{intake["calories"]:,.0f} / {calorie_goal:,.0f} kcal from meals made'
        difference = calorie_goal - intake["calories"]
        self.calorie_left = f'{abs(difference):,.0f} kcal {"left" if difference >= 0 else "over target"}'

        self.protein_progress = _ring_progress(intake["protein"], protein_goal)
        self.protein_figure = f'{intake["protein"]:.0f} / {protein_goal:.0f} g'
        self.protein_left = f'{max(0.0, protein_goal - intake["protein"]):.0f} g left'

        self.carbs_progress = _ring_progress(intake["carbs"], carbs_goal)
        self.carbs_figure = f'{intake["carbs"]:.0f} / {carbs_goal:.0f} g'
        self.carbs_left = f'{max(0.0, carbs_goal - intake["carbs"]):.0f} g left'

        self.fat_progress = _ring_progress(intake["fat"], fat_goal)
        self.fat_figure = f'{intake["fat"]:.0f} / {fat_goal:.0f} g'
        self.fat_left = f'{max(0.0, fat_goal - intake["fat"]):.0f} g left'

        self.fiber_progress = _ring_progress(intake["fiber"], fiber_goal)
        self.fiber_figure = f'{intake["fiber"]:.0f} / {fiber_goal:.0f} g'
        self.fiber_left = f'{max(0.0, fiber_goal - intake["fiber"]):.0f} g left'


class MacroIntakeState(IntakeDisplayMixin, rx.State):
    """Independent overview rings; daily detail is not a child state."""

    @rx.event
    def load_intake(self):
        # Use the Targets page's loader, including defaults for skipped setup.
        """Load daily targets and today's completed-meal totals into display state."""
        values = _get_target_values()
        intake = _made_macro_intake(data_session(self.rx_router_session.client_token or ""))

        self._apply_intake(values, intake)
