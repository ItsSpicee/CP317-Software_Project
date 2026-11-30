"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      test_sprint_1.py
Purpose:     Sprint 1 tests for onboarding, preferences, nutrition targets, and
             routes.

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

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

APP_ROOT = Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from nutrispoke.states import profile as onboarding, preferences as personalize
from nutrispoke.backend import target_summary as tc
from nutrispoke.backend import get_targets as nutrition
from nutrispoke.backend import grocery_planner, user_history, storage


MALE_PROFILE = {
    "sex": "Male",
    "activity_level": "Medium",
    "height": 180.0,
    "weight": 75.0,
    "age": 26.0,
}


def mifflin(weight, height, age, sex):
    """Calculate the reference Mifflin-St Jeor value for a test profile.

    Args:
        weight: Body weight in kilograms.
        height: Height in centimetres.
        age: Age in years.
        sex: Sex key used to choose the Mifflin-St Jeor adjustment.

    Returns:
        Reference basal energy expenditure in kilocalories per day.
    """
    adjustment = {"male": 5, "female": -161}.get(sex, -78)
    return (10 * weight) + (6.25 * height) - (5 * age) + adjustment


def maintenance(weight, height, age, sex, activity):
    """Calculate reference maintenance calories using an activity factor.

    Args:
        weight: Body weight in kilograms.
        height: Height in centimetres.
        age: Age in years.
        sex: Sex key used to choose the Mifflin-St Jeor adjustment.
        activity: Activity-level key used to select the energy multiplier.

    Returns:
        Reference maintenance energy in kilocalories per day.
    """
    factors = {
        "none": 1.2,
        "low": 1.375,
        "medium": 1.55,
        "high": 1.725,
        "extreme": 1.9,
    }
    return mifflin(weight, height, age, sex) * factors[activity]


def baseline_macros(calories, weight):
    """Calculate reference baseline macro targets for assertions.

    Args:
        calories: Daily energy target in kilocalories.
        weight: Body weight in kilograms.

    Returns:
        Protein, carbohydrate, and fat targets in grams.
    """
    protein = min(weight * 1.0, calories * 0.25 / 4)
    fat = calories * 0.30 / 9
    carbs = max(0.0, (calories - protein * 4 - fat * 9) / 4)
    return {"protein": protein, "carbs": carbs, "fat": fat}


def shift_toward_protein(macros, calories, share=0.05, cap=0.40):
    """Calculate the expected protein-share shift independently of the backend.

    Args:
        macros: Protein, carbohydrate, and fat amounts in grams.
        calories: Daily energy target in kilocalories.
        share: Fraction of total calories to transfer toward protein.
        cap: Maximum fraction of calories allocated to protein.

    Returns:
        Macro gram amounts after the reference energy redistribution.
    """
    kcal = {"protein": 4.0, "carbs": 4.0, "fat": 9.0}
    energy = {name: macros[name] * kcal[name] for name in macros}
    other = calories - energy["protein"]
    increase = max(0.0, min(calories * share, calories * cap - energy["protein"]))
    if other <= 0 or increase <= 0:
        return dict(macros)
    for name in macros:
        if name != "protein":
            energy[name] -= increase * energy[name] / other
    energy["protein"] += increase
    return {name: energy[name] / kcal[name] for name in macros}


class TempDataCase(unittest.TestCase):
    def setUp(self):
        """Create isolated user-data storage and redirect backend modules to it."""
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        self._original = []
        for module in (onboarding, personalize, nutrition, grocery_planner, user_history, storage):
            self._original.append((module, module.USER_DATA_FOLDER))
            module.USER_DATA_FOLDER = self.folder

    def tearDown(self):
        """Restore backend data paths and clean up temporary test storage."""
        for module, original in self._original:
            module.USER_DATA_FOLDER = original
        self.tmp.cleanup()

    def write_profile(self, data):
        """Write the supplied profile to the isolated user-data fixture.

        Args:
            data: Data mapping to validate, read, or serialize.
        """
        (self.folder / "user_data.json").write_text(json.dumps(data), encoding="utf-8")

    def write_personalization(self, data):
        """Write the supplied preferences to the isolated user-data fixture.

        Args:
            data: Data mapping to validate, read, or serialize.
        """
        (self.folder / "user_personalization_data.json").write_text(
            json.dumps(data), encoding="utf-8"
        )

    def read_json(self, name):
        """Read a saved JSON fixture from the isolated test directory.

        Args:
            name: Fixture filename relative to the isolated test-data directory.

        Returns:
            The decoded fixture value.
        """
        return json.loads((self.folder / name).read_text(encoding="utf-8"))


