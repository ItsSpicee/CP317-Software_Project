"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      test_sprint_2.py
Purpose:     Sprint 2 tests for grocery and meal planning, inventory, and meal
             history.

Description:
    Exercises the sprint features using the test cases defined in this module.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
"""

import copy
import json
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

APP_ROOT = Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from google.genai import types

from nutrispoke.backend import grocery_planner as gp
from nutrispoke.backend import inventory, storage
from nutrispoke.backend import meal_planner as mp


class TestGroceryPlanner(unittest.TestCase):

    def setUp(self):
        """Create isolated planner storage, patched paths, and valid test fixtures."""
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_folder = Path(self.temp_dir.name)

        self.folder_patcher = patch.object(
            gp, "USER_DATA_FOLDER", self.data_folder
        )
        self.folder_patcher.start()
        storage_patcher = patch.object(storage, "USER_DATA_FOLDER", self.data_folder)
        storage_patcher.start()
        self.addCleanup(storage_patcher.stop)
        self.inventory_patcher = patch.object(gp.inventory, "INVENTORY_FILE", self.data_folder / "inventory.json")
        self.inventory_patcher.start()

        # Same format onboarding.py saves to user_data.json.
        self.profile = {
            "sex": "Female",
            "activity_level": "Medium",
            "height": 170.0,
            "weight": 65.0,
            "age": 25.0
        }

        # Same format personalize.py saves to user_personalization_data.json.
        self.preferences = {
            "calories": "",
            "current_goal": "Maintenance",
            "muscle_gain": False,
            "allergies": ["Peanuts"],
            "diet_types": ["Vegetarian"],
            "fiber": 30.0
        }

        self.targets = {
            "calories": 2000,
            "protein": 100,
            "carbs": 250,
            "fat": 65,
            "fiber": 30
        }

        self.write_json(
            self.data_folder / "user_data.json",
            self.profile
        )

        self.write_json(
            self.data_folder / "user_personalization_data.json",
            self.preferences
        )

        self.valid_suggestion = {
            "items": [
                {
                    "name": "Chicken Breast",
                    "grocery_type": "meat",
                    "quantity_g": 1000,
                    "preparation": "Raw weight",
                    "calories": 1200,
                    "protein": 230,
                    "carbs": 0,
                    "fat": 25,
                    "fiber": 0
                },
                {
                    "name": "Brown Rice",
                    "grocery_type": "dry_goods",
                    "quantity_g": 500,
                    "preparation": "Dry weight",
                    "calories": 1800,
                    "protein": 35,
                    "carbs": 375,
                    "fat": 15,
                    "fiber": 20
                }
            ],
            "notes": "A balanced grocery list for the week."
        }

    def tearDown(self):
        """Restore patched planner paths and clean up temporary test storage."""
        self.inventory_patcher.stop()
        self.folder_patcher.stop()
        self.temp_dir.cleanup()

    def write_json(self, path, data):
        """Write a JSON fixture and create its parent directories.

        Args:
            path: Filesystem path of the JSON file or history record.
            data: Data mapping to validate, read, or serialize.
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")

    # -------------------------
    # JSON READING TESTS
    # -------------------------

    def test_read_json_returns_dictionary(self):
        """Verify that read json returns dictionary."""
        path = self.data_folder / "test.json"
        self.write_json(path, {"name": "Test"})

        result = gp._read_json(path)

        self.assertEqual(result, {"name": "Test"})

    def test_read_json_rejects_non_dictionary(self):
        """Verify that read json rejects non dictionary."""
        path = self.data_folder / "test.json"
        self.write_json(path, ["item1", "item2"])

        with self.assertRaises(ValueError):
            gp._read_json(path)

    # -------------------------
    # PLANNING CONTEXT TESTS
    # -------------------------

    @patch.object(gp, "get_targets")
    def test_planning_context_returns_correct_data(self, mock_targets):
        """Verify that planning context returns correct data.

        Args:
            mock_targets: Mocked targets dependency supplied by the patch
                decorator.
        """
        mock_targets.return_value = self.targets

        result = gp._planning_context([])

        self.assertEqual(result["days"], 7)
        self.assertEqual(result["daily_targets"], self.targets)
        self.assertEqual(result["weekly_targets"]["calories"], 14000)
        self.assertEqual(result["weekly_targets"]["protein"], 700)
        self.assertEqual(result["allergies"], ["Peanuts"])
        self.assertEqual(result["diet_types"], ["Vegetarian"])

    @patch.object(gp, "get_targets")
    def test_planning_context_rejects_invalid_allergies(self, mock_targets):
        """Verify that planning context rejects invalid allergies.

        Args:
            mock_targets: Mocked targets dependency supplied by the patch
                decorator.
        """
        self.preferences["allergies"] = ["Peanuts", ""]
        self.write_json(
            self.data_folder / "user_personalization_data.json",
            self.preferences
        )

        with self.assertRaises(ValueError):
            gp._planning_context([])

        mock_targets.assert_not_called()

    @patch.object(gp, "get_targets")
    def test_planning_context_rejects_invalid_diet_types(self, mock_targets):
        """Verify that planning context rejects invalid diet types.

        Args:
            mock_targets: Mocked targets dependency supplied by the patch
                decorator.
        """
        self.preferences["diet_types"] = "Vegetarian"
        self.write_json(
            self.data_folder / "user_personalization_data.json",
            self.preferences
        )

        with self.assertRaises(ValueError):
            gp._planning_context([])

        mock_targets.assert_not_called()

    @patch.object(gp, "get_targets")
    def test_planning_context_requires_positive_calories(self, mock_targets):
        """Verify that planning context requires positive calories.

        Args:
            mock_targets: Mocked targets dependency supplied by the patch
                decorator.
        """
        invalid_targets = self.targets.copy()
        invalid_targets["calories"] = 0
        mock_targets.return_value = invalid_targets

        with self.assertRaises(ValueError):
            gp._planning_context([])

    # -------------------------
    # SUGGESTION VALIDATION TESTS
    # -------------------------

    def test_validate_suggestion_accepts_valid_suggestion(self):
        """Verify that validate suggestion accepts valid suggestion."""
        gp._validate_suggestion(self.valid_suggestion)

    def test_validate_suggestion_rejects_non_dictionary(self):
        """Verify that validate suggestion rejects non dictionary."""
        with self.assertRaises(ValueError):
            gp._validate_suggestion(["not", "a", "dictionary"])

    def test_validate_suggestion_rejects_missing_items(self):
        """Verify that validate suggestion rejects missing items."""
        with self.assertRaises(ValueError):
            gp._validate_suggestion({
                "notes": "No items"
            })

    def test_validate_suggestion_rejects_empty_items(self):
        """Verify that validate suggestion rejects empty items."""
        with self.assertRaises(ValueError):
            gp._validate_suggestion({
                "items": [],
                "notes": "No items"
            })

    def test_validate_suggestion_rejects_missing_notes(self):
        """Verify that validate suggestion rejects missing notes."""
        suggestion = self.valid_suggestion.copy()
        suggestion.pop("notes")

        with self.assertRaises(ValueError):
            gp._validate_suggestion(suggestion)

    def test_validate_suggestion_rejects_invalid_grocery_type(self):
        """Verify that validate suggestion rejects invalid grocery type."""
        suggestion = json.loads(json.dumps(self.valid_suggestion))
        suggestion["items"][0]["grocery_type"] = "frozen"

        with self.assertRaises(ValueError):
            gp._validate_suggestion(suggestion)

    def test_validate_suggestion_rejects_empty_item_name(self):
        """Verify that validate suggestion rejects empty item name."""
        suggestion = json.loads(json.dumps(self.valid_suggestion))
        suggestion["items"][0]["name"] = ""

        with self.assertRaises(ValueError):
            gp._validate_suggestion(suggestion)

    def test_validate_suggestion_rejects_zero_quantity(self):
        """Verify that validate suggestion rejects zero quantity."""
        suggestion = json.loads(json.dumps(self.valid_suggestion))
        suggestion["items"][0]["quantity_g"] = 0

        with self.assertRaises(ValueError):
            gp._validate_suggestion(suggestion)

    def test_validate_suggestion_rejects_negative_nutrients(self):
        """Verify that validate suggestion rejects negative nutrients."""
        suggestion = json.loads(json.dumps(self.valid_suggestion))
        suggestion["items"][0]["protein"] = -10

        with self.assertRaises(ValueError):
            gp._validate_suggestion(suggestion)

    def test_validate_suggestion_rejects_boolean_values(self):
        """Verify that validate suggestion rejects boolean values."""
        suggestion = json.loads(json.dumps(self.valid_suggestion))
        suggestion["items"][0]["calories"] = True

        with self.assertRaises(ValueError):
            gp._validate_suggestion(suggestion)

    # -------------------------
    # SESSION AND PATH TESTS
    # -------------------------

    def test_suggestion_path_uses_default_folder(self):
        """Verify that suggestion path uses default folder."""
        result = gp.suggestion_path()

        self.assertEqual(
            result,
            self.data_folder / "weekly_suggestion.json"
        )

    def test_inventory_path_uses_default_folder(self):
        """Verify that inventory path uses default folder."""
        result = gp.inventory_path()

        self.assertEqual(
            result,
            self.data_folder / "weekly_grocery_inventory.json"
        )

    def test_session_paths_are_separate(self):
        """Verify that session paths are separate."""
        first_path = gp.suggestion_path("session1")
        second_path = gp.suggestion_path("session2")

        self.assertNotEqual(first_path, second_path)
        self.assertTrue(first_path.parent.exists())
        self.assertTrue(second_path.parent.exists())

    def test_session_id_is_sanitized(self):
        """Verify that session id is sanitized."""
        result = gp.suggestion_path("session/123")

        self.assertEqual(result.parent.name, "session123")

    def test_invalid_session_id_is_rejected(self):
        """Verify that invalid session id is rejected."""
        with self.assertRaises(ValueError):
            gp.suggestion_path("///")

    # -------------------------
    # SAVING TESTS
    # -------------------------

    def test_save_suggestion_calculates_weekly_totals(self):
        """Verify that save suggestion calculates weekly totals."""
        result = gp._save_suggestion(self.valid_suggestion, [])

        self.assertEqual(
            result["estimated_weekly_totals"]["calories"],
            3000
        )
        self.assertEqual(
            result["estimated_weekly_totals"]["protein"],
            265
        )

        saved = gp._read_json(gp.suggestion_path())
        self.assertEqual(saved, result)

    def test_save_suggestion_uses_session_folder(self):
        """Verify that save suggestion uses session folder."""
        result = gp._save_suggestion(
            self.valid_suggestion,
            [],
            session_id="test_session"
        )

        saved = gp._read_json(
            gp.suggestion_path("test_session")
        )

        self.assertEqual(saved, result)
        self.assertTrue(
            gp.suggestion_path("test_session").exists()
        )

    def test_record_purchase_adds_inventory_and_saves_history(self):
        """Verify that record purchase adds inventory and saves history."""
        suggestion = gp._save_suggestion(self.valid_suggestion, [], "buyer")
        result = gp.record_purchase(suggestion, session_id="buyer")
        self.assertEqual(result, gp.inventory.get_inventory(session_id="buyer"))
        self.assertEqual(sum(row["quantity_g"] for row in result), 1500)
        records = list(gp.purchase_folder("buyer").glob("grocery_purchase_*.json"))
        self.assertEqual(len(records), 1)
        saved = gp._read_json(records[0])
        self.assertEqual(saved["items"], suggestion["items"])
        self.assertIn("purchased_at", saved)
        with self.assertRaises(ValueError):
            gp.record_purchase(suggestion, session_id="buyer")
        self.assertEqual(result, gp.inventory.get_inventory(session_id="buyer"))

    def test_record_purchase_rejects_invalid_suggestion(self):
        """Verify that record purchase rejects invalid suggestion."""
        invalid = {
            "items": [],
            "notes": "Invalid"
        }

        with self.assertRaises(ValueError):
            gp.record_purchase(invalid)

        self.assertFalse(gp.inventory_path().exists())

    # -------------------------
    # GENERATION TESTS
    # -------------------------

    @patch.object(gp, "_request_suggestion")
    @patch.object(gp, "get_targets")
    def test_generate_weekly_plan_saves_suggestion(
        self, mock_targets, mock_request
    ):
        """Verify that generate weekly plan saves suggestion.

        Args:
            mock_targets: Mocked targets dependency supplied by the patch
                decorator.
            mock_request: Mocked request dependency supplied by the patch
                decorator.
        """
        mock_targets.return_value = self.targets
        mock_request.return_value = self.valid_suggestion

        result = gp.generate_weekly_plan()

        mock_request.assert_called_once()
        self.assertEqual(
            result["estimated_weekly_totals"]["calories"],
            3000
        )
        self.assertTrue(gp.suggestion_path().exists())

    @patch.object(gp, "_request_suggestion")
    @patch.object(gp, "get_targets")
    def test_generate_weekly_plan_uses_session(
        self, mock_targets, mock_request
    ):
        """Verify that generate weekly plan uses session.

        Args:
            mock_targets: Mocked targets dependency supplied by the patch
                decorator.
            mock_request: Mocked request dependency supplied by the patch
                decorator.
        """
        mock_targets.return_value = self.targets
        mock_request.return_value = self.valid_suggestion

        gp.generate_weekly_plan(session_id="user123")

        self.assertTrue(
            gp.suggestion_path("user123").exists()
        )
        self.assertFalse(gp.suggestion_path().exists())

    # -------------------------
    # REVISION TESTS
    # -------------------------

    def test_revision_rejects_empty_feedback(self):
        """Verify that revision rejects empty feedback."""
        with self.assertRaises(ValueError):
            gp.revise_weekly_plan("")

    def test_revision_rejects_non_string_feedback(self):
        """Verify that revision rejects non string feedback."""
        with self.assertRaises(ValueError):
            gp.revise_weekly_plan(None)

    def test_revision_requires_saved_suggestion(self):
        """Verify that revision requires saved suggestion."""
        with self.assertRaises(FileNotFoundError):
            gp.revise_weekly_plan("Add more vegetables")

    @patch.object(gp, "_request_suggestion")
    @patch.object(gp, "get_targets")
    def test_revision_updates_saved_suggestion(
        self, mock_targets, mock_request
    ):
        """Verify that revision updates saved suggestion.

        Args:
            mock_targets: Mocked targets dependency supplied by the patch
                decorator.
            mock_request: Mocked request dependency supplied by the patch
                decorator.
        """
        mock_targets.return_value = self.targets

        gp._save_suggestion(self.valid_suggestion, [])

        revised = json.loads(json.dumps(self.valid_suggestion))
        revised["notes"] = "Added more vegetables."

        mock_request.return_value = revised

        result = gp.revise_weekly_plan("Add more vegetables")

        mock_request.assert_called_once()
        self.assertEqual(
            result["notes"],
            "Added more vegetables."
        )

        saved = gp._read_json(gp.suggestion_path())
        self.assertEqual(saved, result)

    # -------------------------
    # INVALIDATION TESTS
    # -------------------------

    def test_invalidate_weekly_plan_removes_saved_files(self):
        """Verify that invalidate weekly plan removes saved files."""
        gp._save_suggestion(self.valid_suggestion, [])
        gp._save_json(gp.inventory_path(), self.valid_suggestion)

        gp.invalidate_weekly_plan()

        self.assertFalse(gp.suggestion_path().exists())
        self.assertFalse(gp.inventory_path().exists())

    def test_invalidate_weekly_plan_removes_session_files(self):
        """Verify that invalidate weekly plan removes session files."""
        suggestion = gp._save_suggestion(
            self.valid_suggestion,
            [],
            session_id="session1"
        )

        gp.record_purchase(
            suggestion,
            session_id="session1"
        )

        gp.invalidate_weekly_plan()

        self.assertFalse(
            gp.suggestion_path("session1").exists()
        )
        self.assertTrue(list(gp.purchase_folder("session1").glob("grocery_purchase_*.json")))
        self.assertEqual(len(gp.inventory.get_inventory(session_id="session1")), 2)

    # -------------------------
    # GEMINI REQUEST TESTS
    # -------------------------

    @patch.object(gp, "dotenv_values", return_value={})
    @patch.dict("os.environ", {}, clear=True)
    def test_request_suggestion_requires_api_key(self, mock_dotenv):
        """Verify that request suggestion requires api key.

        Args:
            mock_dotenv: Mocked dotenv dependency supplied by the patch decorator.
        """
        with self.assertRaises(ValueError):
            gp._request_suggestion(
                {},
                system_prompt=gp.GENERATION_SYSTEM_PROMPT
            )

    @patch.object(gp, "dotenv_values", return_value={
        "GEMINI_API_KEY": "test-key"
    })
    @patch.dict("os.environ", {}, clear=True)
    def test_request_suggestion_requires_model(self, mock_dotenv):
        """Verify that request suggestion requires model.

        Args:
            mock_dotenv: Mocked dotenv dependency supplied by the patch decorator.
        """
        with self.assertRaises(ValueError):
            gp._request_suggestion(
                {},
                system_prompt=gp.GENERATION_SYSTEM_PROMPT
            )

    @patch.object(gp, "dotenv_values", return_value={
        "GEMINI_API_KEY": "test-key",
        "GEMINI_MODEL": "test-model"
    })
    @patch.object(gp.genai, "Client")
    def test_request_suggestion_returns_valid_response(
        self, mock_client, mock_dotenv
    ):
        """Verify that request suggestion returns valid response.

        Args:
            mock_client: Mocked client dependency supplied by the patch decorator.
            mock_dotenv: Mocked dotenv dependency supplied by the patch decorator.
        """
        response = MagicMock()
        response.candidates = [
            MagicMock(finish_reason=types.FinishReason.STOP)
        ]
        response.text = json.dumps(self.valid_suggestion)

        client = MagicMock()
        client.__enter__.return_value = client
        client.models.generate_content.return_value = response
        mock_client.return_value = client

        result = gp._request_suggestion(
            {"days": 7},
            system_prompt=gp.GENERATION_SYSTEM_PROMPT
        )

        self.assertEqual(result, self.valid_suggestion)
        client.models.generate_content.assert_called_once()

    @patch.object(gp, "dotenv_values", return_value={
        "GEMINI_API_KEY": "test-key",
        "GEMINI_MODEL": "test-model"
    })
    @patch.object(gp.genai, "Client")
    def test_request_suggestion_rejects_unfinished_response(
        self, mock_client, mock_dotenv
    ):
        """Verify that request suggestion rejects unfinished response.

        Args:
            mock_client: Mocked client dependency supplied by the patch decorator.
            mock_dotenv: Mocked dotenv dependency supplied by the patch decorator.
        """
        response = MagicMock()
        response.candidates = [
            MagicMock(finish_reason=types.FinishReason.MAX_TOKENS)
        ]

        client = MagicMock()
        client.__enter__.return_value = client
        client.models.generate_content.return_value = response
        mock_client.return_value = client

        with self.assertRaises(ValueError):
            gp._request_suggestion(
                {},
                system_prompt=gp.GENERATION_SYSTEM_PROMPT
            )

    @patch.object(gp, "dotenv_values", return_value={
        "GEMINI_API_KEY": "test-key",
        "GEMINI_MODEL": "test-model"
    })
    @patch.object(gp.genai, "Client")
    def test_request_suggestion_rejects_invalid_json(
        self, mock_client, mock_dotenv
    ):
        """Verify that request suggestion rejects invalid json.

        Args:
            mock_client: Mocked client dependency supplied by the patch decorator.
            mock_dotenv: Mocked dotenv dependency supplied by the patch decorator.
        """
        response = MagicMock()
        response.candidates = [
            MagicMock(finish_reason=types.FinishReason.STOP)
        ]
        response.text = "not valid json"

        client = MagicMock()
        client.__enter__.return_value = client
        client.models.generate_content.return_value = response
        mock_client.return_value = client

        with self.assertRaises(ValueError):
            gp._request_suggestion(
                {},
                system_prompt=gp.GENERATION_SYSTEM_PROMPT
            )


