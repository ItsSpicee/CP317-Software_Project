"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      target_summary.py
Purpose:     Formatted target values shared by the overview and target state.

Description:
    Provides backend support for the responsibilities described above.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
"""

import math

from . import get_targets as nutrition


def _energy_shares(macros: dict[str, float]) -> dict[str, int]:
    """Convert macro grams to whole-number calorie percentages.

    Args:
        macros: Protein, carbohydrate, and fat amounts in grams.

    Returns:
        Protein, carbohydrate, and fat percentages summing to 100, or all
        zeros.
    """
    energy = {
        "protein": max(float(macros["protein"]), 0.0) * 4,
        "carbs": max(float(macros["carbs"]), 0.0) * 4,
        "fat": max(float(macros["fat"]), 0.0) * 9,
    }
    total = sum(energy.values())
    if total <= 0:
        return {name: 0 for name in energy}
    shares = {name: int(round(amount / total * 100)) for name, amount in energy.items()}
    drift = 100 - sum(shares.values())
    if drift:
        largest = max(shares, key=shares.get)
        shares[largest] += drift
    return shares


def _profile_line(user_data: dict) -> str:
    """Format available sex, age, and activity details for display.

    Args:
        user_data: Profile values with weight in kilograms, height in
            centimetres, and age in years; None loads the saved profile.

    Returns:
        A profile summary separated by middle dots.
    """
    parts: list[str] = []
    sex = str(user_data.get("sex", "")).strip()
    if sex:
        parts.append(sex)
    try:
        age = float(user_data.get("age", ""))
        if math.isfinite(age) and nutrition.MIN_AGE <= age <= nutrition.MAX_AGE:
            parts.append(f"{age:.0f} years")
    except (TypeError, ValueError):
        pass
    activity = str(user_data.get("activity_level", "")).strip()
    if activity:
        parts.append(f"{activity} activity")
    return " · ".join(parts)


def _detail_line(personalization: dict) -> str:
    """Format the calorie goal and optional muscle-gain preference.

    Args:
        personalization: Goal, calorie, fiber, and dietary preferences; None
            loads saved preferences.

    Returns:
        A goal summary separated by middle dots.
    """
    parts: list[str] = []
    goal = str(personalization.get("current_goal", "Maintenance")).strip()
    if goal:
        parts.append(goal)
    muscle_gain = personalization.get("muscle_gain", False)
    if muscle_gain:
        parts.append("Muscle Gain")
    return " · ".join(parts)


def _get_target_values() -> dict[str, str | float]:
    """Load daily targets and build shared target-page display values.

    Missing or skipped setup fields use the nutrition module's defaults;
    numeric targets remain unrounded for intake and remaining calculations.

    Returns:
        Unrounded targets, formatted energy shares, and profile and goal
        descriptions.
    """
    user_data = nutrition._load_json(nutrition.USER_DATA_FOLDER / "user_data.json")
    personalization = nutrition._load_json(
        nutrition.USER_DATA_FOLDER / "user_personalization_data.json"
    )
    values = nutrition.get_targets(user_data, personalization)
    shares = _energy_shares(values)

    return {
        "calories": values["calories"],
        "calorie_copy": (
            "Your calorie target" if values["has_manual_target"]
            else "Estimated daily calorie target"
        ),
        "protein": values["protein"],
        "carbs": values["carbs"],
        "fat": values["fat"],
        "fiber": values["fiber"],
        "goal_description": values["goal_description"],
        "protein_width": f"{shares['protein']}%",
        "carbs_width": f"{shares['carbs']}%",
        "fat_width": f"{shares['fat']}%",
        "protein_note": f"{shares['protein']}% of calories",
        "carbs_note": f"{shares['carbs']}% of calories",
        "fat_note": f"{shares['fat']}% of calories",
        "profile_line": _profile_line(user_data),
        "detail_line": _detail_line(personalization),
    }
