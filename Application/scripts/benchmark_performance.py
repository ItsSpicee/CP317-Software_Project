"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      benchmark_performance.py
Purpose:     Repeatable local benchmarks using synthetic data, never the user's
             files.

Description:
    Run from Application: python scripts/benchmark_performance.py [--profile]
    Timings exclude imports and fixture creation; these are not browser FPS or
    API latency measurements. File-read counts make the I/O changes
    reproducible.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
"""

import cProfile
import asyncio
import inspect
import json
import statistics
import sys
import tempfile
from contextlib import ExitStack
from datetime import timedelta
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

APP_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_ROOT))

from nutrispoke.backend import grocery_planner, meal_planner, tracking_data, user_history, storage
from nutrispoke.states.groceries import GroceryState
from nutrispoke.states.tracking import ProgressState
from reflex.utils.serializers import serialize


def write(root, relative, value):
    """Write a synthetic JSON fixture beneath the temporary benchmark root.

    Args:
        root: Temporary directory used exclusively for synthetic benchmark
            data.
        relative: Fixture file path relative to the temporary root.
        value: Synthetic JSON data to serialize.
    """
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def fixture(root):
    """Create two years of synthetic meal, profile, and purchase records.

    Args:
        root: Temporary directory used exclusively for synthetic benchmark
            data.

    Returns:
        The nutrient totals used in the synthetic meal fixture.
    """
    today = tracking_data.today()
    nutrients = dict(calories=600, protein=35, carbs=70, fat=20, fiber=8)
    meal = {"meal_id": "prepared", "name": "Rice bowl", "description": "Synthetic recipe",
            "meal_type": "Lunch", "servings": 1, "ingredients": [{"name": "Rice", "quantity_g": 100}],
            "instructions": ["Cook rice."], **nutrients}
    targets = dict(calories=2100, protein=100, carbs=250, fat=70, fiber=30)
    snapshots = []
    for offset in range(730):
        day = (today - timedelta(days=729 - offset)).isoformat()
        for hour in (9, 18):
            snapshots.append({"saved_at": f"{day}T{hour:02d}:00:00+00:00", "source": "profile",
                              "profile": {"weight": 80, "height": 180, "age": 25},
                              "preferences": {"fiber": 30}, "targets": targets})
        write(root, f"sessions/bench/meals_made/meals_{day}.json", {"date": day, "meals": [meal] * 3})
        if offset % 2 == 0:
            write(root, f"sessions/bench/purchases/grocery_purchase_{day}_120000_{offset:032x}.json",
                  {"purchased_at": f"{day}T12:00:00+00:00", "plan_id": str(offset),
                   "items": [{"name": "Rice", "quantity_g": 1000}]})
    write(root, "profile_history.json", snapshots)
    write(root, "local_user.json", {"data_id": "bench", "setup_complete": True})
    meal = {**meal, "meal_id": "not-made", "made": False}
    write(root, "sessions/bench/meal_suggestions.json", {"meals": [meal], "notes": "Synthetic"})
    return nutrients


def measure(label, operation):
    """Print five-run timings and warm file-read counts for an operation.

    Args:
        label: Visible label for the component or operation.
        operation: Zero-argument callable whose execution time and reads are
            measured.
    """
    def run():
        """Run the benchmark operation, awaiting asynchronous results when needed."""
        result = operation()
        if inspect.isawaitable(result):
            asyncio.run(result)

    times = []
    for _ in range(5):
        start = perf_counter()
        run()
        times.append((perf_counter() - start) * 1000)
    reads = 0
    read_text = Path.read_text

    def count(path, *args, **kwargs):
        """Count a benchmark file read before delegating to Path.read_text.

        Args:
            path: Path instance intercepted by the patched read_text method.
            *args: Additional positional arguments forwarded to Path.read_text.
            **kwargs: Additional keyword arguments forwarded to Path.read_text.

        Returns:
            The file text returned by the original Path.read_text method.
        """
        nonlocal reads
        reads += 1
        return read_text(path, *args, **kwargs)

    with patch.object(Path, "read_text", count):
        run()
    print(f"{label}: first {times[0]:.2f} ms; median {statistics.median(times):.2f} ms; {reads} warm file reads")


def main():
    """Run isolated synthetic benchmarks and optional cumulative-time profiling."""
    with tempfile.TemporaryDirectory(prefix=".perf-", dir=APP_ROOT) as directory, ExitStack() as stack:
        root = Path(directory)
        nutrients = fixture(root)
        for module in (tracking_data, user_history, grocery_planner, meal_planner, storage):
            stack.enter_context(patch.object(module, "USER_DATA_FOLDER", root))
        print("Synthetic fixture: 730 meal days, 1,460 profile snapshots, 365 purchases")
        measure("90-day report", lambda: tracking_data.history_report("bench", 90))
        state = ProgressState(_reflex_internal_init=True)
        state.span = "90"
        measure("Progress page load", lambda: ProgressState.load_progress.fn(state))

        async def switch_metrics():
            """Exercise six progress metric changes against the synthetic report cache."""
            for metric in ("protein", "carbs", "fat", "fiber", "weight", "calories"):
                await ProgressState.choose_nutrient.fn(state, metric)

        measure("Six metric switches", switch_metrics)
        measure("Meal suggestion load", lambda: meal_planner.load_meal_suggestion("bench"))
        measure("Grocery purchase lookup", lambda: grocery_planner.is_purchased({"plan_id": "not-bought"}, "bench"))
        groceries = GroceryState(_reflex_internal_init=True)
        items = [{"name": f"Food {i}", "grocery_type": "produce", "quantity_g": 100,
                  "preparation": "Raw", **nutrients} for i in range(100)]
        groceries._apply_suggestion({"items": items, "notes": "Synthetic", "estimated_weekly_totals": nutrients})
        payload = json.dumps(groceries.dict(), default=serialize)
        original = json.loads(payload)
        public = next(iter(original.values()))
        display_key = next(key for key in public if key.startswith("display_items"))
        public[display_key.replace("display_items", "items", 1)] = public[display_key]
        original_size = len(json.dumps(original).encode("utf-8"))
        print(f"Grocery state JSON, 100 items: {len(payload.encode('utf-8')):,} bytes; "
              f"equivalent original duplicate-list payload: {original_size:,} bytes")
        if "--profile" in sys.argv:
            tracking_data._cached_history_report.cache_clear()
            profiler = cProfile.Profile()
            profiler.runcall(tracking_data.history_report, "bench", 90)
            profiler.print_stats(sort="cumulative")


if __name__ == "__main__":
    main()
