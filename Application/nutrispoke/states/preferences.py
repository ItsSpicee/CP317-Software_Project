"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      preferences.py
Purpose:     Preferences form state and target-affecting choices.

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

from ..backend.grocery_planner import invalidate_weekly_plan
from ..backend.preferences_data import DIETS, FOOD_ALLERGIES, RELIGIOUS_RESTRICTIONS, get_dietary_preferences
from ..backend.user_history import save_user_data
from ..paths import USER_DATA_FOLDER
from .navigation import NavigationState


GOALS = ["Maintenance", "Weight Gain", "Weight Loss"]


class PreferencesState(rx.State):
    editing: bool = False
    allergies: list[str] = []
    diet_types: list[str] = []
    religious_restrictions: list[str] = []
    fiber: float = 30.0
    muscle_gain: bool = False
    calories: str = ""
    current_goal: str = "Maintenance"
    calories_error: str = ""
    goal_error: str = ""
    save_error: str = ""

    @rx.event
    def load_setup(self):
        """Restore saved preferences values and select initial setup mode."""
        self.editing = False
        self.load_saved_preferences()

    @rx.event
    def load_editor(self):
        """Restore saved preferences values and select editing mode."""
        self.editing = True
        self.load_saved_preferences()

    @rx.event
    def load_saved_preferences(self):
        """Restore supported saved preferences values and clear field errors."""
        try:
            with open(USER_DATA_FOLDER / "user_personalization_data.json", "r", encoding="utf-8") as f:
                saved_data = json.load(f)
        except (OSError, json.JSONDecodeError):
            saved_data = {}
        if not isinstance(saved_data, dict):
            saved_data = {}

        try:
            value = float(saved_data.get("fiber", 30))
        except (TypeError, ValueError):
            value = 30.0
        self.fiber = min(max(value, 0.0), 100.0) if math.isfinite(value) else 30.0
        stored_muscle_gain = saved_data.get("muscle_gain")
        self.muscle_gain = stored_muscle_gain if isinstance(stored_muscle_gain, bool) else False

        raw_calories = saved_data.get("calories", "")
        if raw_calories in (None, ""):
            self.calories = ""
        else:
            try:
                calories = float(raw_calories)
                self.calories = (
                    str(int(calories))
                    if math.isfinite(calories) and calories.is_integer()
                    else ""
                )
            except (TypeError, ValueError):
                self.calories = ""

        goal = str(saved_data.get("current_goal", "Maintenance") or "Maintenance")
        self.current_goal = goal if goal in GOALS else "Maintenance"

        selections = get_dietary_preferences(saved_data, strict=False)
        self.allergies = selections["allergies"]
        self.diet_types = selections["diet_types"]
        self.religious_restrictions = selections["religious_restrictions"]
        self.calories_error = ""
        self.goal_error = ""

    @rx.event
    def set_calories(self, value: str):
        """Update the optional manual daily calorie target field.

        Args:
            value: Value to validate, format, or assign.
        """
        self.calories = value

    @rx.event
    def set_current_goal(self, value: str):
        """Update the selected calorie-goal preference.

        Args:
            value: Value to validate, format, or assign.
        """
        self.current_goal = value

    @rx.event
    def set_muscle_gain(self, checked: bool):
        """Update the preference that shifts energy toward protein.

        Args:
            checked: Whether the corresponding preference is selected.
        """
        self.muscle_gain = checked

    @rx.event
    def toggle_allergy(self, allergy: str, checked: bool):
        """Add or remove a supported allergy from the selected restrictions.

        Args:
            allergy: Supported food-allergy label.
            checked: Whether the corresponding preference is selected.
        """
        if allergy not in FOOD_ALLERGIES:
            return
        if checked and allergy not in self.allergies:
            self.allergies.append(allergy)
        elif not checked and allergy in self.allergies:
            self.allergies.remove(allergy)

    @rx.event
    def toggle_diet(self, diet: str, checked: bool):
        """Add or remove a supported dietary pattern from the selected diets.

        Args:
            diet: Supported dietary-pattern label.
            checked: Whether the corresponding preference is selected.
        """
        if diet not in DIETS:
            return
        if checked and diet not in self.diet_types:
            self.diet_types.append(diet)
        elif not checked and diet in self.diet_types:
            self.diet_types.remove(diet)

    @rx.event
    def set_fiber(self, value: list[int | float]):
        """Update the daily fiber goal from the slider's first value.

        Args:
            value: Slider values whose first entry is the daily fiber target in
                grams.
        """
        self.fiber = value[0]

    @rx.event
    def toggle_religious_restriction(self, restriction: str, checked: bool):
        """Add or remove a supported religious dietary restriction.

        Args:
            restriction: Supported religious dietary restriction.
            checked: Whether the corresponding preference is selected.
        """
        if restriction not in RELIGIOUS_RESTRICTIONS:
            return
        if checked and restriction not in self.religious_restrictions:
            self.religious_restrictions.append(restriction)
        elif not checked and restriction in self.religious_restrictions:
            self.religious_restrictions.remove(restriction)

    @rx.var
    def fiber_label(self) -> str:
        """Format the current daily fiber goal as a whole number.

        Returns:
            The fiber goal in grams without its unit suffix.
        """
        return f"{float(self.fiber):.0f}"

    @rx.event
    def cancel(self):
        """Leave the form without saving and return to the appropriate page.

        Returns:
            A redirect to the overview in editing mode or onboarding in setup mode.
        """
        return rx.redirect("/overview" if self.editing else "/onboarding")

    @rx.event
    def submit(self, form_data):
        """Validate and save preferences, record target history, and invalidate stale
        plans.

        Args:
            form_data: Submitted form fields; missing values use the handler
                defaults.

        Returns:
            The next setup event or overview redirect, or None if validation or
            saving fails.
        """
        self.save_error = ""
        self.calories_error = ""
        self.goal_error = ""

        raw_calories = form_data.get("calories", self.calories)
        calories = ""
        if raw_calories not in (None, ""):
            try:
                calories = float(raw_calories)
                if (
                    not math.isfinite(calories)
                    or not 0 <= calories <= 10_000
                    or not calories.is_integer()
                ):
                    self.calories_error = "Enter a whole number from 0 to 10,000, or leave it blank."
            except (TypeError, ValueError):
                self.calories_error = "Enter a valid calorie target, or leave it blank."

        current_goal = (
            form_data.get("current_goal", self.current_goal) or self.current_goal or "Maintenance"
        )
        if current_goal and current_goal not in GOALS:
            self.goal_error = "Choose one of the listed options."

        if any((self.calories_error, self.goal_error)):
            return

        self.fiber = min(max(float(self.fiber), 0.0), 100.0)
        payload = {
            "calories": calories,
            "current_goal": current_goal,
            "muscle_gain": bool(self.muscle_gain),
            **get_dietary_preferences({
                "allergies": list(self.allergies),
                "diet_types": list(self.diet_types),
                "religious_restrictions": list(getattr(self, "religious_restrictions", [])),
            }),
            "fiber": self.fiber,
        }

        preferences_path = USER_DATA_FOLDER / "user_personalization_data.json"
        try:
            previous = json.loads(preferences_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            previous = None
        try:
            save_user_data("preferences", payload)
        except (OSError, ValueError) as exc:
            self.save_error = str(exc) if isinstance(exc, ValueError) else "Could not save preferences and history. Try again."
            return
        if previous != payload:
            invalidate_weekly_plan()

        self.calories = "" if calories in ("", None) else str(int(calories))
        self.current_goal = current_goal

        return rx.redirect("/overview") if self.editing else NavigationState.preferences_saved
