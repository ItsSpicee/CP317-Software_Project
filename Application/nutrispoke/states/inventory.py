"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      inventory.py
Purpose:     Manual inventory state and stock adjustment events.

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

import reflex as rx

from ..backend import inventory as stock
from ..backend.user_history import data_session


CATEGORY_LABELS = {"meat": "Meat", "dairy": "Dairy", "produce": "Produce", "dry_goods": "Dry goods"}


CATEGORY_ICONS = {"meat": "beef", "dairy": "milk", "produce": "apple", "dry_goods": "package"}


class InventoryState(rx.State):
    rows: list[dict[str, str]] = []
    summary: str = "0 items"
    error: str = ""
    status: str = ""
    selected: str = ""
    category_filter: str = "all"

    @rx.var
    def visible_rows(self) -> list[dict[str, str]]:
        """Return inventory display rows matching the current category filter."""
        if self.category_filter == "all":
            return self.rows
        label = CATEGORY_LABELS[self.category_filter]
        return [row for row in self.rows if row["category"] == label]

    @rx.var
    def category_icon(self) -> str:
        """Return the icon name for the selected inventory category."""
        return CATEGORY_ICONS.get(self.category_filter, "package")

    @rx.var
    def visible_summary(self) -> str:
        """Summarize the count and gram weight of visible inventory items.

        Returns:
            The visible item count and total weight label.
        """
        if self.category_filter == "all":
            return self.summary
        count = len(self.visible_rows)
        total = sum(float(row["weight_g"]) for row in self.visible_rows)
        return f"{count} {'item' if count == 1 else 'items'} · {total:,.2f} g total"

    @rx.event
    def filter_category(self, category: str):
        """Select an inventory category and clear selection and status messages.

        Args:
            category: Inventory category filter, or all to show every item.
        """
        self.category_filter = category if category in CATEGORY_LABELS else "all"
        self.selected = ""
        self.error = ""
        self.status = ""

    def _session_id(self) -> str:
        """Resolve the persistent data identity for the current browser.

        Returns:
            The local user's persistent data-session identifier.
        """
        return data_session(self.rx_router_session.client_token or "")

    def _apply(self, items: list[dict]):
        """Update sorted inventory rows, total weight, and the selected item.

        Args:
            items: Inventory or grocery entries to process.
        """
        self.rows = [
            {"name": item["name"], "quantity": f"{item['quantity_g']:,.6f}".rstrip("0").rstrip(".") + " g",
             "weight_g": str(item["quantity_g"]),
             "category": CATEGORY_LABELS[item["grocery_type"]],
             "icon": CATEGORY_ICONS[item["grocery_type"]]}
            for item in sorted(items, key=lambda row: row["name"].casefold())
        ]
        count = len(items)
        total = sum(item["quantity_g"] for item in items)
        self.summary = f"{count} {'item' if count == 1 else 'items'} · {total:,.2f} g total"
        if not any(item["name"] == self.selected for item in items):
            self.selected = ""

    def _failure(self, exc: Exception):
        """Display an inventory validation or storage error and clear status.

        Args:
            exc: Exception raised by the backend operation.
        """
        self.status = ""
        self.error = str(exc) if isinstance(exc, ValueError) else "Could not save inventory. Try again."

    @rx.event
    def load_inventory(self):
        """Load saved inventory into display state and report read failures."""
        self.error = ""
        self.status = ""
        try:
            self._apply(stock.get_inventory(session_id=self._session_id()))
        except (ValueError, OSError) as exc:
            self.rows = []
            self.selected = ""
            self.summary = "Inventory unavailable"
            self._failure(exc)

    @rx.event
    def add_item(self, form_data: dict):
        """Validate and save a submitted stock addition, then refresh the display.

        Args:
            form_data: Submitted form fields; missing values use the handler
                defaults.
        """
        self.error = ""
        try:
            category = form_data.get("grocery_type", "")
            category = next((key for key, label in CATEGORY_LABELS.items() if label == category), category)
            self._apply(stock.add(form_data.get("item", ""), form_data.get("amount", ""),
                                  category, session_id=self._session_id()))
            self.status = "Item added to inventory."
        except (ValueError, OSError) as exc:
            self._failure(exc)

    @rx.event
    def select_item(self, name: str):
        """Select an inventory item for adjustment and clear status messages.

        Args:
            name: Name displayed or matched by this operation.
        """
        self.selected = name
        self.error = ""
        self.status = ""

    @rx.event
    def adjust_item(self, form_data: dict):
        """Save a signed adjustment to the selected item and refresh the display.

        Args:
            form_data: Submitted form fields; missing values use the handler
                defaults.
        """
        self.error = ""
        try:
            name = self.selected
            self._apply(stock.modify(self.selected, form_data.get("change", ""), session_id=self._session_id()))
            self.status = "Inventory weight updated." if self.selected else f"Removed {name} from inventory."
        except (ValueError, OSError) as exc:
            self._failure(exc)

    @rx.event
    def remove_entry(self, name: str):
        """Delete a saved inventory entry and update the displayed stock.

        Args:
            name: Name displayed or matched by this operation.
        """
        self.error = ""
        try:
            self._apply(stock.delete(name, session_id=self._session_id()))
            self.status = f"Removed {name} from inventory."
        except (ValueError, OSError) as exc:
            self._failure(exc)
