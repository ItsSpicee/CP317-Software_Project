"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      user_history.py
Purpose:     Persistent identity and dated profile/target snapshots for the
             local user.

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
from bisect import bisect_right
from datetime import datetime
from pathlib import Path
from threading import RLock
from uuid import uuid4

from .get_targets import get_targets

from ..paths import USER_DATA_FOLDER
_LOCK = RLock()
NUTRIENTS = ("calories", "protein", "carbs", "fat", "fiber")


def _read(path: Path, default):
    """Read user-history JSON, using a default only when the file is missing.

    Args:
        path: Filesystem path of the JSON file or history record.
        default: Fallback value when the requested data is unavailable or
            invalid.

    Returns:
        The decoded JSON value, or the supplied default if the file is absent.

    Raises:
        ValueError: If saved identity or history data is invalid, or the
            supplied form source is unsupported.
    """
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default
    except (json.JSONDecodeError, UnicodeError) as exc:
        raise ValueError("Saved user history is unreadable; it has not been overwritten.") from exc


def _save(path: Path, value) -> None:
    """Atomically save user-history JSON and remove the temporary file.

    Args:
        path: Filesystem path of the JSON file or history record.
        value: Value to validate, format, or assign.

    Raises:
        OSError: If user data or history cannot be written.
    """
    text = json.dumps(value, indent=2, allow_nan=False, ensure_ascii=False) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.stem}.{uuid4().hex}.tmp.json")
    try:
        temporary.write_text(text, encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def local_user(browser_token: str = "") -> dict:
    """Load or create the persistent local user's data identity.

    Args:
        browser_token: Browser identity to use when creating the local user;
            blank creates an ID.

    Returns:
        The saved data ID and setup-completion flag.

    Raises:
        ValueError: If saved identity or history data is invalid, or the
            supplied form source is unsupported.
    """
    with _LOCK:
        path = USER_DATA_FOLDER / "local_user.json"
        user = _read(path, None)
        if user is None:
            token = browser_token or uuid4().hex
            if any(not (c.isalnum() or c in "-_") for c in token):
                raise ValueError("A valid browser identity is required.")
            user = {"data_id": token, "setup_complete": False}
            _save(path, user)
        token = user.get("data_id") if isinstance(user, dict) else None
        if not isinstance(token, str) or not token or any(not (c.isalnum() or c in "-_") for c in token):
            raise ValueError("Saved local user identity is invalid.")
        return user


def data_session(browser_token: str = "") -> str:
    """Resolve the persistent data identity used across browser sessions.

    Args:
        browser_token: Browser identity to use when creating the local user;
            blank creates an ID.

    Returns:
        The local user's data_id, creating the identity file when necessary.
    """
    return local_user(browser_token)["data_id"]


def finish_setup(browser_token: str = "") -> None:
    """Persist the local user's setup-completion flag.

    Args:
        browser_token: Browser identity to use when creating the local user;
            blank creates an ID.

    Raises:
        OSError: If user data or history cannot be written.
    """
    with _LOCK:
        user = local_user(browser_token)
        _save(USER_DATA_FOLDER / "local_user.json", {**user, "setup_complete": True})


def snapshots() -> list[dict]:
    """Load, validate, and chronologically sort profile snapshots.

    Returns:
        Validated snapshots in ascending saved_at order.

    Raises:
        ValueError: If saved identity or history data is invalid, or the
            supplied form source is unsupported.
    """
    rows = _read(USER_DATA_FOLDER / "profile_history.json", [])
    if not isinstance(rows, list):
        raise ValueError("Saved profile history must contain a list.")
    for row in rows:
        try:
            if not isinstance(row, dict) or row["source"] not in ("profile", "preferences"):
                raise ValueError()
            datetime.fromisoformat(row["saved_at"])
            if not isinstance(row["profile"], dict) or not isinstance(row["preferences"], dict):
                raise ValueError()
            for key in NUTRIENTS:
                value = row["targets"][key]
                if type(value) not in (int, float) or not 0 <= value < float("inf"):
                    raise ValueError()
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Saved profile history contains an invalid snapshot.") from exc
    return sorted(rows, key=lambda row: row["saved_at"])


def save_user_data(source: str, payload: dict) -> None:
    """Save a form and its dated target snapshot with rollback on failure.

    Args:
        source: Submitted form type: profile or preferences.
        payload: Data sent to the planner or saved as a user submission.

    Raises:
        ValueError: If saved identity or history data is invalid, or the
            supplied form source is unsupported.
        OSError: If user data or history cannot be written.
    """
    if source not in ("profile", "preferences"):
        raise ValueError("Unknown user data source.")
    with _LOCK:
        profile_path = USER_DATA_FOLDER / "user_data.json"
        preferences_path = USER_DATA_FOLDER / "user_personalization_data.json"
        profile = payload if source == "profile" else _read(profile_path, {})
        preferences = payload if source == "preferences" else _read(preferences_path, {})
        if not isinstance(profile, dict) or not isinstance(preferences, dict):
            raise ValueError("Saved profile and preferences must contain objects.")
        rows = snapshots()
        now = datetime.now().astimezone().isoformat()
        targets = get_targets(profile, preferences)
        snapshot = {"saved_at": now, "source": source, "profile": profile,
                    "preferences": preferences, "targets": {key: targets[key] for key in NUTRIENTS}}
        # Repeated saves on a day do not manufacture additional measurements.
        duplicate = bool(rows) and rows[-1]["saved_at"][:10] == now[:10] and all(
            rows[-1][key] == snapshot[key] for key in ("source", "profile", "preferences", "targets"))
        path = profile_path if source == "profile" else preferences_path
        previous = _read(path, None)
        _save(path, payload)
        try:
            if not duplicate:
                _save(USER_DATA_FOLDER / "profile_history.json", [*rows, snapshot])
        except Exception:
            if previous is None:
                path.unlink(missing_ok=True)
            else:
                _save(path, previous)
            raise


def targets_on(day: str, rows: list[dict] | None = None) -> dict | None:
    """Find the last nutrition target snapshot on or before a date.

    Args:
        day: Calendar date in YYYY-MM-DD format.
        rows: Chronologically sorted profile snapshots; None loads saved
            history.

    Returns:
        The applicable target mapping, or None if the date precedes all
        snapshots.
    """
    rows = snapshots() if rows is None else rows
    index = bisect_right(rows, day, key=lambda row: row["saved_at"][:10]) - 1
    return rows[index]["targets"] if index >= 0 else None


def ensure_baseline() -> None:
    """Create today's baseline history for an existing installation."""
    with _LOCK:
        if (USER_DATA_FOLDER / "profile_history.json").exists():
            return
        if (USER_DATA_FOLDER / "user_data.json").exists() and (USER_DATA_FOLDER / "user_personalization_data.json").exists():
            save_user_data("preferences", _read(USER_DATA_FOLDER / "user_personalization_data.json", {}))
