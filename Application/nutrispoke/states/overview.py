"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      overview.py
Purpose:     Overview summaries for the local user's saved data.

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
from ..backend import storage

from ..backend import get_targets as nutrition
from ..backend import grocery_planner, meal_planner
from ..backend import inventory as stock
from ..backend.grocery_planner import read_saved_suggestion as _read_suggestion
from ..backend.target_summary import _get_target_values
from ..backend.user_history import data_session


INVENTORY_LABELS = (
    ("meat", "Meat"),
    ("dairy", "Dairy"),
    ("produce", "Produce"),
    ("dry_goods", "Dry goods"),
)


def _meal_summary(meal: dict) -> dict[str, str]:
    """Identify the dominant energy-providing macro for an overview meal.

    Args:
        meal: Meal record containing recipe and nutrition values.

    Returns:
        The meal name and dominant macro key, or unknown when no energy is
        available.
    """
    energy = {}
    for macro, factor in (("protein", 4), ("carbs", 4), ("fat", 9)):
        try:
            value = float(meal.get(macro, 0))
        except (TypeError, ValueError):
            value = 0
        energy[macro] = max(0, value) * factor if math.isfinite(value) else 0
    dominant = max(energy, key=energy.get) if any(energy.values()) else "unknown"
    return {"name": str(meal["name"]).strip(), "macro": dominant}


class OverviewState(rx.State):
    welcome: str = "Welcome"
    intent_line: str = ""
    chips: list[str] = []
    has_chips: bool = False
    has_grocery: bool = False
    grocery_summary: str = ""
    grocery_counts: dict[str, int] = {key: 0 for key, _label in INVENTORY_LABELS}
    has_meals: bool = False
    meal_names: list[str] = []
    meal_rows: list[dict[str, str]] = []
    has_inventory: bool = False
    inventory_summary: str = ""
    inventory_counts: dict[str, int] = {key: 0 for key, _label in INVENTORY_LABELS}

    @rx.event
    @storage.operation
    async def load_overview(self):
        """Load saved profile, targets, inventory counts, and today's meal summaries."""
        profile = nutrition._load_json(nutrition.USER_DATA_FOLDER / "user_data.json")
        name = " ".join(str(profile.get("name") or "").split())
        self.welcome = f"Welcome, {name}" if name else "Welcome"
        preferences = nutrition._load_json(nutrition.USER_DATA_FOLDER / "user_personalization_data.json")
        targets = _get_target_values()
        self.intent_line = f"{targets['detail_line']} · {float(targets['calories']):,.0f} kcal"
        chips: list[str] = []
        for field in ("allergies", "diet_types", "religious_restrictions"):
            choices = preferences.get(field, [])
            if isinstance(choices, list):
                chips.extend(str(choice).strip() for choice in choices if str(choice).strip())
        self.chips = chips
        self.has_chips = bool(chips)

        session_id = data_session(self.rx_router_session.client_token or "")
        suggestion = _read_suggestion(grocery_planner.suggestion_path(session_id))
        self.grocery_counts = {key: 0 for key, _label in INVENTORY_LABELS}
        purchased = suggestion is not None and await storage.run_in_thread(
            lambda: grocery_planner.is_purchased(suggestion, session_id)
        )
        if suggestion is None or purchased:
            self.has_grocery = False
            self.grocery_summary = ""
        else:
            count = len(suggestion["items"])
            weekly = float(suggestion["estimated_weekly_totals"]["calories"])
            noun = "item" if count == 1 else "items"
            summary = f"{count} {noun} to buy"
            self.has_grocery = True
            self.grocery_summary = f"{summary} · {weekly:,.0f} kcal this week"
            for item in suggestion["items"]:
                self.grocery_counts[item["grocery_type"]] += 1

        names: list[str] = []
        rows: list[dict[str, str]] = []
        try:
            saved = {"meals": meal_planner.get_made_meals(session_id)}
            meals = saved.get("meals", [])
            if isinstance(meals, list):
                names = [
                    str(meal.get("name", "")).strip()
                    for meal in meals
                    if isinstance(meal, dict) and str(meal.get("name", "")).strip()
                ]
                rows = [_meal_summary(meal) for meal in meals
                        if isinstance(meal, dict) and str(meal.get("name", "")).strip()]
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            names = []
        self.meal_names = names
        self.meal_rows = rows
        self.has_meals = bool(names)

        counts = {key: 0 for key, _label in INVENTORY_LABELS}
        try:
            items = stock.get_inventory(session_id=session_id) if session_id else []
        except ValueError:
            items = []
        for item in items:
            kind = item.get("grocery_type")
            if kind in counts:
                counts[kind] += 1
        total = sum(counts.values())
        self.has_inventory = total > 0
        self.inventory_counts = counts
        noun = "item" if total == 1 else "items"
        self.inventory_summary = f"{total} {noun} in your kitchen"
