"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      profile.py
Purpose:     Profile form state, validation, and saved measurements.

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
from ..backend.user_history import save_user_data
from ..paths import USER_DATA_FOLDER
from .navigation import NavigationState


SEX = ["Male", "Female", "Prefer not to disclose"]


ACTIVITY_LEVELS = ["None", "Low", "Medium", "High", "Extreme"]


HEIGHT_UNITS = ["cm", "in"]


WEIGHT_UNITS = ["kg", "lb"]


def _format_number(value) -> str:
    """Format a finite numeric value for a profile field.

    Args:
        value: Value to validate, format, or assign.

    Returns:
        A compact number string, or an empty string for invalid or nonfinite
        values.
    """
    try:
        number = float(value)
    except (TypeError, ValueError):
        return ""
    if not math.isfinite(number):
        return ""
    if number.is_integer():
        return str(int(number))
    return f"{number:g}"


def _convert_measure(value: str, factor: float) -> str:
    """Convert a displayed measurement while preserving invalid input.

    Args:
        value: Value to validate, format, or assign.
        factor: Multiplier converting the current measurement into the selected
            unit.

    Returns:
        The converted number rounded to two decimals, or the original invalid
        text.
    """
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "" if value in (None, "") else str(value)
    if not math.isfinite(number):
        return "" if value in (None, "") else str(value)
    return _format_number(round(number * factor, 2))


def _clean_name(value) -> str:
    """Collapse whitespace in an optional profile name.

    Args:
        value: Value to validate, format, or assign.

    Returns:
        The normalized name, or an empty string for an absent value.
    """
    return " ".join(str(value or "").split())


