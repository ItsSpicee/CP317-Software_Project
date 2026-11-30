"""Performance regressions: bounded I/O, fresh caches, and small client state."""

import asyncio
import json
import tempfile
import threading
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from nutrispoke.backend import (
    get_targets as nutrition, grocery_planner, history_index, inventory,
    meal_planner, tracking_data as data, user_history as history, storage,
)
from nutrispoke.states import tracking
from nutrispoke.states.groceries import GroceryState
from nutrispoke.states.intake import MacroIntakeState


class PerformanceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for module in (data, history, grocery_planner, meal_planner, nutrition, storage):
            context = patch.object(module, "USER_DATA_FOLDER", self.root)
            context.start()
            self.addCleanup(context.stop)
        context = patch.object(inventory, "INVENTORY_FILE", self.root / "inventory.json")
        context.start()
        self.addCleanup(context.stop)
        context = patch.object(data, "today", return_value=date(2026, 11, 29))
        context.start()
        self.addCleanup(context.stop)

    def save(self, relative, value):
        path = self.root / relative
        history._save(path, value)
        return path

    def meal(self, calories=500, session="alice"):
        return self.save(f"sessions/{session}/meals_made/meals_2026-11-29.json", {
            "meals": [{"name": "Lunch", "meal_id": "lunch", "calories": calories}]})

    def profile(self, calories=2000):
        return self.save("profile_history.json", [{
            "saved_at": "2026-11-29T12:00:00+00:00", "source": "profile",
            "profile": {"weight": 80}, "preferences": {},
            "targets": {key: calories if key == "calories" else 50 for key in data.NUTRIENTS},
        }])

    def test_repeated_reports_read_no_json_and_return_independent_objects(self):
        self.meal()
        report = data.history_report("alice", 7)
        report["series"][-1]["calories"] = 999
        with patch.object(data, "_read", side_effect=AssertionError("Unexpected repeat file read")):
            fresh = data.history_report("alice", 7)
        self.assertEqual(fresh["series"][-1]["calories"], 500)

    def test_report_cache_detects_edits_deletions_and_other_sessions(self):
        path = self.meal()
        self.assertEqual(data.history_report("alice", 7)["meal_count"], 1)
        self.meal(700)
        self.assertEqual(data.history_report("alice", 7)["averages"]["calories"], 700)
        self.meal(900, "bob")
        self.assertEqual(data.history_report("bob", 7)["averages"]["calories"], 900)
        path.unlink()
        self.assertEqual(data.history_report("alice", 7)["meal_count"], 0)

    def test_report_cache_detects_target_edits_and_purchase_additions(self):
        self.profile()
        self.assertEqual(data.history_report("alice", 7)["series"][-1]["targets"]["calories"], 2000)
        self.profile(2400)
        self.save("sessions/alice/purchases/grocery_purchase_new.json", {
            "purchased_at": "2026-11-29T10:00:00+00:00", "items": [{"name": "Rice", "quantity_g": 200}]})
        report = data.history_report("alice", 7)
        self.assertEqual(report["series"][-1]["targets"]["calories"], 2400)
        self.assertEqual(len(report["purchases"]), 1)

    def test_midnight_invalidates_cached_ranges(self):
        self.meal()
        data.history_report("alice", 7)
        with patch.object(data, "today", return_value=date(2026, 11, 30)):
            report = data.history_report("alice", 7)
        self.assertEqual(report["series"][-1]["date"], "2026-11-30")
        self.assertIsNone(report["series"][-1]["calories"])

    def test_dated_purchase_names_limit_reads_to_requested_range(self):
        self.save("sessions/alice/purchases/grocery_purchase_2026-01-01_120000_" + "a" * 32 + ".json", {
            "purchased_at": "2026-01-01T12:00:00+00:00", "items": []})
        with patch.object(data, "_read", side_effect=AssertionError("Out-of-range purchase was opened")):
            self.assertEqual(data.history_report("alice", 7)["purchases"], [])

    def test_history_index_reads_only_new_or_modified_records(self):
        path = self.meal()
        folder = path.parent
        find = lambda key: history_index.find_record(folder, "meals_*.json", key, collection="meals", key="meal_id")
        self.assertEqual(find("lunch"), path)
        with patch.object(Path, "read_text", side_effect=AssertionError("Index reread unchanged JSON")):
            self.assertEqual(find("lunch"), path)
            self.assertIsNone(find("missing"))
        self.save("sessions/alice/meals_made/meals_2026-11-28.json", {"meals": [{"meal_id": "dinner"}]})
        reads = []
        original = Path.read_text

        def read(file, *args, **kwargs):
            reads.append(file.name)
            return original(file, *args, **kwargs)

        with patch.object(Path, "read_text", read):
            self.assertIsNotNone(find("dinner"))
        self.assertEqual(reads, ["meals_2026-11-28.json"])
        path.unlink()
        self.assertIsNone(find("lunch"))

    def test_history_index_notices_in_place_edits_and_handles_bad_records(self):
        path = self.meal()
        folder = path.parent
        find = lambda key: history_index.find_record(folder, "meals_*.json", key, collection="meals", key="meal_id")
        self.assertIsNotNone(find("lunch"))
        path.write_text(json.dumps({"meals": [{"meal_id": "breakfast"}]}), encoding="utf-8")
        self.assertIsNone(find("lunch"))
        self.assertEqual(find("breakfast"), path)
        path.write_text("broken", encoding="utf-8")
        with self.assertRaises(ValueError):
            find("breakfast")
        self.assertIsNone(history_index.find_record(folder, "meals_*.json", "breakfast", collection="meals", key="meal_id", skip_invalid=True))

    def test_progress_switches_reuse_reports_but_notice_saved_changes(self):
        self.meal()
        self.profile()
        state = tracking.ProgressState(_reflex_internal_init=True)
        with patch.object(tracking, "data_session", return_value="alice"), patch.object(data, "history_report", wraps=data.history_report) as load:
            asyncio.run(tracking.ProgressState.load_progress.fn(state))
            asyncio.run(tracking.ProgressState.choose_nutrient.fn(state, "protein"))
            asyncio.run(tracking.ProgressState.choose_nutrient.fn(state, "carbs"))
            self.assertEqual(load.call_count, 1)
            asyncio.run(tracking.ProgressState.choose_span.fn(state, "30"))
            asyncio.run(tracking.ProgressState.choose_span.fn(state, "7"))
            self.assertEqual(load.call_count, 2)
            self.meal(700)
            self.profile(2400)
            asyncio.run(tracking.ProgressState.choose_nutrient.fn(state, "calories"))
            self.assertEqual(load.call_count, 3)
            self.assertEqual(state.chart[-1]["Recorded"], 700)
            self.assertEqual(state.chart[-1]["Target"], 2400)

    def test_progress_file_loading_runs_off_the_event_loop_thread(self):
        thread_ids = []
        original = data.history_report

        def load(*args):
            thread_ids.append(threading.get_ident())
            return original(*args)

        state = tracking.ProgressState(_reflex_internal_init=True)
        with patch.object(tracking, "data_session", return_value="alice"), patch.object(data, "history_report", side_effect=load):
            asyncio.run(tracking.ProgressState.load_progress.fn(state))
        self.assertEqual(state.error, "")
        self.assertTrue(thread_ids)
        self.assertNotIn(threading.get_ident(), thread_ids)

    def test_working_lists_and_report_caches_are_not_sent_to_browser(self):
        groceries = GroceryState(_reflex_internal_init=True)
        groceries._items = []
        serialized = next(iter(groceries.dict().values()))
        self.assertFalse(any(key.startswith(("items", "_items")) for key in serialized))
        progress = tracking.ProgressState(_reflex_internal_init=True)
        progress._reports = {"7": {"private": "history"}}
        self.assertFalse(any(key.startswith("_reports") for key in next(iter(progress.dict().values()))))
        self.assertNotIn("private", str(progress.dict()))
        self.assertFalse(issubclass(tracking.DailyTrackingState, MacroIntakeState))
        self.assertEqual(MacroIntakeState.get_substates(), set())

    def test_grocery_meal_and_overview_history_loading_uses_worker_threads(self):
        from nutrispoke.states import groceries, meals, overview
        threads = []
        suggestion = {"items": [], "notes": "", "estimated_weekly_totals": {key: 0 for key in data.NUTRIENTS}}

        def purchased(*args):
            threads.append(threading.get_ident())
            return False

        with patch.object(groceries, "data_session", return_value="alice"), patch.object(groceries, "_read_suggestion", return_value=suggestion), patch.object(grocery_planner, "is_purchased", side_effect=purchased):
            asyncio.run(groceries.GroceryState.load_plan.fn(groceries.GroceryState(_reflex_internal_init=True)))
        with patch.object(overview, "data_session", return_value="alice"), patch.object(overview, "_read_suggestion", return_value=suggestion), patch.object(grocery_planner, "is_purchased", side_effect=purchased):
            asyncio.run(overview.OverviewState.load_overview.fn(overview.OverviewState(_reflex_internal_init=True)))

        def read_view(*args):
            threads.append(threading.get_ident())
            return {"history": [], "result": None, "outdated": False}

        state = meals.MealState(_reflex_internal_init=True)
        with patch.object(meals, "data_session", return_value="alice"), patch.object(meals, "_read_meal_view", side_effect=read_view):
            asyncio.run(meals.MealState.load_meals.fn(state))
        self.assertEqual(state.error, "")
        self.assertEqual(len(threads), 3)
        self.assertNotIn(threading.get_ident(), threads)


if __name__ == "__main__":
    unittest.main()
