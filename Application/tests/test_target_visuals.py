"""The visual macro wheel must agree with the target values it displays."""

import unittest
from unittest.mock import patch

from nutrispoke.states.targets import TargetState, _macro_arcs


class TargetVisualTests(unittest.TestCase):
    def test_zero_target_has_no_fabricated_slices(self):
        arcs = _macro_arcs({"protein": "0%", "carbs": "0%", "fat": "0%"})
        self.assertTrue(all(arc["path"] == "" for arc in arcs))

    def test_full_share_uses_a_complete_circle(self):
        arcs = _macro_arcs({"protein": "100%", "carbs": "0%", "fat": "0%"})
        self.assertEqual(arcs[0]["path"].count("A 36 36"), 2)
        self.assertEqual(arcs[0]["share"], "100%")
        self.assertEqual(arcs[1]["path"], "")

    def test_shares_keep_labels_and_do_not_produce_invalid_geometry(self):
        arcs = _macro_arcs({"protein": "20%", "carbs": "50%", "fat": "30%"})
        self.assertEqual([arc["share"] for arc in arcs], ["20%", "50%", "30%"])
        self.assertEqual([arc["key"] for arc in arcs], ["protein", "carbs", "fat"])
        for arc in arcs:
            self.assertTrue(arc["path"].startswith("M "))
            self.assertNotIn("nan", arc["path"].lower())

    def test_loading_targets_keeps_the_actual_numbers_and_wheel_in_sync(self):
        values = dict(calories=2000, calorie_copy="Your calorie target", protein=100, carbs=250,
                      fat=66.666, fiber=30, protein_width="20%", carbs_width="50%", fat_width="30%",
                      protein_note="20% of calories", carbs_note="50% of calories", fat_note="30% of calories",
                      goal_description="Maintenance", profile_line="", detail_line="Maintenance")
        state = TargetState(_reflex_internal_init=True)
        with patch("nutrispoke.states.targets._get_target_values", return_value=values):
            TargetState.load_targets.fn(state)
        self.assertEqual(state.calories, "2,000")
        self.assertEqual(state.protein, "100 g")
        self.assertEqual(state.wheel_segments[0]["share"], "20%")
        self.assertTrue(state.has_energy)


if __name__ == "__main__":
    unittest.main()
