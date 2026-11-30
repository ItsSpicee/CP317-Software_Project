"""Isolated reporting, snapshot, and persistence tests; no API requests."""

import json
import asyncio
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch

from nutrispoke.backend import tracking_data as reports
from nutrispoke.backend import user_history as history
from nutrispoke.backend import storage


class TrackingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for module in (reports, history, storage):
            context = patch.object(module, "USER_DATA_FOLDER", self.root)
            context.start()
            self.addCleanup(context.stop)
        context = patch.object(reports, "today", return_value=date(2026, 11, 29))
        context.start()
        self.addCleanup(context.stop)

    def write(self, relative, value):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def meal(self, day="2026-11-29", session="alice", calories=500):
        return self.write(f"sessions/{session}/meals_made/meals_{day}.json", {
            "date": day, "meals": [{"name": "Lunch", "calories": calories,
            "protein": 30, "carbs": 40, "fat": 20, "fiber": 5}]})

    def snapshot(self, day, calories=2000, weight=80, source="profile"):
        rows = history.snapshots()
        rows.append({"saved_at": day + "T12:00:00+00:00", "source": source,
                     "profile": {"weight": weight}, "preferences": {},
                     "targets": {key: calories if key == "calories" else 50 for key in reports.NUTRIENTS}})
        self.write("profile_history.json", rows)

    def test_daily_totals_match_full_recipes_and_sessions_are_isolated(self):
        self.meal()
        self.meal(session="bob", calories=900)
        report = reports.daily_report("alice", "2026-11-29")
        self.assertEqual(report["totals"]["calories"], 500)
        self.assertEqual(report["totals"]["protein"], 30)
        self.assertEqual(len(report["meals"]), 1)

    def test_missing_days_are_gaps_and_do_not_dilute_averages(self):
        self.meal()
        self.meal("2026-11-28", calories=700)
        report = reports.history_report("alice", 7)
        self.assertEqual(len(report["series"]), 7)
        self.assertIsNone(report["series"][0]["calories"])
        self.assertEqual(report["logged_days"], 2)
        self.assertEqual(report["averages"]["calories"], 600)

    def test_ranges_include_today_and_start_boundary(self):
        self.meal("2026-11-23")
        self.meal("2026-11-22")
        self.meal()
        report = reports.history_report("alice", 7)
        self.assertEqual(report["meal_count"], 2)
        self.assertEqual(report["series"][0]["date"], "2026-11-23")
        self.assertEqual(report["series"][-1]["date"], "2026-11-29")
        for span in (30, 90):
            self.assertEqual(len(reports.history_report("alice", span)["series"]), span)

    def test_invalid_dates_ranges_and_session_paths_are_rejected(self):
        for day in ("../2026-11-29", "2026-11-30", "2026-2-1", "", "2026-02-30"):
            with self.subTest(day=day), self.assertRaises(ValueError):
                reports.daily_report("alice", day)
        for session in ("", "../alice", "alice/bob"):
            with self.assertRaises(ValueError):
                reports.daily_report(session, "2026-11-29")
        for span in (1, 8, 365, True):
            with self.assertRaises(ValueError):
                reports.history_report("alice", span)

    def test_bad_history_is_reported_without_modifying_it(self):
        path = self.meal(calories=-1)
        original = path.read_bytes()
        with self.assertRaises(ValueError):
            reports.daily_report("alice", "2026-11-29")
        self.assertEqual(path.read_bytes(), original)
        path.write_text("broken", encoding="utf-8")
        with self.assertRaises(ValueError):
            reports.history_report("alice", 7)

    def test_multiple_purchases_are_summed_without_inventing_spending(self):
        for number in (1, 2):
            self.write(f"sessions/alice/purchases/grocery_purchase_{number}.json", {
                "purchased_at": "2026-11-29T10:00:00-05:00", "items": [
                    {"name": "Rice", "quantity_g": 500}, {"name": "Milk", "quantity_g": 1000}]})
        self.write("sessions/alice/purchases/grocery_purchase_old.json", {
            "purchased_at": "2026-10-01T10:00:00-04:00", "items": []})
        report = reports.history_report("alice", 7)
        self.assertEqual(report["series"][-1]["purchases"], 2)
        self.assertEqual(report["series"][-1]["quantity_g"], 3000)
        self.assertEqual(len(report["purchases"]), 2)
        self.assertNotIn("spending", report)

    def test_historical_targets_carry_forward_without_backfilling(self):
        self.snapshot("2026-11-24", calories=2000)
        self.snapshot("2026-11-27", calories=2200)
        rows = reports.history_report("alice", 7)["series"]
        self.assertIsNone(rows[0]["targets"])
        self.assertEqual(rows[1]["targets"]["calories"], 2000)
        self.assertEqual(rows[-1]["targets"]["calories"], 2200)

    def test_weights_are_actual_profile_observations_not_preferences_or_defaults(self):
        self.snapshot("2026-11-24", weight=80)
        self.snapshot("2026-11-25", weight=80, source="preferences")
        self.snapshot("2026-11-26", weight="")
        self.snapshot("2026-11-28", weight=79)
        weights = [(row["date"], row["weight"]) for row in reports.history_report("alice", 7)["series"] if row["weight"] is not None]
        self.assertEqual(weights, [("2026-11-24", 80), ("2026-11-28", 79)])

    def test_latest_same_day_targets_and_weight_win(self):
        self.snapshot("2026-11-29", calories=2000, weight=80)
        rows = history.snapshots()
        rows.append({**rows[0], "saved_at": "2026-11-29T18:00:00+00:00", "profile": {"weight": 79},
                     "targets": {**rows[0]["targets"], "calories": 2400}})
        self.write("profile_history.json", rows)
        self.assertEqual(history.targets_on("2026-11-29")["calories"], 2400)
        self.assertEqual(reports.history_report("alice", 7)["series"][-1]["weight"], 79)

    def test_profile_and_preferences_saves_capture_unrounded_targets(self):
        history.save_user_data("profile", {"weight": 80, "height": 180, "age": 25, "sex": "Male"})
        history.save_user_data("preferences", {"calories": 2100, "fiber": 35})
        rows = history.snapshots()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[-1]["targets"]["calories"], 2100)
        self.assertEqual(rows[-1]["targets"]["fiber"], 35)
        self.assertEqual(rows[-1]["profile"]["weight"], 80)
        history.save_user_data("preferences", {"calories": 2100, "fiber": 35})
        self.assertEqual(len(history.snapshots()), 2)

    def test_history_failure_rolls_back_profile_save(self):
        history.save_user_data("profile", {"weight": 80})
        original_save = history._save

        def fail_history(path, value):
            if path.name == "profile_history.json":
                raise OSError("disk full")
            original_save(path, value)

        with patch.object(history, "_save", side_effect=fail_history), self.assertRaises(OSError):
            history.save_user_data("profile", {"weight": 79})
        saved = json.loads((self.root / "user_data.json").read_text())
        self.assertEqual(saved["weight"], 80)
        self.assertEqual(len(history.snapshots()), 1)

    def test_corrupted_snapshot_blocks_save_and_preserves_previous_data(self):
        history.save_user_data("profile", {"weight": 80})
        self.write("profile_history.json", {"broken": True})
        with self.assertRaises(ValueError):
            history.save_user_data("profile", {"weight": 79})
        self.assertEqual(json.loads((self.root / "user_data.json").read_text())["weight"], 80)

    def test_identity_and_completion_survive_new_browser_sessions(self):
        self.assertEqual(history.data_session("first-browser"), "first-browser")
        history.finish_setup("first-browser")
        self.assertEqual(history.data_session("new-browser"), "first-browser")
        self.assertTrue(history.local_user("new-browser")["setup_complete"])

    def test_existing_profile_gets_today_baseline_without_weight_measurement(self):
        self.write("user_data.json", {"weight": 80})
        self.write("user_personalization_data.json", {"calories": 2000})
        history.ensure_baseline()
        rows = history.snapshots()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["saved_at"][:10], datetime.now().astimezone().date().isoformat())
        self.assertEqual(rows[0]["source"], "preferences")
        history.ensure_baseline()
        self.assertEqual(len(history.snapshots()), 1)

    def test_daily_state_uses_dated_targets_and_handles_unknown_dates(self):
        from nutrispoke.states import tracking
        self.snapshot("2026-11-28", calories=400)
        self.meal()
        state = tracking.DailyTrackingState(_reflex_internal_init=True)
        with patch.object(tracking, "data_session", return_value="alice"):
            tracking.DailyTrackingState.load_daily.fn(state)
            self.assertEqual(state.error, "")
            self.assertTrue(state.has_target)
            self.assertEqual(state.calorie_left, "100 kcal over target")
            self.assertEqual(state.meal_rows[0]["name"], "Lunch")
            state.day = "2026-11-23"
            tracking.DailyTrackingState.load_daily.fn(state)
            self.assertFalse(state.has_target)
            self.assertEqual(state.comparisons[0]["goal"], "Not recorded")

    def test_progress_state_switches_metrics_and_spans(self):
        from nutrispoke.states import tracking
        self.snapshot("2026-11-24", weight=80)
        self.snapshot("2026-11-28", weight=79, calories=2219.0922242225)
        self.meal()
        state = tracking.ProgressState(_reflex_internal_init=True)
        with patch.object(tracking, "data_session", return_value="alice"):
            asyncio.run(tracking.ProgressState.load_progress.fn(state))
            self.assertEqual(state.error, "")
            self.assertEqual(state.chart[-1]["Recorded"], 500)
            self.assertEqual(state.chart[-1]["Target"], 2219.1)
            asyncio.run(tracking.ProgressState.choose_nutrient.fn(state, "weight"))
            self.assertEqual(state.target, "-1.0 kg")
            self.assertEqual(state.metric_unit, "kg")
            self.assertTrue(all(row["Target"] is None for row in state.chart))
            asyncio.run(tracking.ProgressState.choose_span.fn(state, "30"))
            self.assertEqual(len(state.chart), 30)

    def test_real_form_submissions_record_profiles_and_updated_targets(self):
        from nutrispoke.states import profile as onboarding, preferences as personalize
        with patch.object(onboarding, "USER_DATA_FOLDER", self.root), patch.object(personalize, "USER_DATA_FOLDER", self.root), patch.object(onboarding, "invalidate_weekly_plan"), patch.object(personalize, "invalidate_weekly_plan"):
            profile = onboarding.ProfileState(_reflex_internal_init=True)
            onboarding.ProfileState.submit.fn(profile, {"weight": "176.3698", "weight_unit": "lb"})
            self.assertEqual(profile.save_error, "")
            self.assertAlmostEqual(history.snapshots()[-1]["profile"]["weight"], 80, places=3)
            prefs = personalize.PreferencesState(_reflex_internal_init=True)
            personalize.PreferencesState.submit.fn(prefs, {"calories": "2200"})
            self.assertEqual(prefs.save_error, "")
            self.assertEqual(history.snapshots()[-1]["targets"]["calories"], 2200)

    def test_navigation_restores_completion_and_reset_clears_history(self):
        from nutrispoke.states import navigation
        history.save_user_data("profile", {"weight": 80})
        history.save_user_data("preferences", {"calories": 2000})
        history.finish_setup("alice")
        self.meal()
        with patch.object(navigation, "USER_DATA_FOLDER", self.root):
            state = navigation.NavigationState(_reflex_internal_init=True)
            navigation.NavigationState.start.fn(state)
            self.assertTrue(state.complete)
            self.assertTrue((self.root / "profile_history.json").exists())
            navigation.clear_saved_data()
            state._restore()
            self.assertFalse(state.complete)
            self.assertEqual(state.setup_step, 1)
            self.assertEqual(history.snapshots(), [])


if __name__ == "__main__":
    unittest.main()