class TestOnboardingBackend(TempDataCase):
    def submit(self, form):
        """Invoke the form handler using an isolated test state.

        Args:
            form: Form fields supplied to the handler under test.

        Returns:
            The resulting test state and the handler's next event or redirect.
        """
        state = SimpleNamespace(
            sex="",
            activity_level="Low",
            height="",
            height_unit="cm",
            weight="",
            weight_unit="kg",
            age="",
            sex_error="",
            activity_error="",
            height_error="",
            weight_error="",
            age_error="",
        )
        result = onboarding.ProfileState.submit.fn(state, dict(form))
        return state, result

    def test_metric_profile_is_saved(self):
        """Verify that metric profile is saved."""
        self.submit(
            {
                "sex": "Male",
                "activity_level": "Medium",
                "height": "180",
                "height_unit": "cm",
                "weight": "75",
                "weight_unit": "kg",
                "age": "26",
            }
        )
        saved = self.read_json("user_data.json")
        self.assertEqual(saved["sex"], "Male")
        self.assertEqual(saved["activity_level"], "Medium")
        self.assertAlmostEqual(saved["height"], 180.0)
        self.assertAlmostEqual(saved["weight"], 75.0)
        self.assertAlmostEqual(saved["age"], 26.0)
        self.assertNotIn("height_unit", saved)
        self.assertNotIn("weight_unit", saved)

    def test_imperial_values_convert_to_metric(self):
        """Verify that imperial values convert to metric."""
        self.submit(
            {
                "sex": "Female",
                "activity_level": "Low",
                "height": "65",
                "height_unit": "in",
                "weight": "150",
                "weight_unit": "lb",
                "age": "30",
            }
        )
        saved = self.read_json("user_data.json")
        self.assertAlmostEqual(saved["height"], 65 * 2.54)
        self.assertAlmostEqual(saved["weight"], 150 * 0.45359237)

    def test_out_of_range_measurements_are_rejected(self):
        """Verify that out of range measurements are rejected."""
        state, result = self.submit(
            {
                "sex": "Male",
                "activity_level": "High",
                "height": "10",
                "height_unit": "cm",
                "weight": "900",
                "weight_unit": "kg",
                "age": "5",
            }
        )
        self.assertIsNone(result)
        self.assertEqual(state.height_error, "10 cm is outside 90-250 cm.")
        self.assertEqual(state.weight_error, "900 kg is outside 30-300 kg.")
        self.assertIn("13 to 120", state.age_error)
        self.assertFalse((self.folder / "user_data.json").exists())

    def test_boundary_measurements_are_kept(self):
        """Verify that boundary measurements are kept."""
        self.submit(
            {
                "sex": "Female",
                "activity_level": "None",
                "height": "90",
                "height_unit": "cm",
                "weight": "300",
                "weight_unit": "kg",
                "age": "120",
            }
        )
        saved = self.read_json("user_data.json")
        self.assertAlmostEqual(saved["height"], 90.0)
        self.assertAlmostEqual(saved["weight"], 300.0)
        self.assertAlmostEqual(saved["age"], 120.0)

    def test_blank_submission_does_not_crash(self):
        """Verify that blank submission does not crash."""
        state, result = self.submit({})
        saved = self.read_json("user_data.json")
        self.assertEqual(saved["height"], "")
        self.assertEqual(saved["weight"], "")
        self.assertEqual(saved["age"], "")
        self.assertEqual(state.height_error, "")
        self.assertIsNotNone(result)

    def test_non_numeric_measurements_are_rejected(self):
        """Verify that non numeric measurements are rejected."""
        state, result = self.submit(
            {
                "sex": "Female",
                "activity_level": "Medium",
                "height": "abc",
                "height_unit": "cm",
                "weight": "hello",
                "weight_unit": "kg",
                "age": "twenty",
            }
        )
        self.assertIsNone(result)
        self.assertEqual(state.height_error, "Enter a valid height, or leave it blank.")
        self.assertEqual(state.weight_error, "Enter a valid weight, or leave it blank.")
        self.assertEqual(state.age_error, "Enter a valid age, or leave it blank.")
        self.assertFalse((self.folder / "user_data.json").exists())

    def test_one_invalid_measurement_blocks_save(self):
        """Verify that one invalid measurement blocks save."""
        state, result = self.submit(
            {
                "sex": "Female",
                "activity_level": "Medium",
                "height": "175",
                "height_unit": "cm",
                "weight": "500",
                "weight_unit": "kg",
                "age": "20",
            }
        )
        self.assertIsNone(result)
        self.assertEqual(state.height_error, "")
        self.assertEqual(state.weight_error, "500 kg is outside 30-300 kg.")
        self.assertFalse((self.folder / "user_data.json").exists())

    def test_switching_height_unit_converts_the_displayed_value(self):
        """Verify that switching height unit converts the displayed value."""
        state = SimpleNamespace(height="172", height_unit="cm", height_error="stale")
        onboarding.ProfileState.set_height_unit.fn(state, "in")
        self.assertEqual(state.height_unit, "in")
        self.assertEqual(state.height_error, "")
        self.assertAlmostEqual(float(state.height), round(172 / 2.54, 2))

        onboarding.ProfileState.set_height_unit.fn(state, "cm")
        self.assertEqual(state.height_unit, "cm")
        self.assertAlmostEqual(float(state.height), 172.0, places=1)

    def test_imperial_height_below_metric_range_is_rejected(self):
        """Verify that imperial height below metric range is rejected."""
        state, result = self.submit(
            {
                "sex": "Female",
                "activity_level": "Medium",
                "height": "30",
                "height_unit": "in",
                "weight": "60",
                "weight_unit": "kg",
                "age": "20",
            }
        )
        self.assertIsNone(result)
        self.assertIn("30 in is", state.height_error)
        self.assertIn("Enter 35.4-98.4 in.", state.height_error)
        self.assertEqual(state.weight_error, "")
        self.assertFalse((self.folder / "user_data.json").exists())

    def test_imperial_weight_above_metric_range_is_rejected(self):
        """Verify that imperial weight above metric range is rejected."""
        state, result = self.submit(
            {
                "sex": "Male",
                "activity_level": "Medium",
                "height": "180",
                "height_unit": "cm",
                "weight": "700",
                "weight_unit": "lb",
                "age": "25",
            }
        )
        self.assertIsNone(result)
        self.assertEqual(state.height_error, "")
        self.assertIn("700 lb is", state.weight_error)
        self.assertIn("Enter 66.1-661.4 lb.", state.weight_error)
        self.assertFalse((self.folder / "user_data.json").exists())

    def test_missing_height_does_not_clear_valid_weight_or_age(self):
        """Verify that missing height does not clear valid weight or age."""
        self.submit(
            {
                "sex": "Male",
                "activity_level": "Low",
                "height": "",
                "height_unit": "cm",
                "weight": "70",
                "weight_unit": "kg",
                "age": "22",
            }
        )
        saved = self.read_json("user_data.json")
        self.assertEqual(saved["height"], "")
        self.assertAlmostEqual(saved["weight"], 70.0)
        self.assertAlmostEqual(saved["age"], 22.0)