class ProfileState(rx.State):
    editing: bool = False
    name: str = ""
    sex: str = ""
    activity_level: str = "Low"
    height: str = ""
    height_unit: str = "cm"
    weight: str = ""
    weight_unit: str = "kg"
    age: str = ""
    name_error: str = ""
    sex_error: str = ""
    activity_error: str = ""
    height_error: str = ""
    weight_error: str = ""
    age_error: str = ""
    save_error: str = ""

    @rx.event
    def load_setup(self):
        """Restore saved profile values and select initial setup mode."""
        self.editing = False
        self.load_saved_profile()

    @rx.event
    def load_editor(self):
        """Restore saved profile values and select editing mode."""
        self.editing = True
        self.load_saved_profile()

    @rx.event
    def load_saved_profile(self):
        """Restore supported saved profile values and clear field errors."""
        try:
            with open(USER_DATA_FOLDER / "user_data.json", "r", encoding="utf-8") as f:
                saved = json.load(f)
        except (OSError, json.JSONDecodeError):
            saved = {}
        if not isinstance(saved, dict):
            saved = {}

        self.name = _clean_name(saved.get("name", ""))

        sex = str(saved.get("sex", "") or "")
        self.sex = sex if sex in SEX else ""

        activity = str(saved.get("activity_level", "Low") or "Low")
        self.activity_level = activity if activity in ACTIVITY_LEVELS else "Low"

        self.height = _format_number(saved.get("height", ""))
        self.height_unit = "cm"
        self.weight = _format_number(saved.get("weight", ""))
        self.weight_unit = "kg"
        self.age = _format_number(saved.get("age", ""))

        self.name_error = ""
        self.sex_error = ""
        self.activity_error = ""
        self.height_error = ""
        self.weight_error = ""
        self.age_error = ""

    @rx.event
    def set_name(self, value: str):
        """Update the name field and clear its validation error.

        Args:
            value: New name selection or input text.
        """
        self.name = value
        self.name_error = ""

    @rx.event
    def set_sex(self, value: str):
        """Update the selected sex used by the nutrition calculation.

        Args:
            value: New sex selection or input text.
        """
        self.sex = value

    @rx.event
    def set_activity_level(self, value: str):
        """Update the activity level used by the nutrition calculation.

        Args:
            value: New activity level selection or input text.
        """
        self.activity_level = value

    @rx.event
    def set_height(self, value: str):
        """Update the displayed height and clear its validation error.

        Args:
            value: New height selection or input text.
        """
        self.height = value
        self.height_error = ""

    @rx.event
    def set_height_unit(self, value: str):
        """Convert the displayed height when switching between cm and inches.

        Args:
            value: New height unit selection or input text.
        """
        if value not in HEIGHT_UNITS or value == self.height_unit:
            return
        factor = 2.54 if value == "cm" else 1 / 2.54
        self.height = _convert_measure(self.height, factor)
        self.height_unit = value
        self.height_error = ""

    @rx.event
    def set_weight(self, value: str):
        """Update the displayed weight and clear its validation error.

        Args:
            value: New weight selection or input text.
        """
        self.weight = value
        self.weight_error = ""

    @rx.event
    def set_weight_unit(self, value: str):
        """Convert the displayed weight when switching between kg and pounds.

        Args:
            value: New weight unit selection or input text.
        """
        if value not in WEIGHT_UNITS or value == self.weight_unit:
            return
        factor = 0.45359237 if value == "kg" else 1 / 0.45359237
        self.weight = _convert_measure(self.weight, factor)
        self.weight_unit = value
        self.weight_error = ""

    @rx.event
    def set_age(self, value: str):
        """Update the age field.

        Args:
            value: New age selection or input text.
        """
        self.age = value

    @rx.event
    def cancel(self):
        """Leave the form without saving and return to the appropriate page.

        Returns:
            A redirect to the overview in editing mode or onboarding in setup mode.
        """
        return rx.redirect("/overview" if self.editing else "/onboarding")

    @rx.event
    def submit(self, form_data: dict):
        """Validate and save profile, record target history, and invalidate stale plans.

        Args:
            form_data: Submitted form fields; missing values use the handler
                defaults.

        Returns:
            The next setup event or overview redirect, or None if validation or
            saving fails.
        """
        self.save_error = ""
        self.name_error = ""
        self.sex_error = ""
        self.activity_error = ""
        self.height_error = ""
        self.weight_error = ""
        self.age_error = ""

        name = _clean_name(form_data.get("name", getattr(self, "name", "")))
        if len(name) > 40:
            self.name_error = "Use 40 characters or fewer."

        sex = form_data.get("sex", self.sex) or self.sex
        if sex and sex not in SEX:
            self.sex_error = "Choose one of the listed options."

        activity = form_data.get("activity_level", self.activity_level) or self.activity_level or "Low"
        if activity and activity not in ACTIVITY_LEVELS:
            self.activity_error = "Choose one of the listed options."

        # Blank measurements are optional; supplied values must be valid.
        raw_height = form_data.get("height", self.height)
        height = ""
        if raw_height not in (None, ""):
            try:
                height = float(raw_height)
                height_unit = form_data.get("height_unit", self.height_unit) or self.height_unit
                if height_unit not in HEIGHT_UNITS:
                    self.height_error = "Choose cm or in for the height unit."
                elif height_unit == "in":
                    height *= 2.54
                if not self.height_error and not 90 <= height <= 250:
                    entered = _format_number(float(raw_height))
                    if height_unit == "in":
                        self.height_error = (
                            f"{entered} in is {_format_number(round(height, 1))} cm. "
                            "Enter 35.4-98.4 in."
                        )
                    else:
                        self.height_error = f"{entered} cm is outside 90-250 cm."
            except (TypeError, ValueError):
                self.height_error = "Enter a valid height, or leave it blank."
            if self.height_error:
                height = ""

        raw_weight = form_data.get("weight", self.weight)
        weight = ""
        if raw_weight not in (None, ""):
            try:
                weight = float(raw_weight)
                weight_unit = form_data.get("weight_unit", self.weight_unit) or self.weight_unit
                if weight_unit not in WEIGHT_UNITS:
                    self.weight_error = "Choose kg or lb for the weight unit."
                elif weight_unit == "lb":
                    weight *= 0.45359237
                if not self.weight_error and not 30 <= weight <= 300:
                    entered = _format_number(float(raw_weight))
                    if weight_unit == "lb":
                        self.weight_error = (
                            f"{entered} lb is {_format_number(round(weight, 1))} kg. "
                            "Enter 66.1-661.4 lb."
                        )
                    else:
                        self.weight_error = f"{entered} kg is outside 30-300 kg."
            except (TypeError, ValueError):
                self.weight_error = "Enter a valid weight, or leave it blank."
            if self.weight_error:
                weight = ""

        raw_age = form_data.get("age", self.age)
        age = ""
        if raw_age not in (None, ""):
            try:
                age = float(raw_age)
                if not 13 <= age <= 120 or not age.is_integer():
                    self.age_error = "Enter an age from 13 to 120, or leave it blank."
            except (TypeError, ValueError):
                self.age_error = "Enter a valid age, or leave it blank."
            if self.age_error:
                age = ""

        if any((self.name_error, self.sex_error, self.activity_error, self.height_error, self.weight_error, self.age_error)):
            return

        # Store height and weight in metric units for the rest of the app.
        payload = {
            "name": name,
            "sex": sex,
            "activity_level": activity,
            "height": height,
            "weight": weight,
            "age": age,
        }

        profile_path = USER_DATA_FOLDER / "user_data.json"
        try:
            previous = json.loads(profile_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            previous = None
        try:
            save_user_data("profile", payload)
        except (OSError, ValueError) as exc:
            self.save_error = str(exc) if isinstance(exc, ValueError) else "Could not save profile and history. Try again."
            return
        nutrition_fields = ("sex", "activity_level", "height", "weight", "age")
        previous_nutrition = {
            field: previous.get(field) for field in nutrition_fields
        } if isinstance(previous, dict) else None
        current_nutrition = {field: payload[field] for field in nutrition_fields}
        if previous_nutrition != current_nutrition:
            invalidate_weekly_plan()

        self.name = name
        self.sex = sex if sex in SEX else ""
        self.activity_level = activity if activity in ACTIVITY_LEVELS else "Low"
        self.height = _format_number(height)
        self.height_unit = "cm"
        self.weight = _format_number(weight)
        self.weight_unit = "kg"
        self.age = _format_number(age)

        # Redirect after processing the submitted data.
        return rx.redirect("/overview") if getattr(self, "editing", False) else NavigationState.profile_saved
