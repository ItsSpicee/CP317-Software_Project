"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      seed_demo_data.py
Purpose:     Create sample tracking and progress data for a local demonstration.

Description:
    Run from Application: python scripts/seed_demo_data.py [--reset]
    Stop the application before running this script. It creates a completed
    sample profile, 30 days of meal history, five dated weight and target
    snapshots, and four grocery purchase records. Dates are relative to the day
    the script runs. It refuses to overwrite existing data unless --reset is
    supplied, which erases all saved data and disables encryption first.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
"""

import argparse
import sys
from datetime import datetime, timedelta
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_ROOT))

from nutrispoke.backend import storage, tracking_data, user_history
from nutrispoke.backend.get_targets import get_targets
from nutrispoke.paths import USER_DATA_FOLDER


def seed():
    """Save a sample profile, dated targets, meals, weights, and purchases."""
    today = datetime.now().astimezone().date()
    session = "demo-user"
    root = USER_DATA_FOLDER
    profile = {"name": "Alex Morgan", "age": 28, "sex": "Male", "height": 178,
               "weight": 78, "activity_level": "Medium"}
    preferences = {"calories": "", "current_goal": "Maintenance", "muscle_gain": False,
                   "fiber": 30, "allergies": [], "diet_types": [], "religious_restrictions": []}
    targets = get_targets(profile, preferences)
    target_values = {key: targets[key] for key in user_history.NUTRIENTS}
    storage.write_json(root / "local_user.json", {"data_id": session, "setup_complete": True})
    storage.write_json(root / "user_data.json", profile)
    storage.write_json(root / "user_personalization_data.json", preferences)

    snapshots = []
    for offset, weight in ((29, 79.2), (22, 78.9), (15, 78.7), (8, 78.3), (1, 78.0)):
        day = today - timedelta(days=offset)
        snapshots.append({"saved_at": f"{day}T09:00:00", "source": "profile",
                          "profile": {**profile, "weight": weight}, "preferences": preferences,
                          "targets": target_values})
    storage.write_json(root / "profile_history.json", snapshots)

    recipes = [
        ("Oatmeal with berries", "Breakfast", 420, 18, 65, 11, 9),
        ("Chicken and rice bowl", "Lunch", 620, 42, 71, 18, 6),
        ("Salmon with potatoes and vegetables", "Dinner", 680, 43, 63, 26, 8),
        ("Yogurt and fruit", "Snack", 230, 14, 30, 6, 3),
    ]
    for offset in range(30):
        day = today - timedelta(days=offset)
        meals = []
        for index, (name, kind, calories, protein, carbs, fat, fiber) in enumerate(recipes):
            if offset % 5 == 3 and index == 3:
                continue
            meals.append({"meal_id": f"demo-{day.isoformat()}-{index}", "name": name,
                          "description": "Sample meal for demonstration", "meal_type": kind,
                          "servings": 1, "ingredients": [], "instructions": [], "made": True,
                          "made_at": f"{day.isoformat()}T{8 + index * 3:02d}:00:00",
                          "consumed_ingredients": [], "calories": calories, "protein": protein,
                          "carbs": carbs, "fat": fat, "fiber": fiber})
        path = root / "sessions" / session / "meals_made" / f"meals_{day.isoformat()}.json"
        storage.write_json(path, {"date": day.isoformat(), "meals": meals})

    for offset in (2, 9, 16, 23):
        day = today - timedelta(days=offset)
        path = root / "sessions" / session / "purchases" / f"grocery_purchase_{day.isoformat()}_120000_{offset:032x}.json"
        storage.write_json(path, {"purchased_at": f"{day.isoformat()}T12:00:00",
                                  "plan_id": f"demo-{offset}", "items": [
                                      {"name": "Rice", "quantity_g": 1000},
                                      {"name": "Chicken", "quantity_g": 800},
                                      {"name": "Broccoli", "quantity_g": 500},
                                  ]})
    daily = tracking_data.daily_report(session, today.isoformat())
    progress = tracking_data.history_report(session, 30)
    print(f"Created {len(daily['meals'])} meals for today and {progress['logged_days']} days of history.")


def main():
    """Parse the reset option and populate an empty local installation."""
    parser = argparse.ArgumentParser(description="Create local demonstration tracking history.")
    parser.add_argument("--reset", action="store_true", help="erase all existing local data before seeding")
    args = parser.parse_args()
    owner = storage.service()
    if args.reset:
        owner.change("reset")
    elif owner.path.exists() or any(USER_DATA_FOLDER.glob("*.json")) or any(USER_DATA_FOLDER.glob("sessions/*")):
        parser.error("Existing data found. Use --reset only if you intend to erase it.")
    seed()


if __name__ == "__main__":
    main()