class TestPersonalizationBackend(TempDataCase):
    def submit(self, form, fiber=30.0, allergies=None, diets=None, muscle_gain=False):
        """Invoke the form handler using an isolated test state.

        Args:
            form: Form fields supplied to the handler under test.
            fiber: Daily fiber preference in grams.
            allergies: Food-allergy selections supplied to the preference fixture.
            diets: Dietary-pattern selections supplied to the preference fixture.
            muscle_gain: Whether the preference fixture enables the protein-share
                shift.

        Returns:
            The resulting test state and the handler's next event or redirect.
        """
        bag = personalize.PreferencesState(_reflex_internal_init=True)
        bag.fiber = fiber
        bag.allergies = list(allergies or [])
        bag.diet_types = list(diets or [])
        bag.muscle_gain = muscle_gain
        return personalize.PreferencesState.submit.fn(bag, dict(form))

    def test_choices_are_saved(self):
        """Verify that choices are saved."""
        self.submit(
            {
                "calories": "2200",
                "current_goal": "Weight Loss",
            },
            fiber=35,
            allergies=["Peanuts", "Milk"],
            diets=["Vegetarian"],
            muscle_gain=True,
        )
        saved = self.read_json("user_personalization_data.json")
        self.assertAlmostEqual(saved["calories"], 2200.0)
        self.assertEqual(saved["current_goal"], "Weight Loss")
        self.assertTrue(saved["muscle_gain"])
        self.assertEqual(saved["allergies"], ["Milk", "Peanuts"])
        self.assertEqual(saved["diet_types"], ["Vegetarian"])
        self.assertAlmostEqual(saved["fiber"], 35.0)

    def test_calorie_bounds(self):
        """Verify that calorie bounds."""
        self.submit({"calories": "0", "current_goal": "Maintenance"})
        self.assertAlmostEqual(self.read_json("user_personalization_data.json")["calories"], 0.0)

        self.submit({"calories": "10000"})
        self.assertAlmostEqual(self.read_json("user_personalization_data.json")["calories"], 10000.0)

        state = personalize.PreferencesState(_reflex_internal_init=True)
        personalize.PreferencesState.submit.fn(state, {"calories": "10001"})
        self.assertIn("0 to 10,000", state.calories_error)
        self.assertAlmostEqual(self.read_json("user_personalization_data.json")["calories"], 10000.0)

        state = personalize.PreferencesState(_reflex_internal_init=True)
        personalize.PreferencesState.submit.fn(state, {"calories": "-1"})
        self.assertIn("0 to 10,000", state.calories_error)
        self.assertAlmostEqual(self.read_json("user_personalization_data.json")["calories"], 10000.0)

        self.submit({"calories": ""})
        self.assertEqual(self.read_json("user_personalization_data.json")["calories"], "")

        self.submit({})
        self.assertEqual(self.read_json("user_personalization_data.json")["calories"], "")

    def test_fiber_is_clamped_before_save(self):
        """Verify that fiber is clamped before save."""
        self.submit({"calories": ""}, fiber=150)
        self.assertAlmostEqual(self.read_json("user_personalization_data.json")["fiber"], 100.0)

        self.submit({"calories": ""}, fiber=-4)
        self.assertAlmostEqual(self.read_json("user_personalization_data.json")["fiber"], 0.0)

    def test_negative_calories_are_rejected_without_saving(self):
        """Verify that negative calories are rejected without saving."""
        state = personalize.PreferencesState(_reflex_internal_init=True)
        personalize.PreferencesState.submit.fn(
            state,
            {"calories": "-500", "current_goal": "Weight Gain"},
        )
        self.assertIn("0 to 10,000", state.calories_error)
        self.assertFalse((self.folder / "user_personalization_data.json").exists())

    def test_allergy_and_diet_options_are_defined(self):
        """Verify that allergy and diet options are defined."""
        self.assertIn("Peanuts", personalize.FOOD_ALLERGIES)
        self.assertIn("Milk", personalize.FOOD_ALLERGIES)
        self.assertIn("Vegetarian", personalize.DIETS)
        self.assertIn("Vegan", personalize.DIETS)
        self.assertIn("Keto", personalize.DIETS)
        self.assertEqual(personalize.GOALS, ["Maintenance", "Weight Gain", "Weight Loss"])

    def test_invalid_goal_option_is_rejected(self):
        """Verify that invalid goal option is rejected."""
        state = personalize.PreferencesState(_reflex_internal_init=True)
        personalize.PreferencesState.submit.fn(
            state,
            {"calories": "", "current_goal": "Other"},
        )
        self.assertIn("listed options", state.goal_error)
        self.assertFalse((self.folder / "user_personalization_data.json").exists())

    def test_saved_fiber_is_loaded(self):
        """Verify that saved fiber is loaded."""
        self.write_personalization({"fiber": 45, "muscle_gain": True})
        state = SimpleNamespace(fiber=30.0)
        personalize.PreferencesState.load_saved_preferences.fn(state)
        self.assertEqual(state.fiber, 45.0)
        self.assertTrue(state.muscle_gain)



