"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      tracking_data.py
Purpose:     Read-only reports over the existing session meal and purchase
             records.

Description:
    Provides backend support for the responsibilities described above.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
"""

import json
from . import storage
import math
import re
from copy import deepcopy
from datetime import date, datetime, timedelta
from pathlib import Path
from functools import lru_cache

from .user_history import snapshots, targets_on
from .history_index import directory_manifest, file_signature

from ..paths import USER_DATA_FOLDER
NUTRIENTS = ("calories", "protein", "carbs", "fat", "fiber")
_DATED_PURCHASE = re.compile(r"grocery_purchase_(\d{4}-\d{2}-\d{2})_\d{6}_[0-9a-f]{32}\.json\Z")


def history_revision(session_id: str) -> tuple:
    """Build a report freshness token from the date and saved history.

    Args:
        session_id: Data-session identifier used to select saved records.

    Returns:
        A token covering today's date, the session folder, and history
        metadata.
    """
    folder = _folder(session_id)
    return (today().isoformat(), str(folder),
            file_signature(USER_DATA_FOLDER / "profile_history.json"),
            directory_manifest(folder / "meals_made", "meals_*.json"),
            directory_manifest(folder / "purchases", "grocery_purchase_*.json"))


def today() -> date:
    """Return today's date in the machine's local timezone."""
    return datetime.now().astimezone().date()


def parse_day(value: str) -> date:
    """Validate an ISO calendar date on or before today.

    Args:
        value: Calendar date text in exact YYYY-MM-DD format, on or before
            today.

    Returns:
        The parsed date.

    Raises:
        ValueError: If the date is malformed, not canonical ISO format, or in
            the future.
    """
    try:
        day = date.fromisoformat(value)
        if day.isoformat() != value or day > today():
            raise ValueError()
        return day
    except (ValueError, TypeError) as exc:
        raise ValueError("Choose a valid date on or before today.") from exc


def _folder(session_id: str) -> Path:
    """Resolve the tracking directory for a validated session identifier.

    Args:
        session_id: Data-session identifier used to select saved records.

    Returns:
        The session's data directory without creating it.

    Raises:
        ValueError: If the session identifier is empty or contains unsupported
            characters.
    """
    if not isinstance(session_id, str) or not session_id or any(
        not (char.isalnum() or char in "-_") for char in session_id
    ):
        raise ValueError("A valid browser session is required to view tracking.")
    return USER_DATA_FOLDER / "sessions" / session_id


def _read(path: Path) -> dict:
    """Read and validate a saved tracking JSON object.

    Args:
        path: Filesystem path of the JSON file or history record.

    Returns:
        The decoded history object.

    Raises:
        ValueError: If a supplied value, report range, or saved history record
            is invalid.
    """
    try:
        value = storage.read_json(path)
    except (json.JSONDecodeError, UnicodeError) as exc:
        raise ValueError("Saved tracking history is unreadable.") from exc
    if not isinstance(value, dict):
        raise ValueError("Saved tracking history must contain an object.")
    return value


def _number(value) -> float:
    """Require a finite, nonnegative numeric history value.

    Args:
        value: Value to validate, format, or assign.

    Returns:
        The validated value as a float.

    Raises:
        ValueError: If a supplied value, report range, or saved history record
            is invalid.
    """
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError("Saved tracking history contains invalid nutrition or quantities.")
    return float(value)


def daily_report(session_id: str, day: str) -> dict:
    """Summarize completed meals and full-recipe nutrients for a date.

    Args:
        session_id: Data-session identifier used to select saved records.
        day: Calendar date in YYYY-MM-DD format.

    Returns:
        The date, meal rows, and totals; missing history produces no meals and
        zero totals.

    Raises:
        ValueError: If a supplied value, report range, or saved history record
            is invalid.
    """
    parse_day(day)
    path = _folder(session_id) / "meals_made" / f"meals_{day}.json"
    meals = _read(path).get("meals") if storage.exists(path) else []
    if not isinstance(meals, list):
        raise ValueError("Saved meal history must contain a meals list.")
    rows = []
    for meal in meals:
        if not isinstance(meal, dict) or not isinstance(meal.get("name"), str):
            raise ValueError("Saved meal history contains an invalid meal.")
        rows.append({"name": meal["name"], **{key: _number(meal.get(key, 0)) for key in NUTRIENTS}})
    return {"date": day, "meals": rows, "totals": {
        key: sum(row[key] for row in rows) for key in NUTRIENTS
    }}


def history_report(session_id: str, days: int) -> dict:
    """Build a calendar-day nutrition, weight, and purchase report.

    Args:
        session_id: Data-session identifier used to select saved records.
        days: Report window length; must be 7, 30, or 90 calendar days.

    Returns:
        A copy of the report with daily series, purchases, counts, and logged-
        day averages.

    Raises:
        ValueError: If a supplied value, report range, or saved history record
            is invalid.
    """
    if type(days) is not int or days not in (7, 30, 90):
        raise ValueError("Choose a 7, 30, or 90 day range.")
    revision = history_revision(session_id)
    # Bound process memory and return a copy: callers cannot modify cached data.
    return deepcopy(_cached_history_report(session_id, days, revision))


@lru_cache(maxsize=6)
def _cached_history_report(session_id: str, days: int, revision: tuple) -> dict:
    """Assemble and cache a history report for a specific revision.

    Args:
        session_id: Data-session identifier used to select saved records.
        days: Report window length; must be 7, 30, or 90 calendar days.
        revision: Date and filesystem metadata identifying the report-cache
            revision.

    Returns:
        Daily series, purchase rows, meal counts, and averages over logged
        days.

    Raises:
        ValueError: If a supplied value, report range, or saved history record
            is invalid.
    """
    folder = _folder(session_id)
    saved_profiles = snapshots()
    end = date.fromisoformat(revision[0])
    start = end - timedelta(days=days - 1)
    series = []
    for offset in range(days):
        day = (start + timedelta(days=offset)).isoformat()
        report = daily_report(session_id, day)
        logged = bool(report["meals"])
        series.append({"date": day, "meals": len(report["meals"]),
                       **{key: report["totals"][key] if logged else None for key in NUTRIENTS},
                       "targets": targets_on(day, saved_profiles), "weight": None,
                       "purchases": 0, "quantity_g": 0.0})
    by_day = {row["date"]: row for row in series}
    # Only actual profile submissions produce weight observations. Blank weights
    # and preference edits never create estimated or repeated measurements.
    for snapshot in saved_profiles:
        day = snapshot["saved_at"][:10]
        weight = snapshot["profile"].get("weight")
        if day in by_day and snapshot["source"] == "profile" and type(weight) in (int, float) and 30 <= weight <= 300:
            by_day[day]["weight"] = weight
    purchases = []
    for path in storage.glob(folder / "purchases", "grocery_purchase_*.json"):
        # App-written names carry the date. Legacy names still use the JSON date.
        match = _DATED_PURCHASE.fullmatch(path.name)
        if match and not start.isoformat() <= match[1] <= end.isoformat():
            continue
        purchase = _read(path)
        try:
            day = datetime.fromisoformat(purchase["purchased_at"]).date().isoformat()
        except (KeyError, ValueError, TypeError) as exc:
            raise ValueError("Saved purchase history contains an invalid date.") from exc
        if day not in by_day:
            continue
        items = purchase.get("items")
        if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
            raise ValueError("Saved purchase history contains invalid items.")
        quantity = sum(_number(item.get("quantity_g")) for item in items)
        names = [str(item.get("name", "Unnamed item")) for item in items]
        purchases.append({"date": day, "items": len(items), "quantity_g": quantity,
                          "names": ", ".join(names)})
        by_day[day]["purchases"] += 1
        by_day[day]["quantity_g"] += quantity
    logged_days = [row for row in series if row["meals"]]
    return {"series": series, "purchases": sorted(purchases, key=lambda row: row["date"], reverse=True),
            "logged_days": len(logged_days), "meal_count": sum(row["meals"] for row in series),
            "averages": {key: sum(row[key] for row in logged_days) / len(logged_days)
                         if logged_days else 0.0 for key in NUTRIENTS}}


storage._cache_clearers.append(_cached_history_report.cache_clear)
