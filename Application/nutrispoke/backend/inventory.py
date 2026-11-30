"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      inventory.py
Purpose:     Session inventory shared by the Inventory, Groceries, and Meals
             pages.

Description:
    One JSON file contains all session inventories. A process lock serializes
    read/modify/write operations in this single-process prototype.

    Every saved item keeps at least 1 g, so each operation checks its result
    before saving. A failed check leaves the file untouched.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
"""

import json
import math
from threading import RLock
from uuid import uuid4

from ..paths import INVENTORY_FILE
GROCERY_TYPES = ("meat", "dairy", "produce", "dry_goods")
TYPE_LABELS = {"meat": "Meat", "dairy": "Dairy", "produce": "Produce", "dry_goods": "Dry goods"}
MAX_NAME_LENGTH = 80
MAX_QUANTITY_G = 100_000
_LOCK = RLock()


def _session(value: str) -> str:
    """Validate and trim an inventory session identifier.

    Args:
        value: Nonempty inventory session identifier.

    Returns:
        The nonempty session identifier without surrounding whitespace.

    Raises:
        ValueError: If the session identifier is absent, blank, or not a
            string.
    """
    if not isinstance(value, str) or not value.strip():
        raise ValueError("A browser session is required to use inventory.")
    return value.strip()


def _name(value: str, *, check_length: bool = True) -> str:
    """Normalize whitespace and validate an inventory item name.

    Args:
        value: Item name whose whitespace should be normalized.
        check_length: Whether to enforce the maximum item-name length.

    Returns:
        The normalized item name with its original capitalization.

    Raises:
        ValueError: If the name is blank, not a string, or exceeds the enforced
            length limit.
    """
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Enter an item name.")
    name = " ".join(value.split())
    if check_length and len(name) > MAX_NAME_LENGTH:
        raise ValueError(f"Use {MAX_NAME_LENGTH} characters or fewer for the item name.")
    return name


def _number(value) -> float:
    """Convert a nonboolean value to a finite weight.

    Args:
        value: Weight in grams or text to validate according to this helper.

    Returns:
        The weight as a finite floating-point number in grams.

    Raises:
        ValueError: If the weight is boolean, nonnumeric, nonfinite, or exceeds
            the enforced limit.
    """
    if isinstance(value, bool):
        raise ValueError("Enter a finite weight in grams.")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Enter a finite weight in grams.") from exc
    if not math.isfinite(number):
        raise ValueError("Enter a finite weight in grams.")
    return number


def _quantity(value: float) -> float:
    """Round gram quantities and enforce the per-item ceiling.

    Args:
        value: Weight in grams or text to validate according to this helper.

    Returns:
        The quantity in grams rounded to three decimal places.

    Raises:
        ValueError: If the weight is boolean, nonnumeric, nonfinite, or exceeds
            the enforced limit.
    """
    quantity = round(_number(value), 3)
    if quantity > MAX_QUANTITY_G:
        raise ValueError(f"An item can hold at most {MAX_QUANTITY_G:,} g.")
    return quantity


def _category(value: str) -> str:
    """Validate an inventory grocery category.

    Args:
        value: Grocery category identifier to validate.

    Returns:
        The supported category identifier.

    Raises:
        ValueError: If the category is unsupported.
    """
    if value not in GROCERY_TYPES:
        raise ValueError("Choose meat, dairy, produce, or dry_goods.")
    return value


def _grams(value: float) -> str:
    """Format a weight with a gram suffix and trimmed decimal zeros.

    Args:
        value: Weight in grams or text to validate according to this helper.

    Returns:
        The weight formatted to at most two decimal places with a g suffix.
    """
    return f"{value:,.2f}".rstrip("0").rstrip(".") + " g"


def _read() -> dict:
    """Read and validate all saved session inventories.

    Returns:
        The inventory object, or an empty sessions mapping when no file exists.

    Raises:
        ValueError: If saved inventory cannot be decoded or contains invalid
            records.
    """
    try:
        data = json.loads(INVENTORY_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"sessions": {}}
    except (json.JSONDecodeError, UnicodeError) as exc:
        raise ValueError("Saved inventory is unreadable. It has not been overwritten.") from exc
    try:
        if not isinstance(data, dict) or not isinstance(data.get("sessions"), dict):
            raise ValueError()
        for session_id, items in data["sessions"].items():
            _session(session_id)
            if not isinstance(items, list):
                raise ValueError()
            names = set()
            for item in items:
                if not isinstance(item, dict):
                    raise ValueError()
                name = _name(item.get("name"), check_length=False).casefold()
                if name in names or item.get("grocery_type") not in GROCERY_TYPES:
                    raise ValueError()
                names.add(name)
                if type(item.get("quantity_g")) not in (int, float) or _number(item["quantity_g"]) < 1:
                    raise ValueError()
    except ValueError as exc:
        raise ValueError("Saved inventory has invalid data. It has not been overwritten.") from exc
    return data


def _save(data: dict) -> None:
    """Atomically replace the inventory file with validated JSON data.

    Args:
        data: Inventory object containing all session inventories.

    Raises:
        OSError: If the inventory file cannot be read or replaced.
    """
    text = json.dumps(data, indent=4, ensure_ascii=False, allow_nan=False) + "\n"
    INVENTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = INVENTORY_FILE.with_name(f".inventory.{uuid4().hex}.tmp.json")
    try:
        temporary.write_text(text, encoding="utf-8")
        temporary.replace(INVENTORY_FILE)
    finally:
        temporary.unlink(missing_ok=True)


def _lookup(items: list[dict], name: str) -> dict | None:
    """Find an inventory item by its case-insensitive name.

    Args:
        items: Inventory or grocery entries to process.
        name: Name displayed or matched by this operation.

    Returns:
        The matching entry, or None when it is absent.
    """
    key = name.casefold()
    return next((item for item in items if item["name"].casefold() == key), None)


def _find(items: list[dict], name: str) -> dict:
    """Require an inventory entry with the requested name.

    Args:
        items: Inventory or grocery entries to process.
        name: Name displayed or matched by this operation.

    Returns:
        The matching inventory entry.

    Raises:
        ValueError: If the named item is absent from the inventory.
    """
    item = _lookup(items, name)
    if item is None:
        raise ValueError(f"{name} is not in your inventory.")
    return item


def get_inventory(*, session_id: str) -> list[dict]:
    """Load a session's inventory, treating missing inventories as empty.

    Args:
        session_id: Data-session identifier used to select saved records.

    Returns:
        The requested session's inventory entries.

    Raises:
        ValueError: If the session identifier or saved inventory is invalid.
        OSError: If the saved inventory cannot be read.
    """
    session_id = _session(session_id)
    with _LOCK:
        return _read()["sessions"].get(session_id, [])


def add(item: str, amount: float, grocery_type: str, *, session_id: str) -> list[dict]:
    """Save an inventory addition, merging names within the same category.

    Args:
        item: Inventory item name, matched without regard to case.
        amount: Weight to add in grams; must be at least 1 g. The resulting
            item quantity must not exceed 100,000 g.
        grocery_type: Category identifier: meat, dairy, produce, or dry_goods.
            An existing item must use its saved category.
        session_id: Data-session identifier used to select saved records.

    Returns:
        The updated session inventory.

    Raises:
        ValueError: If session or item data is invalid, saved inventory is
            malformed, or a weight rule would be violated.
        OSError: If the inventory file cannot be read or replaced.
    """
    session_id, name, amount = _session(session_id), _name(item), _number(amount)
    if amount < 1:
        raise ValueError("Add at least 1 gram.")
    grocery_type = _category(grocery_type)
    with _LOCK:
        data = _read()
        items = data["sessions"].setdefault(session_id, [])
        existing = _lookup(items, name)
        if existing is None:
            items.append({"name": name, "quantity_g": _quantity(amount), "grocery_type": grocery_type})
        else:
            if existing["grocery_type"] != grocery_type:
                label = TYPE_LABELS[existing["grocery_type"]]
                raise ValueError(f"{existing['name']} is already listed under {label}. Use that category.")
            existing["quantity_g"] = _quantity(existing["quantity_g"] + amount)
        _save(data)
        return items


def add_many(groceries: list[dict], *, session_id: str) -> list[dict]:
    """Validate and add a purchased grocery list in one save.

    Each entry needs name, quantity_g, and grocery_type. Names already in the
    inventory are topped up and keep their existing category. Amounts under 1 g
    are rounded up to 1 g, since an item must hold at least 1 g. Nothing is
    saved unless every entry is valid.

    Args:
        groceries: Purchased entries with name, quantity_g, and grocery_type
            fields.
        session_id: Data-session identifier used to select saved records.

    Returns:
        The updated session inventory after all additions succeed.

    Raises:
        ValueError: If session or item data is invalid, saved inventory is
            malformed, or a weight rule would be violated.
        OSError: If the inventory file cannot be read or replaced.
    """
    session_id = _session(session_id)
    if not isinstance(groceries, list) or not groceries:
        raise ValueError("There are no groceries to add.")

    incoming: dict[str, dict] = {}
    for grocery in groceries:
        if not isinstance(grocery, dict):
            raise ValueError("Each grocery must be an object.")
        name = _name(grocery.get("name"))
        amount = _number(grocery.get("quantity_g"))
        if amount <= 0:
            raise ValueError(f"{name} needs a positive weight.")
        grocery_type = _category(grocery.get("grocery_type"))
        key = name.casefold()
        if key in incoming:
            incoming[key]["quantity_g"] += amount
        else:
            incoming[key] = {"name": name, "quantity_g": amount, "grocery_type": grocery_type}

    with _LOCK:
        data = _read()
        items = data["sessions"].setdefault(session_id, [])
        updates = []
        for entry in incoming.values():
            existing = _lookup(items, entry["name"])
            current = existing["quantity_g"] if existing else 0
            updates.append((existing, entry, _quantity(current + max(entry["quantity_g"], 1))))
        # Every total passed its check, so apply them all.
        for existing, entry, quantity in updates:
            if existing is None:
                items.append({"name": entry["name"], "quantity_g": quantity, "grocery_type": entry["grocery_type"]})
            else:
                existing["quantity_g"] = quantity
        _save(data)
        return items


def remove(item: str, amount: float, *, session_id: str) -> list[dict]:
    """Subtract a positive gram amount and save the remaining inventory.

    Reject over-removal and partial removals that would leave less than 1 g.

    Args:
        item: Inventory item name, matched without regard to case.
        amount: Weight to add or remove, in grams.
        session_id: Data-session identifier used to select saved records.

    Returns:
        The updated inventory, with fully consumed items removed.

    Raises:
        ValueError: If session or item data is invalid, saved inventory is
            malformed, or a weight rule would be violated.
        OSError: If the inventory file cannot be read or replaced.
    """
    session_id, name, amount = _session(session_id), _name(item), _number(amount)
    if amount <= 0:
        raise ValueError("Enter a positive weight to remove.")
    with _LOCK:
        data = _read()
        items = data["sessions"].get(session_id, [])
        existing = _find(items, name)
        remaining = existing["quantity_g"] - amount
        if math.isclose(remaining, 0, abs_tol=1e-6):
            items.remove(existing)
        elif remaining < 0:
            raise ValueError(f"Only {_grams(existing['quantity_g'])} of {existing['name']} is available.")
        elif remaining < 1:
            raise ValueError("At least 1 gram must remain. Remove the full amount to delete the item.")
        else:
            existing["quantity_g"] = _quantity(remaining)
        _save(data)
        return items


def delete(item: str, *, session_id: str) -> list[dict]:
    """Delete an entire inventory entry and save the remaining items.

    Args:
        item: Inventory item name, matched without regard to case.
        session_id: Data-session identifier used to select saved records.

    Returns:
        The updated session inventory.

    Raises:
        ValueError: If session or item data is invalid, saved inventory is
            malformed, or a weight rule would be violated.
        OSError: If the inventory file cannot be read or replaced.
    """
    session_id, name = _session(session_id), _name(item)
    with _LOCK:
        data = _read()
        items = data["sessions"].get(session_id, [])
        items.remove(_find(items, name))
        _save(data)
        return items


def modify(item: str, change: float, *, session_id: str) -> list[dict]:
    """Save a signed weight adjustment, deleting items that reach zero.

    Args:
        item: Inventory item name, matched without regard to case.
        change: Signed weight adjustment in grams; negative values subtract
            stock.
        session_id: Data-session identifier used to select saved records.

    Returns:
        The updated session inventory.

    Raises:
        ValueError: If session or item data is invalid, saved inventory is
            malformed, or a weight rule would be violated.
        OSError: If the inventory file cannot be read or replaced.
    """
    session_id, name, change = _session(session_id), _name(item), _number(change)
    if change == 0:
        raise ValueError("Enter a change other than 0.")
    with _LOCK:
        data = _read()
        items = data["sessions"].get(session_id, [])
        existing = _find(items, name)
        quantity = _number(existing["quantity_g"] + change)
        if quantity <= 0 or math.isclose(quantity, 0, abs_tol=1e-6):
            items.remove(existing)
        elif quantity < 1:
            raise ValueError("At least 1 gram must remain. Subtract the full weight or more to delete the item.")
        else:
            existing["quantity_g"] = _quantity(quantity)
        _save(data)
        return items


def consume_many(ingredients: list[dict], *, session_id: str) -> list[dict]:
    """Validate and consume recipe ingredients in one inventory save.

    Each ingredient is either used up completely or leaves at least 1 g.

    Args:
        ingredients: Recipe ingredients with name and positive quantity_g
            fields.
        session_id: Data-session identifier used to select saved records.

    Returns:
        The updated session inventory after all deductions succeed.

    Raises:
        ValueError: If session or item data is invalid, saved inventory is
            malformed, or a weight rule would be violated.
        OSError: If the inventory file cannot be read or replaced.
    """
    session_id = _session(session_id)
    if not isinstance(ingredients, list) or not ingredients:
        raise ValueError("A meal must contain ingredients.")

    required: dict[str, float] = {}
    for ingredient in ingredients:
        if not isinstance(ingredient, dict):
            raise ValueError("Invalid meal ingredient.")
        name = _name(ingredient.get("name"), check_length=False)
        amount = _number(ingredient.get("quantity_g"))
        if amount <= 0:
            raise ValueError("Ingredient quantities must be positive.")
        key = name.casefold()
        required[key] = required.get(key, 0) + amount

    with _LOCK:
        data = _read()
        items = data["sessions"].get(session_id, [])

        # Validate every ingredient before changing anything.
        plan = []
        for key, amount in required.items():
            existing = _lookup(items, key)
            if existing is None:
                raise ValueError(f"{key.title()} is not in your inventory.")
            remaining = existing["quantity_g"] - amount
            if remaining < -1e-6:
                raise ValueError(f"Not enough {existing['name']} in inventory.")
            if 1e-6 < remaining < 1:
                raise ValueError(
                    f"Using this recipe would leave less than 1 g of {existing['name']}. "
                    "Adjust the inventory amount or recipe."
                )
            plan.append((existing, remaining))

        for existing, remaining in plan:
            if remaining <= 1e-6:
                items.remove(existing)
            else:
                existing["quantity_g"] = _quantity(remaining)

        _save(data)
        return items