class TestNutritionTargets(TempDataCase):
    def test_activity_factors_and_sex_adjustment(self):
        """Verify that activity factors and sex adjustment."""
        expected = {
            "none": 2100.0,
            "low": 2406.25,
            "medium": 2712.5,
            "high": 3018.75,
            "extreme": 3325.0,
        }
        for activity, calories in expected.items():
            profile = dict(MALE_PROFILE, activity_level=activity)
            self.write_profile(profile)
            self.assertAlmostEqual(nutrition.calculate_targets(), calories, places=6, msg=activity)
            self.assertAlmostEqual(
                calories,
                maintenance(75, 180, 26, "male", activity),
                places=6,
            )

        self.write_profile(
            {
                "sex": "Female",
                "activity_level": "Low",
                "height": 165,
                "weight": 60,
                "age": 30,
            }
        )
        self.assertAlmostEqual(nutrition.calculate_targets(), 1815.34375, places=5)

        self.write_profile(
            {
                "sex": "Prefer not to disclose",
                "activity_level": "Low",
                "height": 180,
                "weight": 75,
                "age": 26,
            }
        )
        self.assertAlmostEqual(nutrition.calculate_targets(), 2292.125, places=5)

    def test_invalid_activity_level_uses_default(self):
        """Verify that invalid activity level uses default."""
        profile = {
            "sex": "Female",
            "weight": 65,
            "height": 165,
            "age": 25,
            "activity_level": "Invalid",
        }
        self.write_profile(profile)
        result = nutrition.calculate_targets()
        self.write_profile(dict(profile, activity_level="Low"))
        self.assertAlmostEqual(result, nutrition.calculate_targets())

    def test_zero_weight_uses_sex_specific_default(self):
        """Verify that zero weight uses sex specific default."""
        profile = {
            "sex": "Male",
            "weight": 0,
            "height": 180,
            "age": 25,
            "activity_level": "Medium",
        }
        self.write_profile(profile)
        result = nutrition.calculate_targets()
        profile.pop("weight")
        self.write_profile(profile)
        self.assertAlmostEqual(result, nutrition.calculate_targets())

    def test_missing_or_invalid_profile_uses_documented_defaults(self):
        """Verify that missing or invalid profile uses documented defaults."""
        self.assertAlmostEqual(nutrition.AVERAGE_WEIGHT_KG["male"], 199.0 * 0.45359237, places=6)
        self.assertAlmostEqual(nutrition.AVERAGE_HEIGHT_CM["male"], 68.9 * 2.54, places=6)
        self.assertAlmostEqual(nutrition.AVERAGE_WEIGHT_KG["female"], 171.8 * 0.45359237, places=6)
        self.assertAlmostEqual(nutrition.AVERAGE_HEIGHT_CM["female"], 63.5 * 2.54, places=6)

        self.write_profile({"sex": "Male", "activity_level": "Medium"})
        male_default = maintenance(
            nutrition.AVERAGE_WEIGHT_KG["male"],
            nutrition.AVERAGE_HEIGHT_CM["male"],
            40,
            "male",
            "medium",
        )
        self.assertAlmostEqual(nutrition.calculate_targets(), male_default, places=6)

        self.write_profile(
            {
                "sex": "Female",
                "activity_level": "High",
                "height": 10,
                "weight": 1000,
                "age": 2,
            }
        )
        female_default = maintenance(
            nutrition.AVERAGE_WEIGHT_KG["female"],
            nutrition.AVERAGE_HEIGHT_CM["female"],
            40,
            "female",
            "high",
        )
        self.assertAlmostEqual(nutrition.calculate_targets(), female_default, places=6)

        (self.folder / "user_data.json").write_text("{not json", encoding="utf-8")
        fallback = maintenance(nutrition.DEFAULT_WEIGHT_KG, nutrition.DEFAULT_HEIGHT_CM, 40, "other", "low")
        self.assertAlmostEqual(nutrition.calculate_targets(), fallback, places=6)

        (self.folder / "user_data.json").write_text("[1, 2, 3]", encoding="utf-8")
        self.assertAlmostEqual(nutrition.calculate_targets(), fallback, places=6)

        self.write_profile({"sex": "MALE", "activity_level": "EXTREME", "height": 180, "weight": 75, "age": 26})
        self.assertAlmostEqual(nutrition.calculate_targets(), 3325.0, places=6)

    def test_baseline_macros_and_zero_calorie_target(self):
        """Verify that baseline macros and zero calorie target."""
        self.write_profile(MALE_PROFILE)
        calories = 2712.5
        expected = baseline_macros(calories, 75)
        actual = nutrition.calculate_macro_targets(calories)
        for name in expected:
            self.assertAlmostEqual(actual[name], expected[name], places=6)

        self.assertAlmostEqual(
            actual["protein"] * 4 + actual["carbs"] * 4 + actual["fat"] * 9,
            calories,
            places=4,
        )

        zero = nutrition.calculate_macro_targets(0)
        self.assertEqual(zero["protein"], 0)
        self.assertEqual(zero["carbs"], 0)
        self.assertEqual(zero["fat"], 0)

    def test_goals_and_manual_calorie_override(self):
        """Verify that goals and manual calorie override."""
        self.write_profile(MALE_PROFILE)
        estimated = 2712.5
        base = baseline_macros(estimated, 75)

        self.write_personalization(
            {"calories": "", "current_goal": "Maintenance", "muscle_gain": False, "fiber": 30}
        )
        values = tc._get_target_values()
        self.assertAlmostEqual(values["calories"], estimated, places=6)
        self.assertAlmostEqual(values["protein"], base["protein"], places=6)
        self.assertIn("maintenance", values["goal_description"].lower())

        self.write_personalization(
            {"calories": "", "current_goal": "Maintenance", "muscle_gain": True, "fiber": 30}
        )
        values = tc._get_target_values()
        muscle_macros = shift_toward_protein(base, estimated)
        self.assertAlmostEqual(values["calories"], estimated, places=6)
        for name in muscle_macros:
            self.assertAlmostEqual(values[name], muscle_macros[name], places=5)
        self.assertGreater(values["protein"], base["protein"])
        self.assertAlmostEqual(
            values["protein"] * 4 + values["carbs"] * 4 + values["fat"] * 9,
            estimated,
            places=4,
        )
        self.assertIn("muscle gain", values["goal_description"].lower())

        self.write_personalization(
            {"calories": "", "current_goal": "Weight Gain", "muscle_gain": True, "fiber": 42}
        )
        values = tc._get_target_values()
        scale = (estimated + 200) / estimated
        self.assertAlmostEqual(values["calories"], estimated + 200, places=6)
        for name in muscle_macros:
            self.assertAlmostEqual(values[name], muscle_macros[name] * scale, places=5)
        self.assertAlmostEqual(values["fiber"], 42.0)

        self.write_personalization(
            {"calories": "", "current_goal": "Weight Loss", "muscle_gain": False, "fiber": 0}
        )
        values = tc._get_target_values()
        scale = (estimated - 200) / estimated
        self.assertAlmostEqual(values["calories"], estimated - 200, places=6)
        self.assertAlmostEqual(values["protein"], base["protein"] * scale, places=5)
        self.assertAlmostEqual(values["fiber"], 0.0)

        self.write_personalization(
            {"calories": 2500, "current_goal": "Weight Gain", "muscle_gain": False, "fiber": 30}
        )
        values = tc._get_target_values()
        manual = baseline_macros(2500, 75)
        self.assertAlmostEqual(values["calories"], 2500.0, places=6)
        self.assertAlmostEqual(values["protein"], manual["protein"], places=5)
        self.assertIn("as entered", values["goal_description"].lower())

        self.write_personalization(
            {"calories": 2500, "current_goal": "Weight Gain", "muscle_gain": True, "fiber": 80}
        )
        values = tc._get_target_values()
        manual_gain = shift_toward_protein(manual, 2500)
        self.assertAlmostEqual(values["calories"], 2500.0, places=6)
        self.assertAlmostEqual(values["protein"], manual_gain["protein"], places=5)
        self.assertAlmostEqual(values["fiber"], 80.0)
        self.assertIn("muscle gain", values["goal_description"].lower())

    def test_invalid_saved_targets_fall_back(self):
        """Verify that invalid saved targets fall back."""
        self.write_profile(MALE_PROFILE)
        self.write_personalization(
            {"calories": "nope", "current_goal": "Weight Loss", "muscle_gain": False, "fiber": 250}
        )
        values = tc._get_target_values()
        self.assertAlmostEqual(values["calories"], 2712.5 - 200, places=6)
        self.assertAlmostEqual(values["fiber"], 30.0)

        self.write_personalization(
            {"calories": 0, "current_goal": "Weight Gain", "muscle_gain": True, "fiber": 100}
        )
        values = tc._get_target_values()
        self.assertAlmostEqual(values["calories"], 0.0)
        self.assertAlmostEqual(values["protein"], 0.0)
        self.assertAlmostEqual(values["carbs"], 0.0)
        self.assertAlmostEqual(values["fat"], 0.0)
        self.assertAlmostEqual(values["fiber"], 100.0)


class TestRoutesWired(unittest.TestCase):
    def test_backend_pages_are_registered(self):
        """Verify that backend pages are registered."""
        from nutrispoke.nutrispoke import app
        from nutrispoke.states.targets import TargetState

        pages = app._unevaluated_pages
        self.assertEqual(pages["index"].route, "index")
        self.assertEqual(pages["onboarding"].route, "onboarding")
        self.assertEqual(pages["personalize"].route, "personalize")
        self.assertEqual(pages["targets"].route, "targets")
        self.assertIs(
            pages["personalize"].on_load[-1].fn,
            personalize.PreferencesState.load_setup.fn,
        )
        self.assertTrue(any(getattr(event, "fn", None) is TargetState.load_targets.fn
                            for event in pages["targets"].on_load))


if __name__ == "__main__":
    unittest.main()