class TestMealPlanner(unittest.TestCase):
    def setUp(self):
        """Create isolated planner storage, patched paths, and valid test fixtures."""
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for target, field, value in (
            (mp, "USER_DATA_FOLDER", self.root),
            (storage, "USER_DATA_FOLDER", self.root),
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
        """Add rice stock to the selected test session.

        Args:
            amount: Weight to add or remove, in grams.
            session: Synthetic data-session identifier used by the test fixture.

        Returns:
            The updated synthetic session inventory.
        """
        return inventory.add("Rice", amount, "dry_goods", session_id=session)

    def save(self, meal=None, session="a"):
        """Save a meal suggestion in the selected test session.

        Args:
            meal: Meal fixture to save; None uses a copy of the default recipe.
            session: Synthetic data-session identifier used by the test fixture.

        Returns:
            The saved meal record with its unique ID and completion flag.
        """
        return mp._save_meals({"meals": [meal or self.meal], "notes": ""}, session)["meals"][0]

    def make(self, meal=None, session="a"):
        """Save and mark a meal made in the selected test session.

        Args:
            meal: Meal fixture to save; None uses a copy of the default recipe.
            session: Synthetic data-session identifier used by the test fixture.

        Returns:
            The completed meal record.
        """
        suggestion = self.save(meal, session)
        return mp.mark_meal_made(suggestion["meal_id"], session_id=session)["meal"]

    def test_only_one_requested_type_and_single_saved_suggestion(self):
        """Verify that only one requested type and single saved suggestion."""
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
        """Verify that empty inventory never calls ai."""
        with patch.object(mp, "_request_meals") as request:
            with self.assertRaisesRegex(mp.InsufficientInventoryError, "empty"):
                mp.generate_meal_suggestions("Lunch", session_id="a")
            request.assert_not_called()
        self.assertFalse(mp.suggestion_path("a").exists())

    def test_ai_can_report_insufficient_inventory(self):
        """Verify that ai can report insufficient inventory."""
        self.stock()
        with patch.object(mp, "_request_meals", return_value={"meals": [], "notes": "No suitable recipe."}):
            with self.assertRaises(mp.InsufficientInventoryError):
                mp.generate_meal_suggestions("Dinner", session_id="a")
        self.assertFalse(mp.suggestion_path("a").exists())

    def test_rejects_wrong_type_and_multiple_meals(self):
        """Verify that rejects wrong type and multiple meals."""
        self.stock()
        for response in (self.response, {"meals": [self.meal, self.meal], "notes": ""}):
            with patch.object(mp, "_request_meals", return_value=response):
                with self.assertRaises(ValueError):
                    mp.generate_meal_suggestions("Dinner", session_id="a")
        self.assertFalse(mp.suggestion_path("a").exists())

    def test_invalid_type_and_session(self):
        """Verify that invalid type and session."""
        for kind, session in (("Brunch", "a"), ("Lunch", "")):
            with self.assertRaises(ValueError):
                mp.generate_meal_suggestions(kind, session_id=session)

    def test_missing_excess_and_repeated_ingredients_are_rejected(self):
        """Verify that missing excess and repeated ingredients are rejected."""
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
        """Verify that daily history appends and undo restores fully used item."""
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
        """Verify that duplicate make and reload and remake after undo."""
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
        """Verify that stock is rechecked at completion."""
        self.stock(200)
        meal = self.save()
        inventory.remove("Rice", 150, session_id="a")
        with self.assertRaises(mp.InsufficientInventoryError):
            mp.mark_meal_made(meal["meal_id"], session_id="a")
        self.assertEqual(mp.get_made_meals("a"), [])
        self.assertEqual(inventory.get_inventory(session_id="a")[0]["quantity_g"], 50)

    def test_concurrent_make_and_undo_only_change_inventory_once(self):
        """Verify that concurrent make and undo only change inventory once."""
        self.stock(200)
        meal = self.save()
        def attempt(action):
            """Run a concurrent meal action, tolerating a duplicate-action rejection.

            Args:
                action: Inventory-changing callable exercised by the concurrency test.

            Returns:
                True if the action succeeds, or False if it raises ValueError.
            """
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
        """Verify that undo restores actual deduction after inventory rounding."""
        self.stock(10)
        meal = self.make({**self.meal, "ingredients": [{"name": "Rice", "quantity_g": 0.1234}]})
        mp.unmark_meal_made(meal["meal_id"], session_id="a")
        self.assertEqual(inventory.get_inventory(session_id="a")[0]["quantity_g"], 10)

    def test_preferences_changes_preserve_made_meals(self):
        """Verify that preferences changes preserve made meals."""
        from nutrispoke.backend import grocery_planner
        self.stock()
        self.make()
        with patch.object(grocery_planner, "USER_DATA_FOLDER", self.root):
            grocery_planner.invalidate_weekly_plan()
        self.assertEqual(len(mp.get_made_meals("a")), 1)
        self.assertFalse(mp.suggestion_path("a").exists())

    def test_day_rollover_and_session_isolation(self):
        """Verify that day rollover and session isolation."""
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
        """Verify that failed history write rolls back inventory."""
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
        """Verify that today totals change on make and undo."""
        from nutrispoke.states.intake import _made_macro_intake
        self.stock()
        self.save()
        self.assertEqual(_made_macro_intake("a")["calories"], 0)
        meal = self.make()
        self.assertEqual(_made_macro_intake("a")["calories"], 350)
        mp.unmark_meal_made(meal["meal_id"], session_id="a")
        self.assertEqual(_made_macro_intake("a")["calories"], 0)

    def test_validation_rejects_bad_quantities_and_nutrition(self):
        """Verify that validation rejects bad quantities and nutrition."""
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
        """Verify that request accepts empty response for inventory warning.

        Args:
            settings: Mocked environment-file reader supplied by the patch
                decorator.
            mock_client: Mocked client dependency supplied by the patch decorator.
        """
        response = MagicMock()
        response.candidates = [MagicMock(finish_reason=types.FinishReason.STOP)]
        response.text = '{"meals": [], "notes": "Not enough food"}'
        mock_client.return_value.__enter__.return_value.models.generate_content.return_value = response
        self.assertEqual(mp._request_meals({})["meals"], [])


if __name__ == "__main__":
    unittest.main()
