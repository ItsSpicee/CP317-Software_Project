"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      groceries.py
Purpose:     Grocery-plan state, display models, and event handlers.

Description:
    Provides application state and event handling for the responsibilities
    described above.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
"""

from __future__ import annotations

from dataclasses import dataclass

import reflex as rx
from ..backend import storage

from ..backend import grocery_planner as planner
from ..backend import inventory as stock
from ..backend.grocery_planner import read_saved_suggestion as _read_suggestion
from ..backend.user_history import data_session
from .messages import MODEL_UNAVAILABLE_BODY, MODEL_UNAVAILABLE_TITLE, _is_model_unavailable


SORT_OPTIONS = [
    "Default order",
    "Name A-Z",
    "Name Z-A",
    "Calories low → high",
    "Calories high → low",
    "Quantity low → high",
    "Quantity high → low",
    "Protein high → low",
]


@dataclass
class GroceryItem:
    name: str = ""
    grocery_type: str = ""
    quantity_label: str = ""
    preparation: str = ""
    calories_label: str = ""
    protein_label: str = ""
    carbs_label: str = ""
    fat_label: str = ""
    fiber_label: str = ""
    quantity_g: float = 0.0
    calories: float = 0.0
    protein: float = 0.0
    order_index: int = 0


def _format_item(item: dict, order_index: int = 0) -> GroceryItem:
    """Convert a grocery entry into formatted display values.

    Args:
        item: Grocery or inventory entry to process.
        order_index: Original item position used to preserve ordering when
            sorting.

    Returns:
        A GroceryItem with numeric sort fields and formatted nutrient labels.
    """
    quantity_g = float(item["quantity_g"])
    calories = float(item["calories"])
    protein = float(item["protein"])
    carbs = float(item["carbs"])
    fat = float(item["fat"])
    fiber = float(item["fiber"])
    return GroceryItem(
        name=str(item["name"]),
        grocery_type=str(item["grocery_type"]),
        quantity_label=f"{quantity_g:,.0f} g",
        preparation=str(item["preparation"]),
        calories_label=f"{calories:,.0f} kcal",
        protein_label=f"{protein:.0f} g",
        carbs_label=f"{carbs:.0f} g",
        fat_label=f"{fat:.0f} g",
        fiber_label=f"{fiber:.0f} g",
        quantity_g=quantity_g,
        calories=calories,
        protein=protein,
        order_index=order_index,
    )


def _sorted_items(items: list[GroceryItem], sort_by: str) -> list[GroceryItem]:
    """Sort a copy of grocery items using the selected display order.

    Args:
        items: Inventory or grocery entries to process.
        sort_by: Display sort choice from SORT_OPTIONS.

    Returns:
        Sorted items, using their original order to break ties.
    """
    rows = list(items)
    if sort_by == "Name A-Z":
        return sorted(rows, key=lambda row: (row.name.lower(), row.order_index))
    if sort_by == "Name Z-A":
        return sorted(
            rows, key=lambda row: (row.name.lower(), row.order_index), reverse=True
        )
    if sort_by == "Calories low → high":
        return sorted(rows, key=lambda row: (row.calories, row.order_index))
    if sort_by == "Calories high → low":
        return sorted(rows, key=lambda row: (-row.calories, row.order_index))
    if sort_by == "Quantity low → high":
        return sorted(rows, key=lambda row: (row.quantity_g, row.order_index))
    if sort_by == "Quantity high → low":
        return sorted(rows, key=lambda row: (-row.quantity_g, row.order_index))
    if sort_by == "Protein high → low":
        return sorted(rows, key=lambda row: (-row.protein, row.order_index))
    return sorted(rows, key=lambda row: row.order_index)


def _count(number: int, singular: str, plural: str) -> str:
    """Format an item count with the correct singular or plural label.

    Args:
        number: Count used to select the singular or plural label.
        singular: Noun used when the count equals one.
        plural: Noun used for all other counts.

    Returns:
        The number followed by the appropriate noun.
    """
    return f"{number} {singular if number == 1 else plural}"


def _friendly_error(exc: Exception) -> tuple[str, str]:
    """Translate a grocery-planner exception into a displayable error.

    Args:
        exc: Exception raised by the backend operation.

    Returns:
        A kind/message pair; kind is unavailable or error.
    """
    message = str(exc).strip() or "Something went wrong while planning groceries."
    if _is_model_unavailable(message):
        return "unavailable", MODEL_UNAVAILABLE_BODY
    if "GEMINI_API_KEY" in message or "GEMINI_MODEL" in message:
        return "error", message
    if "positive daily calorie" in message.lower():
        return "error", "Set a positive calorie target on Preferences before planning groceries."
    if "user_data.json" in message or "user_personalization_data.json" in message:
        return "error", "Complete Profile and Preferences before planning groceries."
    if any(field in message for field in ("allergies", "diet_types", "religious_restrictions")):
        return (
            "error",
            "Saved dietary restrictions look invalid. Re-save Preferences, then try again.",
        )
    if "Provide nonempty feedback" in message:
        return "error", "Enter feedback describing what to change."
    if "weekly_suggestion.json" in message:
        return "error", "Generate a grocery plan first, then revise it."
    if "at least one grocery or inventory item" in message:
        return "error", "The model returned an empty plan. Try again."
    if "Gemini" in message:
        return "error", "The grocery model returned an incomplete response. Try again."
    if "timeout" in message.lower() or "timed out" in message.lower():
        return "error", "The grocery request took longer than 2 minutes. Try again."
    return "error", message


class GroceryState(rx.State):
    has_plan: bool = False
    busy: bool = False
    purchased: bool = False
    error: str = ""
    error_kind: str = ""
    status: str = ""
    notes: str = ""
    feedback: str = ""
    sort_by: str = "Default order"
    selected_types: list[str] = []
    _items: list[GroceryItem] = []
    display_items: list[GroceryItem] = []
    had_inventory: bool = False
    nothing_to_buy: bool = False
    inventory_stale: bool = False
    inventory_count: int = 0
    calories_total: str = "0"
    calories_additions: str = "0"
    calories_existing: str = "0"
    protein_total: str = "0 g"
    protein_day: str = "0 g"
    carbs_total: str = "0 g"
    carbs_day: str = "0 g"
    fat_total: str = "0 g"
    fat_day: str = "0 g"
    fiber_total: str = "0 g"
    fiber_day: str = "0 g"
    item_count: str = "0 to buy"

    @rx.var
    def inventory_hint(self) -> str:
        """Describe how the current inventory affects grocery planning.

        Returns:
            The explanatory inventory message for the planner.
        """
        if self.inventory_count == 0:
            return "Your inventory is empty, so the list will cover the whole week."
        return (
            f"The list will count the {_count(self.inventory_count, 'item', 'items')} "
            "in your inventory and only suggest what you still need."
        )

    def _refresh_display(self) -> None:
        """Update the displayed grocery rows from current filters and sort."""
        def keep(item: GroceryItem) -> bool:
            """Check whether a grocery item passes the selected category filters.

            Args:
                item: Grocery or inventory entry to process.

            Returns:
                True if no category is selected or the item matches a selected
                category.
            """
            return not self.selected_types or item.grocery_type in self.selected_types

        self.display_items = _sorted_items([i for i in self._items if keep(i)], self.sort_by)

    def _apply_suggestion(self, suggestion: dict) -> None:
        """Populate grocery rows, nutrient totals, and flags from a saved plan.

        Args:
            suggestion: Grocery plan containing purchase items, inventory use, and
                notes.
        """
        to_buy = suggestion["items"]
        used = suggestion.get("inventory_used", [])
        self._items = [_format_item(item, order_index=index) for index, item in enumerate(to_buy)]
        self._refresh_display()
        # Use the plan's starting stock, not today's inventory (which may
        # already include purchases). Older plans may not have a snapshot.
        self.had_inventory = bool(suggestion.get("inventory_snapshot", used))
        self.nothing_to_buy = not to_buy
        self.notes = str(suggestion.get("notes", "")).strip()

        totals = suggestion["estimated_weekly_totals"]
        weekly = float(totals["calories"])
        self.calories_total = f"{weekly:,.0f}"
        self.calories_additions = f'{sum(float(item["calories"]) for item in to_buy):,.0f}'
        self.calories_existing = f'{sum(float(item["calories"]) for item in used):,.0f}'
        for name in ("protein", "carbs", "fat", "fiber"):
            grams = float(totals[name])
            setattr(self, f"{name}_total", f"{grams:.0f} g")
            setattr(self, f"{name}_day", f"{grams / 7:.0f} g")

        self.item_count = _count(len(to_buy), "item", "items") + " to buy"
        self.has_plan = True

    def _clear_plan(self) -> None:
        """Clear plan display values and reset the grocery filters."""
        self.has_plan = False
        self.purchased = False
        self.inventory_stale = False
        self.notes = ""
        self._items = []
        self.display_items = []
        self.had_inventory = False
        self.nothing_to_buy = False
        self.sort_by = "Default order"
        self.selected_types = []
        self.calories_total = "0"
        self.calories_additions = "0"
        self.calories_existing = "0"
        for name in ("protein", "carbs", "fat", "fiber"):
            setattr(self, f"{name}_total", "0 g")
            setattr(self, f"{name}_day", "0 g")
        self.item_count = "0 to buy"

    def _session_id(self) -> str:
        """Resolve the persistent data identity for the current browser.

        Returns:
            The local user's persistent data-session identifier.
        """
        return data_session(self.rx_router_session.client_token or "")

    def _sync_inventory(self, session_id: str, suggestion: dict | None = None) -> None:
        """Update the inventory count and flag plans based on older stock.

        Args:
            session_id: Data-session identifier used to select saved records.
            suggestion: Plan to compare against current inventory, or None to
                update only the count.
        """
        try:
            rows = stock.get_inventory(session_id=session_id) if session_id else []
        except ValueError as exc:
            self.inventory_count = 0
            self.inventory_stale = False
            self._set_error("error", str(exc))
            return
        self.inventory_count = len(rows)
        self.inventory_stale = (
            suggestion is not None
            and not self.purchased
            and not planner.plan_matches_inventory(suggestion, rows)
        )

    def _clear_error(self) -> None:
        """Clear the displayed grocery error and its category."""
        self.error = ""
        self.error_kind = ""

    def _set_error(self, kind: str, message: str) -> None:
        """Set the displayed grocery error category and message.

        Args:
            kind: Visual button variant or error category.
            message: Error text to inspect or display.
        """
        self.error_kind = kind
        self.error = message

    def _ready_status(self, suggestion: dict, prefix: str) -> str:
        """Append inventory context to a grocery-plan status message.

        Args:
            suggestion: Grocery plan containing purchase items, inventory use, and
                notes.
            prefix: Introductory text displayed before the amount or status.

        Returns:
            The status text describing remaining purchases or inventory use.
        """
        used = len(suggestion.get("inventory_used", []))
        if not suggestion["items"]:
            return f"{prefix} Your inventory covers the week, so there is nothing to buy."
        if used:
            return f"{prefix} It counts {_count(used, 'item', 'items')} from your inventory."
        return prefix

    @rx.event
    @storage.operation
    async def load_plan(self):
        """Load the saved grocery plan and refresh purchase and inventory flags."""
        self._clear_error()
        self.status = ""
        session_id = self._session_id()
        suggestion = await storage.run_in_thread(lambda: _read_suggestion(planner.suggestion_path(session_id)))
        if suggestion is None:
            self._clear_plan()
            self._sync_inventory(session_id)
            return
        self._apply_suggestion(suggestion)
        self.purchased = await storage.run_in_thread(lambda: planner.is_purchased(suggestion, session_id))
        self._sync_inventory(session_id, suggestion)

    @rx.event
    def set_feedback(self, value: str):
        """Store the user's revision feedback in the form state.

        Args:
            value: User-entered feedback for revising the grocery plan.
        """
        self.feedback = value

    @rx.event
    def set_sort(self, value: str):
        """Update the selected sort order and refresh the visible grocery list.

        Args:
            value: Requested sort label; unsupported choices restore the default
                order.
        """
        self.sort_by = value if value in SORT_OPTIONS else "Default order"
        self._refresh_display()

    @rx.event
    def toggle_type(self, grocery_type: str):
        """Toggle a supported grocery category and refresh visible rows.

        Args:
            grocery_type: Category identifier: meat, dairy, produce, or dry_goods.
        """
        if grocery_type not in planner.GROCERY_TYPES:
            return
        if grocery_type in self.selected_types:
            self.selected_types = [value for value in self.selected_types if value != grocery_type]
        else:
            self.selected_types = [*self.selected_types, grocery_type]
        self._refresh_display()

    @rx.event
    def reset_types(self):
        """Clear category filters and display all grocery rows."""
        self.selected_types = []
        self._refresh_display()

    @rx.event(background=True)
    @storage.operation
    async def generate_plan(self):
        """Generate and save a grocery plan while updating busy and error state.

        Yields:
            None to publish the busy state before background work continues.
        """
        async with self:
            if self.busy:
                return
            session_id = self._session_id()
            self.busy = True
            self._clear_error()
            self.status = "Checking your inventory and building this week’s list. This can take up to 2 minutes."
        yield

        try:
            suggestion = await storage.run_in_thread(
                lambda: planner.generate_weekly_plan(session_id)
            )
        except Exception as exc:
            kind, message = _friendly_error(exc)
            async with self:
                self.busy = False
                self.status = ""
                self._set_error(kind, message)
            return

        async with self:
            self._apply_suggestion(suggestion)
            self.purchased = False
            self._sync_inventory(session_id, suggestion)
            self.feedback = ""
            self.busy = False
            self.status = self._ready_status(suggestion, "New weekly grocery plan ready.")

    @rx.event(background=True)
    @storage.operation
    async def revise_plan(self):
        """Revise the saved plan from feedback and update the displayed results.

        Yields:
            None to publish the busy state before background work continues.
        """
        async with self:
            if self.busy:
                return
            feedback = self.feedback.strip()
            if not feedback:
                self._set_error("error", "Enter feedback describing what to change.")
                return
            if not self.has_plan:
                self._set_error("error", "Generate a grocery plan first, then revise it.")
                return
            session_id = self._session_id()
            self.busy = True
            self._clear_error()
            self.status = "Revising the list from your feedback…"
        yield

        try:
            suggestion = await storage.run_in_thread(
                lambda: planner.revise_weekly_plan(feedback, session_id)
            )
        except Exception as exc:
            kind, message = _friendly_error(exc)
            async with self:
                self.busy = False
                self.status = ""
                self._set_error(kind, message)
            return

        async with self:
            self._apply_suggestion(suggestion)
            self.purchased = False
            self._sync_inventory(session_id, suggestion)
            self.feedback = ""
            self.busy = False
            self.status = self._ready_status(suggestion, "Plan revised.")

    @rx.event
    def record_purchase(self):
        """Save the current purchase, add stock, and update planner status."""
        if self.busy or self.purchased:
            return
        self._clear_error()
        self.status = ""
        session_id = self._session_id()
        suggestion = _read_suggestion(planner.suggestion_path(session_id))
        if suggestion is None:
            self._set_error("error", "Generate a grocery plan first, then record a purchase.")
            return
        try:
            rows = planner.record_purchase(suggestion, session_id)
        except Exception as exc:
            kind, message = _friendly_error(exc)
            self._set_error(kind, message)
            return
        self.purchased = True
        self.inventory_stale = False
        self.inventory_count = len(rows)
        added = _count(len(suggestion["items"]), "item", "items")
        self.status = f"Added {added} to your inventory. You can use them on the Meals page."
