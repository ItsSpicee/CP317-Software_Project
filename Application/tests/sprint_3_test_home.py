"""HOME-01 checks against real handlers and isolated prototype storage.

Run from Application: python -m unittest discover -s tests -p test_home01.py -v
"""

import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from Application import get_targets as nutrition
from Application import grocery_planner, home, intake, inventory, meal_planner
from Application import navigation
from Application.grocery import GroceryState
from Application.meals import MealState


class TestHome01(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for module, attribute, value in (
            (nutrition, "USER_DATA_FOLDER", self.root),
            (grocery_planner, "USER_DATA_FOLDER", self.root),
            (meal_planner, "USER_DATA_FOLDER", self.root),
            (navigation, "USER_DATA_FOLDER", self.root),
            (inventory, "INVENTORY_FILE", self.root / "inventory.json"),
        ):
            replacement = patch.object(module, attribute, value)
            replacement.start()
            self.addCleanup(replacement.stop)
        self.write("user_data.json", {})
        self.write("user_personalization_data.json", {})

    def write(self, filename, value):
        path = self.root / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding="utf-8")

    def dashboard(self):
        state = SimpleNamespace(rx_router_session=SimpleNamespace(client_token="test-home"))
        home.OverviewState.load_overview.fn(state)
        return state

    def chart(self):
        state = SimpleNamespace(rx_router_session=SimpleNamespace(client_token="test-home"))
        intake.MacroIntakeState.load_intake.fn(state)
        return state

    def navigation_state(self, *, complete=False, confirmed=False, busy=False):
        grocery_state = SimpleNamespace(busy=busy, reset=Mock())
        meal_state = SimpleNamespace(busy=False, reset=Mock(), _meals=[{"name": "test"}])
        states = {GroceryState: grocery_state, MealState: meal_state}

        async def get_state(state_type):
            return states.setdefault(state_type, SimpleNamespace(reset=Mock()))

        state = SimpleNamespace(complete=complete, reset_confirmation=confirmed,
                                reset_error="", initialized=True, reset=Mock(),
                                get_state=AsyncMock(side_effect=get_state))
        return state, states

    def test_home01_a01_setup_blocks_early_completion(self):
        state = SimpleNamespace(setup_step=1, complete=False, _setup_route=lambda: "/onboarding")
        with patch.object(navigation.rx, "redirect") as redirect:
            navigation.NavigationState.finish.fn(state)
        self.assertFalse(state.complete)
        redirect.assert_called_once_with("/onboarding")

    def test_home01_a02_setup_completion_opens_overview(self):
        state = SimpleNamespace(setup_step=3, complete=False)
        with patch.object(navigation.rx, "redirect") as redirect:
            navigation.NavigationState.finish.fn(state)
        self.assertTrue(state.complete)
        redirect.assert_called_once_with("/overview")

    def test_home01_a03_menu_guard_returns_to_current_setup_step(self):
        state = SimpleNamespace(complete=False, _setup_route=lambda: "/personalize")
        with patch.object(navigation.rx, "redirect") as redirect:
            navigation.NavigationState.guard_menu.fn(state)
        redirect.assert_called_once_with("/personalize")

    def test_home01_a04_empty_dashboard_has_no_saved_summaries(self):
        state = self.dashboard()
        self.assertEqual(state.welcome, "Welcome")
        self.assertFalse(state.has_grocery)
        self.assertFalse(state.has_meals)
        self.assertFalse(state.has_inventory)

    def test_home01_a05_overview_loads_saved_name_and_preferences(self):
        self.write("user_data.json", {"name": "Test User"})
        self.write("user_personalization_data.json", {
            "allergies": ["Peanuts"], "diet_types": ["Vegetarian"],
            "religious_restrictions": ["Halal"],
        })
        state = self.dashboard()
        self.assertEqual(state.welcome, "Welcome, Test User")
        self.assertEqual(state.chips, ["Peanuts", "Vegetarian", "Halal"])

    def test_home01_a06_default_targets_match_overview_with_zero_intake(self):
        targets = nutrition.get_targets()
        state = self.chart()
        self.assertEqual(state.calorie_goal, f'{targets["calories"]:,.0f}')
        self.assertEqual(state.calorie_left, f'{targets["calories"]:,.0f} kcal left')
        for key in ("protein", "carbs", "fat", "fiber"):
            self.assertEqual(getattr(state, key + "_figure"), f'0 / {targets[key]:.0f} g')

    def test_home01_a07_saved_target_change_updates_overview(self):
        self.write("user_personalization_data.json", {"calories": 2000})
        self.assertEqual(nutrition.get_targets()["calories"], 2000)
        self.assertIn("2,000 kcal", self.dashboard().intent_line)
        self.assertEqual(self.chart().calorie_goal, "2,000")

    def test_home01_a08_inventory_summary_counts_categories(self):
        inventory.add("Rice", 500, "dry_goods", session_id="test-home")
        inventory.add("Apple", 200, "produce", session_id="test-home")
        state = self.dashboard()
        self.assertEqual(state.inventory_summary, "2 items in your kitchen")
        self.assertEqual(state.inventory_counts["dry_goods"], 1)
        self.assertEqual(state.inventory_counts["produce"], 1)

    def test_home01_a09_prepared_meals_update_overview_and_intake(self):
        inventory.add("Rice", 500, "dry_goods", session_id="test-home")
        recipe = dict(name="Rice bowl", description="Rice", meal_type="Lunch", servings=1,
                      ingredients=[{"name": "Rice", "quantity_g": 100}],
                      instructions=["Cook rice."], calories=350, protein=7, carbs=80, fat=1, fiber=2)
        saved = meal_planner._save_meals({"meals": [recipe], "notes": ""}, "test-home")
        meal_id = saved["meals"][0]["meal_id"]
        meal_planner.mark_meal_made(meal_id, session_id="test-home")
        self.assertEqual(self.dashboard().meal_names, ["Rice bowl"])
        self.assertEqual(self.chart().calorie_left, "1,869 kcal left")
        meal_planner.unmark_meal_made(meal_id, session_id="test-home")
        self.assertFalse(self.dashboard().has_meals)
        self.assertEqual(self.chart().calorie_left, "2,219 kcal left")

    def test_home01_a10_cancel_reset_preserves_saved_data(self):
        state, _ = self.navigation_state(complete=True, confirmed=True)
        navigation.NavigationState.cancel_reset.fn(state)
        asyncio.run(navigation.NavigationState.reset_profile.fn(state))
        self.assertFalse(state.reset_confirmation)
        self.assertTrue((self.root / "user_data.json").exists())
        state.reset.assert_not_called()

    def test_home01_a11_busy_generation_blocks_reset(self):
        state, _ = self.navigation_state(complete=True, confirmed=True, busy=True)
        asyncio.run(navigation.NavigationState.reset_profile.fn(state))
        self.assertEqual(state.reset_error, "Wait for generation to finish before resetting.")
        self.assertTrue((self.root / "user_data.json").exists())
        state.reset.assert_not_called()

    def test_home01_a12_confirmed_reset_clears_saved_data_and_states(self):
        self.write("sessions/test-home/meal_suggestions.json", {"meals": []})
        state, states = self.navigation_state(complete=True, confirmed=True)
        with patch.object(navigation.rx, "redirect") as redirect:
            asyncio.run(navigation.NavigationState.reset_profile.fn(state))
        self.assertEqual(list(self.root.rglob("*.json")), [])
        for child in states.values():
            child.reset.assert_called_once()
        state.reset.assert_called_once()
        self.assertEqual(states[MealState]._meals, [])
        redirect.assert_called_once_with("/")


if __name__ == "__main__":
    unittest.main(verbosity=2)
