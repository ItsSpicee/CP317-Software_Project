"""
===============================================================================
NutriSpoke
CP317 - Software Engineering
===============================================================================

Module:      test_sprint_3.py
Purpose:     Sprint 3 tests for preferences, meals, home, inventory, and groceries.

Description:
    Exercises sprint features with isolated storage and simulated AI responses.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
"""

import asyncio
import copy
import json
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, Mock, patch

APP_ROOT = Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from google.genai import types
from nutrispoke.backend import get_targets as nutrition
from nutrispoke.backend import grocery_planner, inventory, meal_planner, storage, user_history
from nutrispoke.states import preferences as prefs, overview as home, intake, navigation
from nutrispoke.states import meals as meal_page
from nutrispoke.states.groceries import GroceryState
from nutrispoke.states.inventory import InventoryState
from nutrispoke.states.meals import MealState

grocery = planner = grocery_planner
meals = mp = meal_planner
OPTIONS = ('Halal', 'Kosher', 'Hindu vegetarian', 'Jain vegetarian')


# Preferences

class TestReligiousRestrictions(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.enterContext(patch.object(storage, "USER_DATA_FOLDER", self.root))
        self.enterContext(patch.object(user_history, "USER_DATA_FOLDER", self.root))
        for module, field, value in (
            (prefs, 'USER_DATA_FOLDER', self.root),
            (grocery, 'USER_DATA_FOLDER', self.root),
            (meals, 'USER_DATA_FOLDER', self.root),
            (inventory, 'INVENTORY_FILE', self.root / 'inventory.json'),
        ):
            p = patch.object(module, field, value)
            p.start()
            self.addCleanup(p.stop)
        (self.root / 'user_data.json').write_text('{}')
        self.path = self.root / 'user_personalization_data.json'
        self.state = self.new_state()
        self.save()
        inventory.add('Rice', 500, 'dry_goods', session_id='test')
        nutrients = dict(calories=350, protein=7, carbs=80, fat=1, fiber=2)
        self.grocery_response = dict(items=[dict(name='Rice', grocery_type='dry_goods',
            quantity_g=100, preparation='dry', **nutrients)], inventory_used=[], notes='Test')
        self.meal_response = dict(meals=[dict(name='Rice bowl', description='Rice',
            meal_type='Lunch', servings=1, ingredients=[dict(name='Rice', quantity_g=100)],
            instructions=['Cook rice.'], **nutrients)], notes='Test')

    def new_state(self):
        return SimpleNamespace(editing=True, allergies=['Milk'], diet_types=['Vegetarian'],
            religious_restrictions=[], fiber=35.0, muscle_gain=True, calories='2000',
            current_goal='Maintenance', calories_error='', goal_error='')

    def save(self):
        with patch.object(prefs, 'invalidate_weekly_plan'):
            prefs.PreferencesState.submit.fn(self.state, {})

    def reload(self):
        restored = self.new_state()
        prefs.PreferencesState.load_saved_preferences.fn(restored)
        return restored

    def grocery_request(self):
        return patch.object(grocery, '_request_suggestion', return_value=copy.deepcopy(self.grocery_response))

    def meal_request(self):
        return patch.object(meals, '_request_meals', return_value=copy.deepcopy(self.meal_response))

    def test_a01_save_each_restriction(self):
        for value in OPTIONS:
            with self.subTest(value=value):
                self.state.religious_restrictions = [value]
                self.save()
                self.assertEqual(self.reload().religious_restrictions, [value])

    def test_a02_save_multiple_restrictions(self):
        self.state.religious_restrictions = ['Kosher', 'Halal', 'Halal']
        self.save()
        self.assertEqual(self.reload().religious_restrictions, ['Halal', 'Kosher'])

    def test_a03_remove_restrictions(self):
        self.state.religious_restrictions = ['Halal', 'Kosher']
        self.save()
        prefs.PreferencesState.toggle_religious_restriction.fn(self.state, 'Halal', False)
        self.save()
        self.assertEqual(self.reload().religious_restrictions, ['Kosher'])
        self.state.religious_restrictions = []
        self.save()
        self.assertEqual(self.reload().religious_restrictions, [])

    def test_a04_preserve_other_preferences(self):
        before = json.loads(self.path.read_text())
        self.state.religious_restrictions = ['Halal']
        self.save()
        after = json.loads(self.path.read_text())
        for field in ('allergies', 'diet_types', 'fiber', 'muscle_gain', 'calories', 'current_goal'):
            self.assertEqual(after[field], before[field], field)

    def test_a05_repeated_and_unknown_checkbox_values(self):
        toggle = prefs.PreferencesState.toggle_religious_restriction.fn
        toggle(self.state, 'Halal', True)
        toggle(self.state, 'Halal', True)
        toggle(self.state, 'Unknown', True)
        toggle(self.state, 'Kosher', False)
        self.assertEqual(self.state.religious_restrictions, ['Halal'])

    def test_a06_older_preferences_without_restrictions(self):
        self.path.write_text(json.dumps({'allergies': ['Milk']}))
        self.assertEqual(self.reload().religious_restrictions, [])
        self.assertEqual(grocery._planning_context([])['religious_restrictions'], [])
        self.assertEqual(meals._meal_context('test')['religious_restrictions'], [])

    def test_a07_invalid_saved_restrictions_block_planners(self):
        for value in ('Halal', None, ['Unknown'], [123], ['Halal', 'Unknown']):
            with self.subTest(value=value):
                self.path.write_text(json.dumps({'religious_restrictions': value}))
                with self.grocery_request() as request:
                    with self.assertRaises(ValueError):
                        grocery.generate_weekly_plan('test')
                    request.assert_not_called()
                with self.meal_request() as request:
                    with self.assertRaises(ValueError):
                        meals.generate_meal_suggestions('Lunch', session_id='test')
                    request.assert_not_called()

    def test_a08_editor_recovers_supported_selections(self):
        self.path.write_text(json.dumps({'religious_restrictions': ['Unknown', 'Kosher', 123, 'Halal']}))
        self.assertEqual(self.reload().religious_restrictions, ['Halal', 'Kosher'])

    def test_a09_grocery_generation_receives_restrictions(self):
        for choices in ([x] for x in OPTIONS):
            with self.subTest(choices=choices):
                self.state.religious_restrictions = choices
                self.save()
                with self.grocery_request() as request:
                    grocery.generate_weekly_plan('test')
                self.assertEqual(request.call_args.args[0]['religious_restrictions'], choices)
                self.assertEqual(request.call_args.args[0]['allergies'], ['Milk'])

    def test_a10_grocery_revision_uses_current_restrictions(self):
        with self.grocery_request():
            grocery.generate_weekly_plan('test')
        data = json.loads(self.path.read_text())
        data['religious_restrictions'] = ['Halal', 'Kosher']
        self.path.write_text(json.dumps(data))
        with self.grocery_request() as request:
            grocery.revise_weekly_plan('Add vegetables', 'test')
        self.assertEqual(request.call_args.args[0]['religious_restrictions'], ['Halal', 'Kosher'])
        self.assertEqual(request.call_args.args[0]['user_feedback'], 'Add vegetables')

    def test_a11_meal_generation_receives_restrictions(self):
        for choices in [[x] for x in OPTIONS] + [['Halal', 'Kosher'], []]:
            with self.subTest(choices=choices):
                self.state.religious_restrictions = choices
                self.save()
                with self.meal_request() as request:
                    meals.generate_meal_suggestions('Lunch', session_id='test')
                payload = request.call_args.args[0]
                self.assertEqual(payload['religious_restrictions'], choices)
                self.assertEqual(payload['allergies'], ['Milk'])
                self.assertEqual(payload['meal_type'], 'Lunch')

    def test_a12_changed_restrictions_clear_old_plans(self):
        with self.grocery_request():
            grocery.generate_weekly_plan('test')
        with self.meal_request():
            meals.generate_meal_suggestions('Lunch', session_id='test')
        before = inventory.get_inventory(session_id='test')
        self.state.religious_restrictions = ['Halal']
        prefs.PreferencesState.submit.fn(self.state, {})
        self.assertFalse(grocery.suggestion_path('test').exists())
        self.assertFalse(meals.suggestion_path('test').exists())
        self.assertEqual(inventory.get_inventory(session_id='test'), before)
        self.assertEqual(self.reload().religious_restrictions, ['Halal'])

# Meals

class TestMealPlanner(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.enterContext(patch.object(storage, "USER_DATA_FOLDER", self.root))
        self.enterContext(patch.object(user_history, "USER_DATA_FOLDER", self.root))
        for target, field, value in (
            (mp, "USER_DATA_FOLDER", self.root),
            (inventory, "INVENTORY_FILE", self.root / "inventory.json"),
        ):
            patcher = patch.object(target, field, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.meal = dict(
            name="Rice bowl", description="Warm rice", meal_type="Lunch", servings=1,
            ingredients=[{"name": "Rice", "quantity_g": 100}],
            instructions=["Cook rice."], calories=350, protein=7, carbs=80, fat=1, fiber=2,
        )
        self.response = {"meals": [self.meal], "notes": "Estimated nutrition."}
        mp._save_json(self.root / "user_data.json", {})
        mp._save_json(self.root / "user_personalization_data.json", {})

    def stock(self, amount=500, session="a"):
        return inventory.add("Rice", amount, "dry_goods", session_id=session)

    def save(self, meal=None, session="a"):
        return mp._save_meals({"meals": [meal or self.meal], "notes": ""}, session)["meals"][0]

    def make(self, meal=None, session="a"):
        suggestion = self.save(meal, session)
        return mp.mark_meal_made(suggestion["meal_id"], session_id=session)["meal"]

    def test_all_five_meal_types_generate_the_selected_type(self):
        self.stock()
        for kind in mp.MEAL_TYPES:
            with self.subTest(meal_type=kind):
                response = {"meals": [{**self.meal, "meal_type": kind}], "notes": ""}
                with patch.object(mp, "_request_meals", return_value=response) as request:
                    result = mp.generate_meal_suggestions(kind, session_id="a")
                self.assertEqual(request.call_args.args[0]["meal_type"], kind)
                self.assertEqual(len(result["meals"]), 1)
                self.assertEqual(result["meals"][0]["meal_type"], kind)

    def test_failed_generation_preserves_previous_suggestion(self):
        self.stock()
        self.save()
        before = mp.suggestion_path("a").read_bytes()
        with patch.object(mp, "_request_meals", side_effect=TimeoutError("timed out")):
            with self.assertRaises(TimeoutError):
                mp.generate_meal_suggestions("Lunch", session_id="a")
        self.assertEqual(mp.suggestion_path("a").read_bytes(), before)
        self.assertEqual(inventory.get_inventory(session_id="a")[0]["quantity_g"], 500)

    def test_meal_type_control_accepts_choices_and_blocks_changes_while_busy(self):
        state = SimpleNamespace(busy=False, meal_type="Breakfast", warning="old", error="old", status="old")
        for kind in mp.MEAL_TYPES:
            meal_page.MealState.choose_meal_type.fn(state, kind)
            self.assertEqual(state.meal_type, kind)
            self.assertEqual((state.warning, state.error, state.status), ("", "", ""))
        before = state.meal_type
        meal_page.MealState.choose_meal_type.fn(state, "Unsupported")
        self.assertEqual(state.meal_type, before)
        state.busy = True
        meal_page.MealState.choose_meal_type.fn(state, "Lunch")
        self.assertEqual(state.meal_type, before)

    def test_meal_card_includes_ingredients_instructions_and_nutrition(self):
        self.stock()
        saved = self.save()
        card = meal_page._format_card(saved)
        self.assertEqual(card["summary"], "Lunch | Servings: 1")
        self.assertEqual(card["ingredients"], "Rice (100 g)")
        self.assertEqual(card["instructions"], "Cook rice.")
        self.assertEqual(card["calories"], "350 kcal")
        self.assertEqual(card["protein"], "7 g")
        self.assertEqual(card["made"], "False")

    def test_reload_page_restores_made_card_and_history(self):
        self.stock()
        made = self.make()
        state = SimpleNamespace(rx_router_session=SimpleNamespace(client_token="a"), warning="", error="", status="")
        state._apply_view = lambda view: meal_page.MealState._apply_view(state, view)
        with patch.object(meal_page, "data_session", return_value="a"):
            asyncio.run(meal_page.MealState.load_meals.fn(state))
        self.assertEqual(state.cards[0]["made"], "True")
        self.assertEqual(state.history, [{"meal_id": made["meal_id"], "name": "Rice bowl"}])
        self.assertEqual(state.meal_type, "Lunch")
        self.assertEqual(state.error, "")

    def test_page_shows_empty_inventory_warning_and_timeout_message(self):
        state = SimpleNamespace(rx_router_session=SimpleNamespace(client_token="a"), warning="", error="", status="")
        state._apply_view = lambda view: meal_page.MealState._apply_view(state, view)
        with patch.object(meal_page, "data_session", return_value="a"):
            asyncio.run(meal_page.MealState.load_meals.fn(state))
        self.assertIn("inventory is empty", state.warning)
        self.assertEqual(state.cards, [])
        self.assertEqual(meal_page._friendly_error(TimeoutError("timed out")),
                         "The meal request timed out. Please try again.")

    def test_only_one_requested_type_and_single_saved_suggestion(self):
        self.stock()
        with patch.object(mp, "_request_meals", return_value=self.response) as request:
            first = mp.generate_meal_suggestions("Lunch", session_id="a")
            payload = request.call_args.args[0]
            self.assertEqual(payload["meal_type"], "Lunch")
            self.assertEqual(payload["number_of_meals"], 1)
            self.assertEqual(payload["available_ingredients"][0]["quantity_g"], 500)
            second = mp.generate_meal_suggestions("Lunch", session_id="a")
        saved = mp._read_json(mp.suggestion_path("a"))
        self.assertEqual(saved, second)
        self.assertEqual(len(saved["meals"]), 1)
        self.assertNotEqual(first["meals"][0]["meal_id"], second["meals"][0]["meal_id"])
        self.assertEqual(list(mp._session_dir("a").glob("meal_suggestions*.json")), [mp.suggestion_path("a")])

    def test_empty_inventory_never_calls_ai(self):
        with patch.object(mp, "_request_meals") as request:
            with self.assertRaisesRegex(mp.InsufficientInventoryError, "empty"):
                mp.generate_meal_suggestions("Lunch", session_id="a")
            request.assert_not_called()
        self.assertFalse(mp.suggestion_path("a").exists())

    def test_ai_can_report_insufficient_inventory(self):
        self.stock()
        with patch.object(mp, "_request_meals", return_value={"meals": [], "notes": "No suitable recipe."}):
            with self.assertRaises(mp.InsufficientInventoryError):
                mp.generate_meal_suggestions("Dinner", session_id="a")
        self.assertFalse(mp.suggestion_path("a").exists())

    def test_rejects_wrong_type_and_multiple_meals(self):
        self.stock()
        for response in (self.response, {"meals": [self.meal, self.meal], "notes": ""}):
            with patch.object(mp, "_request_meals", return_value=response):
                with self.assertRaises(ValueError):
                    mp.generate_meal_suggestions("Dinner", session_id="a")
        self.assertFalse(mp.suggestion_path("a").exists())

    def test_invalid_type_and_session(self):
        for kind, session in (("Brunch", "a"), ("Lunch", "")):
            with self.assertRaises(ValueError):
                mp.generate_meal_suggestions(kind, session_id=session)

    def test_missing_excess_and_repeated_ingredients_are_rejected(self):
        self.stock(100)
        for ingredients in (
            [{"name": "Chicken", "quantity_g": 10}],
            [{"name": "Rice", "quantity_g": 101}],
            [{"name": "Rice", "quantity_g": 60}, {"name": "rice", "quantity_g": 60}],
            [{"name": "Rice", "quantity_g": 99.5}],
        ):
            with self.assertRaises(mp.InsufficientInventoryError):
                self.save({**self.meal, "ingredients": ingredients})
        self.assertFalse(mp.suggestion_path("a").exists())

    def test_daily_history_appends_and_undo_restores_fully_used_item(self):
        self.stock(200)
        first = self.make()
        second = self.make()
        path = mp.made_meals_path("a")
        self.assertEqual(len(list(path.parent.glob("*.json"))), 1)
        self.assertEqual(len(mp.get_made_meals("a")), 2)
        self.assertEqual(inventory.get_inventory(session_id="a"), [])
        mp.unmark_meal_made(first["meal_id"], session_id="a")
        self.assertEqual(inventory.get_inventory(session_id="a"), [{"name": "Rice", "quantity_g": 100, "grocery_type": "dry_goods"}])
        self.assertEqual([row["meal_id"] for row in mp.get_made_meals("a")], [second["meal_id"]])
        with self.assertRaises(ValueError):
            mp.unmark_meal_made(first["meal_id"], session_id="a")
        self.assertEqual(inventory.get_inventory(session_id="a")[0]["quantity_g"], 100)

    def test_duplicate_make_and_reload_and_remake_after_undo(self):
        self.stock(200)
        meal = self.make()
        self.assertTrue(mp.load_meal_suggestion("a")["meals"][0]["made"])
        with self.assertRaisesRegex(ValueError, "already"):
            mp.mark_meal_made(meal["meal_id"], session_id="a")
        mp.unmark_meal_made(meal["meal_id"], session_id="a")
        self.assertFalse(mp.load_meal_suggestion("a")["meals"][0]["made"])
        mp.mark_meal_made(meal["meal_id"], session_id="a")
        self.assertEqual(len(mp.get_made_meals("a")), 1)
        self.assertEqual(inventory.get_inventory(session_id="a")[0]["quantity_g"], 100)

    def test_stock_is_rechecked_at_completion(self):
        self.stock(200)
        meal = self.save()
        inventory.remove("Rice", 150, session_id="a")
        with self.assertRaises(mp.InsufficientInventoryError):
            mp.mark_meal_made(meal["meal_id"], session_id="a")
        self.assertEqual(mp.get_made_meals("a"), [])
        self.assertEqual(inventory.get_inventory(session_id="a")[0]["quantity_g"], 50)

    def test_concurrent_make_and_undo_only_change_inventory_once(self):
        self.stock(200)
        meal = self.save()
        def attempt(action):
            try:
                action(meal["meal_id"], session_id="a")
                return True
            except ValueError:
                return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(attempt, [mp.mark_meal_made, mp.mark_meal_made]))
        self.assertEqual(sum(results), 1)
        self.assertEqual(inventory.get_inventory(session_id="a")[0]["quantity_g"], 100)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(attempt, [mp.unmark_meal_made, mp.unmark_meal_made]))
        self.assertEqual(sum(results), 1)
        self.assertEqual(inventory.get_inventory(session_id="a")[0]["quantity_g"], 200)

    def test_undo_restores_actual_deduction_after_inventory_rounding(self):
        self.stock(10)
        meal = self.make({**self.meal, "ingredients": [{"name": "Rice", "quantity_g": 0.1234}]})
        mp.unmark_meal_made(meal["meal_id"], session_id="a")
        self.assertEqual(inventory.get_inventory(session_id="a")[0]["quantity_g"], 10)

    def test_preferences_changes_preserve_made_meals(self):
        self.stock()
        self.make()
        with patch.object(grocery_planner, "USER_DATA_FOLDER", self.root):
            grocery_planner.invalidate_weekly_plan()
        self.assertEqual(len(mp.get_made_meals("a")), 1)
        self.assertFalse(mp.suggestion_path("a").exists())

    def test_day_rollover_and_session_isolation(self):
        self.stock(300)
        with patch.object(mp, "datetime") as clock:
            clock.strptime = datetime.strptime
            clock.now.return_value.astimezone.return_value = datetime(2026, 11, 26, 12, tzinfo=timezone.utc)
            first = self.make()
            clock.now.return_value.astimezone.return_value = datetime(2026, 11, 27, 12, tzinfo=timezone.utc)
            self.make()
        self.assertEqual(len(mp.get_made_meals("a", "2026-11-26")), 1)
        self.assertEqual(len(mp.get_made_meals("a", "2026-11-27")), 1)
        self.assertEqual(mp.get_made_meals("b", "2026-11-26"), [])
        with self.assertRaises(ValueError):
            mp.unmark_meal_made(first["meal_id"], session_id="b")
        mp.unmark_meal_made(first["meal_id"], session_id="a")
        self.assertEqual(mp.get_made_meals("a", "2026-11-26"), [])
        self.assertEqual(inventory.get_inventory(session_id="a")[0]["quantity_g"], 200)

    def test_failed_history_write_rolls_back_inventory(self):
        self.stock(200)
        suggestion = self.save()
        with patch.object(mp, "_save_json", side_effect=OSError("Disk unavailable")):
            with self.assertRaises(OSError):
                mp.mark_meal_made(suggestion["meal_id"], session_id="a")
        self.assertEqual(inventory.get_inventory(session_id="a")[0]["quantity_g"], 200)
        meal = mp.mark_meal_made(suggestion["meal_id"], session_id="a")["meal"]
        with patch.object(mp, "_save_json", side_effect=OSError("Disk unavailable")):
            with self.assertRaises(OSError):
                mp.unmark_meal_made(meal["meal_id"], session_id="a")
        self.assertEqual(inventory.get_inventory(session_id="a")[0]["quantity_g"], 100)
        self.assertEqual(len(mp.get_made_meals("a")), 1)

    def test_today_totals_change_on_make_and_undo(self):
        from nutrispoke.states.intake import _made_macro_intake
        self.stock()
        self.save()
        self.assertEqual(_made_macro_intake("a")["calories"], 0)
        meal = self.make()
        self.assertEqual(_made_macro_intake("a")["calories"], 350)
        mp.unmark_meal_made(meal["meal_id"], session_id="a")
        self.assertEqual(_made_macro_intake("a")["calories"], 0)

    def test_validation_rejects_bad_quantities_and_nutrition(self):
        for amount in (-1, 0, True, float("nan"), float("inf")):
            invalid = copy.deepcopy(self.response)
            invalid["meals"][0]["ingredients"][0]["quantity_g"] = amount
            with self.assertRaises(ValueError):
                mp._validate_meals(invalid)
        for amount in (-1, True, float("nan")):
            invalid = copy.deepcopy(self.response)
            invalid["meals"][0]["calories"] = amount
            with self.assertRaises(ValueError):
                mp._validate_meals(invalid)

    @patch.object(mp.genai, "Client")
    @patch.object(mp, "dotenv_values", return_value={"GEMINI_API_KEY": "test", "GEMINI_MODEL": "test"})
    def test_request_accepts_empty_response_for_inventory_warning(self, settings, mock_client):
        response = MagicMock()
        response.candidates = [MagicMock(finish_reason=types.FinishReason.STOP)]
        response.text = '{"meals": [], "notes": "Not enough food"}'
        mock_client.return_value.__enter__.return_value.models.generate_content.return_value = response
        self.assertEqual(mp._request_meals({})["meals"], [])

# Home

class TestHome01(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.enterContext(patch.object(storage, "USER_DATA_FOLDER", self.root))
        self.enterContext(patch.object(user_history, "USER_DATA_FOLDER", self.root))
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
        state = home.OverviewState(_reflex_internal_init=True)
        with patch.object(home, "data_session", return_value="test-home"):
            asyncio.run(home.OverviewState.load_overview.fn(state))
        return state

    def chart(self):
        state = intake.MacroIntakeState(_reflex_internal_init=True)
        with patch.object(intake, "data_session", return_value="test-home"):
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
        state = SimpleNamespace(setup_step=3, complete=False, rx_router_session=SimpleNamespace(client_token="test-home"))
        with patch.object(navigation.rx, "redirect") as redirect:
            navigation.NavigationState.finish.fn(state)
        self.assertTrue(state.complete)
        redirect.assert_called_once_with("/overview")

    def test_home01_a03_menu_guard_returns_to_current_setup_step(self):
        state = SimpleNamespace(complete=False, _setup_route=lambda: "/personalize", _restore=lambda: None)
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

    def test_home01_a11_confirmed_reset_delegates_to_security(self):
        from nutrispoke.states.security import SecurityState

        state, states = self.navigation_state(complete=True, confirmed=True)
        result = asyncio.run(navigation.NavigationState.reset_profile.fn(state))
        self.assertEqual(result, SecurityState.erase)
        self.assertTrue(states[SecurityState].reset_confirmation)
        self.assertTrue((self.root / "user_data.json").exists())


# Grocery

class GroceryTestCase(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.enterContext(patch.object(storage, "USER_DATA_FOLDER", self.root))
        self.enterContext(patch.object(user_history, "USER_DATA_FOLDER", self.root))
        for module, field, value in (
            (planner, "USER_DATA_FOLDER", self.root),
            (inventory, "INVENTORY_FILE", self.root / "inventory.json"),
        ):
            replacement = patch.object(module, field, value)
            replacement.start()
            self.addCleanup(replacement.stop)
        (self.root / "user_data.json").write_text("{}", encoding="utf-8")
        self.save_preferences({})
        self.item = {
            "name": "Rice", "grocery_type": "dry_goods", "quantity_g": 500,
            "preparation": "dry", "calories": 1800, "protein": 35,
            "carbs": 400, "fat": 5, "fiber": 10,
        }
        self.response = {"items": [self.item], "inventory_used": [], "notes": "Test plan"}

    def save_preferences(self, value):
        (self.root / "user_personalization_data.json").write_text(
            json.dumps(value), encoding="utf-8"
        )

    def stock_rice(self, amount=500, session="a"):
        return inventory.add("Rice", amount, "dry_goods", session_id=session)

    def stored_quantity(self, name="Rice", session="a"):
        rows = inventory.get_inventory(session_id=session)
        return next(row["quantity_g"] for row in rows if row["name"] == name)

    def save_plan(self, response=None, session="a"):
        return planner._save_suggestion(
            copy.deepcopy(self.response if response is None else response),
            inventory.get_inventory(session_id=session), session,
        )

    def inventory_use(self, amount=500):
        return {
            "name": "Rice", "quantity_g": amount,
            "calories": 1800, "protein": 35, "carbs": 400, "fat": 5, "fiber": 10,
        }

class TestInventory(GroceryTestCase):
    def test_add_and_reload_inventory(self):
        self.stock_rice()
        self.assertEqual(self.stored_quantity(), 500)
        self.assertEqual(inventory.get_inventory(session_id="a")[0]["grocery_type"], "dry_goods")

    def test_repeated_names_merge_without_case_sensitivity(self):
        self.stock_rice()
        rows = inventory.add("  rice  ", 100, "dry_goods", session_id="a")
        self.assertEqual(len(rows), 1)
        self.assertEqual(self.stored_quantity(), 600)

    def test_category_conflict_keeps_original_inventory(self):
        self.stock_rice()
        before = inventory.INVENTORY_FILE.read_bytes()
        with self.assertRaises(ValueError):
            inventory.add("Rice", 100, "produce", session_id="a")
        self.assertEqual(inventory.INVENTORY_FILE.read_bytes(), before)

    def test_adjust_quantity_up_and_down(self):
        self.stock_rice()
        inventory.modify("Rice", 100, session_id="a")
        self.assertEqual(self.stored_quantity(), 600)
        inventory.modify("Rice", -200, session_id="a")
        self.assertEqual(self.stored_quantity(), 400)

    def test_partial_and_full_removal(self):
        self.stock_rice()
        inventory.remove("Rice", 100, session_id="a")
        self.assertEqual(self.stored_quantity(), 400)
        self.assertEqual(inventory.remove("Rice", 400, session_id="a"), [])

    def test_remove_whole_entry(self):
        self.stock_rice()
        self.assertEqual(inventory.delete("Rice", session_id="a"), [])
        self.assertEqual(inventory.get_inventory(session_id="a"), [])

    def test_over_removal_keeps_saved_quantity(self):
        self.stock_rice(400)
        with self.assertRaisesRegex(ValueError, "Only 400 g"):
            inventory.remove("Rice", 500, session_id="a")
        self.assertEqual(self.stored_quantity(), 400)

    def test_invalid_additions_leave_file_unchanged(self):
        self.stock_rice()
        before = inventory.INVENTORY_FILE.read_bytes()
        invalid = (
            ("", 100, "dry_goods"), ("  ", 100, "dry_goods"),
            ("x" * 81, 100, "dry_goods"), ("New", 100, "invalid"),
            ("New", 0, "dry_goods"), ("New", -1, "dry_goods"),
            ("New", 0.5, "dry_goods"), ("New", True, "dry_goods"),
            ("New", "abc", "dry_goods"), ("New", float("nan"), "dry_goods"),
            ("New", float("inf"), "dry_goods"), ("New", 100001, "dry_goods"),
        )
        for name, quantity, category in invalid:
            with self.subTest(name=name, quantity=quantity, category=category):
                with self.assertRaises(ValueError):
                    inventory.add(name, quantity, category, session_id="a")
                self.assertEqual(inventory.INVENTORY_FILE.read_bytes(), before)

    def test_adjustment_rejects_zero_and_subgram_remainder(self):
        self.stock_rice(100)
        for change in (0, -99.5):
            with self.subTest(change=change), self.assertRaises(ValueError):
                inventory.modify("Rice", change, session_id="a")
        self.assertEqual(self.stored_quantity(), 100)
        self.assertEqual(inventory.modify("Rice", -101, session_id="a"), [])

    def test_sessions_have_separate_inventory(self):
        self.stock_rice(session="a")
        self.assertEqual(inventory.get_inventory(session_id="b"), [])

    def test_corrupt_saved_inventory_is_preserved(self):
        inventory.INVENTORY_FILE.write_text("broken json", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.stock_rice()
        self.assertEqual(inventory.INVENTORY_FILE.read_text(), "broken json")

    def test_batch_addition_is_all_or_nothing(self):
        self.stock_rice()
        before = inventory.INVENTORY_FILE.read_bytes()
        rows = [dict(name="Apple", quantity_g=100, grocery_type="produce"),
                dict(name="Eggs", quantity_g=-1, grocery_type="meat")]
        with self.assertRaises(ValueError):
            inventory.add_many(rows, session_id="a")
        self.assertEqual(inventory.INVENTORY_FILE.read_bytes(), before)

    def test_concurrent_additions_are_not_lost(self):
        self.stock_rice(100)
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda _: self.stock_rice(10), range(20)))
        self.assertEqual(self.stored_quantity(), 300)

class TestAdaptiveGroceries(GroceryTestCase):
    def test_generation_receives_inventory_and_weekly_targets(self):
        self.stock_rice()
        with patch.object(planner, "_request_suggestion", return_value=self.response) as request:
            plan = planner.generate_weekly_plan("a")
        context = request.call_args.args[0]
        self.assertEqual(context["current_inventory"], inventory.get_inventory(session_id="a"))
        for nutrient, daily in context["daily_targets"].items():
            self.assertEqual(context["weekly_targets"][nutrient], daily * 7)
        self.assertEqual(planner._read_json(planner.suggestion_path("a")), plan)

    def test_generation_sends_saved_dietary_restrictions(self):
        preferences = {"allergies": ["Peanuts"], "diet_types": ["Vegetarian"],
                       "religious_restrictions": ["Halal"]}
        self.save_preferences(preferences)
        with patch.object(planner, "_request_suggestion", return_value=self.response) as request:
            planner.generate_weekly_plan("a")
        context = request.call_args.args[0]
        for field, choices in preferences.items():
            self.assertEqual(context[field], choices)

    def test_existing_stock_counts_toward_combined_totals(self):
        self.stock_rice()
        response = {"items": [self.item], "inventory_used": [self.inventory_use()], "notes": ""}
        plan = self.save_plan(response)
        for nutrient in planner.NUTRIENTS:
            self.assertEqual(plan["inventory_totals"][nutrient], self.item[nutrient])
            self.assertEqual(plan["purchase_totals"][nutrient], self.item[nutrient])
            self.assertEqual(plan["estimated_weekly_totals"][nutrient], self.item[nutrient] * 2)
        self.assertEqual(self.stored_quantity(), 500)

    def test_inventory_use_is_capped_and_nutrition_scaled(self):
        self.stock_rice(250)
        matched = planner._match_inventory_use([self.inventory_use(500)],
                                               inventory.get_inventory(session_id="a"))
        self.assertEqual(matched[0]["quantity_g"], 250)
        self.assertEqual(matched[0]["calories"], 900)
        self.assertEqual(matched[0]["carbs"], 200)

    def test_duplicate_inventory_uses_cannot_exceed_stock(self):
        self.stock_rice(500)
        matched = planner._match_inventory_use([self.inventory_use(400), self.inventory_use(400)],
                                               inventory.get_inventory(session_id="a"))
        self.assertEqual(sum(row["quantity_g"] for row in matched), 500)

    def test_unknown_inventory_food_is_excluded(self):
        self.stock_rice()
        entry = self.inventory_use()
        entry["name"] = "Unavailable food"
        self.assertEqual(planner._match_inventory_use([entry],
                         inventory.get_inventory(session_id="a")), [])

    def test_inventory_can_cover_plan_without_new_purchases(self):
        self.stock_rice()
        plan = self.save_plan({"items": [], "inventory_used": [self.inventory_use()], "notes": "Stock covers plan"})
        self.assertEqual(plan["items"], [])
        self.assertEqual(plan["purchase_totals"]["calories"], 0)
        self.assertEqual(plan["estimated_weekly_totals"]["calories"], 1800)
        with self.assertRaisesRegex(ValueError, "Nothing to buy"):
            planner.record_purchase(plan, "a")

    def test_inventory_change_marks_plan_as_outdated(self):
        self.stock_rice()
        plan = self.save_plan()
        self.assertTrue(planner.plan_matches_inventory(plan, inventory.get_inventory(session_id="a")))
        inventory.modify("Rice", 100, session_id="a")
        self.assertFalse(planner.plan_matches_inventory(plan, inventory.get_inventory(session_id="a")))

    def test_revision_uses_updated_stock_and_feedback(self):
        self.stock_rice()
        self.save_plan()
        inventory.modify("Rice", -100, session_id="a")
        with patch.object(planner, "_request_suggestion", return_value=self.response) as request:
            result = planner.revise_weekly_plan("  Add more fruit  ", "a")
        payload = request.call_args.args[0]
        self.assertEqual(payload["user_feedback"], "Add more fruit")
        self.assertEqual(payload["current_inventory"][0]["quantity_g"], 400)
        self.assertIn("current_suggestion", payload)
        self.assertEqual(planner._read_json(planner.suggestion_path("a")), result)

    def test_failed_generation_keeps_previous_plan(self):
        self.save_plan()
        before = planner.suggestion_path("a").read_bytes()
        with patch.object(planner, "_request_suggestion", side_effect=TimeoutError("timeout")):
            with self.assertRaises(TimeoutError):
                planner.generate_weekly_plan("a")
        self.assertEqual(planner.suggestion_path("a").read_bytes(), before)

    def test_invalid_model_item_does_not_replace_saved_plan(self):
        self.save_plan()
        before = planner.suggestion_path("a").read_bytes()
        invalid = copy.deepcopy(self.response)
        invalid["items"][0]["quantity_g"] = -1
        with patch.object(planner, "_request_suggestion", return_value=invalid):
            with self.assertRaises(ValueError):
                planner.generate_weekly_plan("a")
        self.assertEqual(planner.suggestion_path("a").read_bytes(), before)

    def test_invalid_nutrients_are_rejected(self):
        for value in (-1, True, float("nan"), float("inf"), "100"):
            invalid = copy.deepcopy(self.item)
            invalid["calories"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                planner._validate_item(invalid)

class TestPurchases(GroceryTestCase):
    def test_purchase_adds_only_items_to_buy(self):
        self.stock_rice()
        apple = {**self.item, "name": "Apple", "grocery_type": "produce", "quantity_g": 200}
        plan = self.save_plan({"items": [apple], "inventory_used": [self.inventory_use()], "notes": ""})
        planner.record_purchase(plan, "a")
        self.assertEqual(self.stored_quantity(), 500)
        self.assertEqual(self.stored_quantity("Apple"), 200)
        self.assertTrue(planner.is_purchased(plan, "a"))

    def test_purchase_tops_up_existing_item(self):
        self.stock_rice(200)
        planner.record_purchase(self.save_plan(), "a")
        self.assertEqual(self.stored_quantity(), 700)

    def test_duplicate_purchase_is_blocked_after_reload(self):
        plan = self.save_plan()
        planner.record_purchase(plan, "a")
        reloaded = planner._read_json(planner.suggestion_path("a"))
        with self.assertRaisesRegex(ValueError, "already"):
            planner.record_purchase(reloaded, "a")
        self.assertEqual(self.stored_quantity(), 500)

    def test_concurrent_purchase_adds_inventory_once(self):
        plan = self.save_plan()

        def purchase(_):
            try:
                planner.record_purchase(plan, "a")
                return True
            except ValueError:
                return False

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(purchase, range(2)))
        self.assertEqual(results.count(True), 1)
        self.assertEqual(self.stored_quantity(), 500)

    def test_purchase_failure_restores_stock_and_allows_retry(self):
        self.stock_rice(100)
        plan = self.save_plan()
        with patch.object(planner, "_save_json", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                planner.record_purchase(plan, "a")
        self.assertEqual(self.stored_quantity(), 100)
        self.assertFalse(planner.is_purchased(plan, "a"))
        planner.record_purchase(plan, "a")
        self.assertEqual(self.stored_quantity(), 600)

    def test_purchases_are_separate_by_session(self):
        first = self.save_plan(session="a")
        second = self.save_plan(session="b")
        planner.record_purchase(first, "a")
        self.assertEqual(inventory.get_inventory(session_id="b"), [])
        self.assertFalse(planner.is_purchased(second, "b"))

    def test_preference_invalidation_preserves_inventory_and_purchase_records(self):
        plan = self.save_plan()
        planner.record_purchase(plan, "a")
        planner.invalidate_weekly_plan()
        self.assertFalse(planner.suggestion_path("a").exists())
        self.assertEqual(self.stored_quantity(), 500)
        self.assertTrue(planner.is_purchased(plan, "a"))

class TestInventoryComponent(GroceryTestCase):
    def state(self):
        state = SimpleNamespace(rows=[], summary="", error="", status="", selected="",
                                category_filter="all", _session_id=lambda: "a")
        state._apply = lambda items: InventoryState._apply(state, items)
        state._failure = lambda exc: InventoryState._failure(state, exc)
        return state

    def test_add_handler_saves_and_displays_item(self):
        state = self.state()
        InventoryState.add_item.fn(state, {"item": "Rice", "amount": "500", "grocery_type": "Dry goods"})
        self.assertEqual(self.stored_quantity(), 500)
        self.assertEqual(state.rows[0]["quantity"], "500 g")
        self.assertEqual(state.error, "")
        self.assertEqual(state.status, "Item added to inventory.")

    def test_invalid_add_handler_displays_error(self):
        state = self.state()
        InventoryState.add_item.fn(state, {"item": "", "amount": "100", "grocery_type": "dry_goods"})
        self.assertEqual(state.error, "Enter an item name.")
        self.assertEqual(inventory.get_inventory(session_id="a"), [])

    def test_refresh_handler_reloads_saved_stock(self):
        state = self.state()
        self.stock_rice()
        InventoryState.load_inventory.fn(state)
        self.assertEqual(state.rows[0]["quantity"], "500 g")
        inventory.modify("Rice", 100, session_id="a")
        InventoryState.load_inventory.fn(state)
        self.assertEqual(state.rows[0]["quantity"], "600 g")
        self.assertEqual(state.summary, "1 item · 600.00 g total")

class TestGeminiErrors(GroceryTestCase):
    def test_missing_api_key_is_reported(self):
        with patch.dict(planner.os.environ, {}, clear=True), patch.object(planner, "dotenv_values", return_value={}):
            with self.assertRaisesRegex(ValueError, "GEMINI_API_KEY"):
                planner._request_suggestion({}, system_prompt="Test")

    def test_invalid_model_json_is_rejected(self):
        response = SimpleNamespace(candidates=[SimpleNamespace(finish_reason=types.FinishReason.STOP)], text="invalid json")
        client = MagicMock()
        client.__enter__.return_value.models.generate_content.return_value = response
        with patch.dict(planner.os.environ, {}, clear=True), patch.object(
            planner, "dotenv_values", return_value={"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": "test-model"}
        ), patch.object(planner.genai, "Client", return_value=client):
            with self.assertRaisesRegex(ValueError, "usable grocery JSON"):
                planner._request_suggestion({}, system_prompt="Test")


if __name__ == "__main__":
    unittest.main()
