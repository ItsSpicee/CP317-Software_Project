"""Sprint 3 inventory, grocery, purchase, and component tests.

Run from the outer Application directory:
    python -m unittest discover -s tests -p 'sprint_3_test_grocery.py' -v

All saved data is redirected to a temporary directory. Gemini responses are
simulated, so this suite needs no API key and makes no paid API requests.
"""

import copy
import json
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from google.genai import types
from Application import grocery_planner as planner
from Application import inventory
from Application.inventory_page import InventoryState


class GroceryTestCase(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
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
        for change in (0, -99.5, -100, -101):
            with self.subTest(change=change), self.assertRaises(ValueError):
                inventory.modify("Rice", change, session_id="a")
        self.assertEqual(self.stored_quantity(), 100)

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
    unittest.main(verbosity=2)
