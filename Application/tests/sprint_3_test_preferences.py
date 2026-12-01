"""PROF-02 tests. Run from outer Application:
python -m unittest discover -s tests -p 'sprint_3_test_preferences.py' -v
Temporary storage and simulated AI responses; no real API requests.
Checks saved choices and planner inputs, not AI food compliance.
"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from Application import personalize as prefs
from Application import grocery_planner as grocery
from Application import meal_planner as meals
from Application import inventory

OPTIONS = ('Halal', 'Kosher', 'Hindu vegetarian', 'Jain vegetarian')

class TestReligiousRestrictions(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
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
            prefs.PersonalizationState.submit.fn(self.state, {})

    def reload(self):
        restored = self.new_state()
        prefs.PersonalizationState.load_saved_preferences.fn(restored)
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
        prefs.PersonalizationState.toggle_religious_restriction.fn(self.state, 'Halal', False)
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
        toggle = prefs.PersonalizationState.toggle_religious_restriction.fn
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
        prefs.PersonalizationState.submit.fn(self.state, {})
        self.assertFalse(grocery.suggestion_path('test').exists())
        self.assertFalse(meals.suggestion_path('test').exists())
        self.assertEqual(inventory.get_inventory(session_id='test'), before)
        self.assertEqual(self.reload().religious_restrictions, ['Halal'])

if __name__ == '__main__':
    unittest.main()
