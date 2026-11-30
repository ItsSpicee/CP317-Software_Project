"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      inventory.py
Purpose:     Inventory workspace with a compact stock ledger and inline
             adjustments.

Description:
    Defines the page layout and assembles shared components with application
    state.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
"""

import reflex as rx

from ..components.forms import entry, field, go, menu, press
from ..components.layout import page, workspace_header
from ..states.inventory import InventoryState, CATEGORY_LABELS


def inventory_row(item) -> rx.Component:
    """Build an inventory row with adjustment and removal actions.

    Args:
        item: Grocery or inventory entry to process.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.li(
        rx.el.div(
            rx.el.span(rx.icon(item["icon"], size=21, aria_hidden="true"), class_name="ns-stock-icon"),
            rx.el.div(rx.el.h3(item["name"], class_name="ns-grocery-name"), rx.el.p(item["category"], class_name="ns-hint")),
            class_name="ns-inventory-item-name",
        ),
        rx.el.div(
            rx.el.span(item["quantity"], class_name="ns-grocery-qty"),
            rx.el.div(
                press("Adjust", "secondary", type="button", on_click=InventoryState.select_item(item["name"])),
                press("Remove", "ghost", type="button", on_click=InventoryState.remove_entry(item["name"]), aria_label="Remove " + item["name"] + " from inventory"),
                class_name="ns-inventory-row-buttons",
            ), class_name="ns-inventory-item-actions",
        ), class_name="ns-inventory-row",
    )


def _adjustment() -> rx.Component:
    """Build the signed gram-adjustment form for the selected item."""
    return rx.cond(
        InventoryState.selected != "",
        rx.el.section(
            rx.el.div(
                rx.icon("scale", size=20, aria_hidden="true"),
                rx.el.h3("Adjust " + InventoryState.selected),
                press("Cancel", "ghost", type="button", on_click=InventoryState.select_item("")),
                class_name="ns-stock-adjust-heading",
            ),
            rx.form(
                field("Change in weight (g)", entry(name="change", id="inventory-change", type="number", step="any",
                    placeholder="e.g. +100 or -50", required=True, auto_focus=True, key=InventoryState.selected),
                    "Add or subtract grams. Subtract the full weight or more to remove the item.", for_id="inventory-change"),
                press("Apply change", type="submit"),
                on_submit=InventoryState.adjust_item, class_name="ns-stock-adjust-form",
            ), class_name="ns-inventory-adjust",
        ),
    )


def inventory_page() -> rx.Component:
    """Build the inventory page with stock filters and editing forms."""
    return page(
        workspace_header(
            "Your kitchen, accounted for", "Inventory",
            "Keep what you have in view. Your grocery plans and meals start here.", "package",
            press("Refresh stock", "secondary", type="button", on_click=InventoryState.load_inventory),
            go("Plan a meal", "/meals", "primary"),
        ),
        rx.cond(InventoryState.error != "", rx.el.p(InventoryState.error, role="alert", class_name="ns-error")),
        rx.cond(InventoryState.status != "", rx.el.p(InventoryState.status, role="status", class_name="ns-status")),
        rx.el.div(
            rx.el.section(
                rx.el.div(rx.icon("package-plus", size=21, aria_hidden="true"), rx.el.h2("Add to your kitchen", class_name="ns-card-title"), class_name="ns-inventory-heading"),
                rx.el.p("A food, its weight, and a place on the shelf.", class_name="ns-stock-add-intro"),
                rx.form(
                    field("Food name", entry(name="item", id="inventory-name", placeholder="e.g. Brown rice", required=True), for_id="inventory-name"),
                    field("Weight (g)", entry(name="amount", id="inventory-amount", type="number", min=1, step="any", input_mode="decimal", placeholder="500", required=True), for_id="inventory-amount"),
                    field("Category", menu(list(CATEGORY_LABELS.values()), name="grocery_type", default_value="Produce")),
                    press("Add to inventory", type="submit"),
                    on_submit=InventoryState.add_item, class_name="ns-stack",
                ),
                rx.el.div(rx.icon("refresh-cw", size=16, aria_hidden="true"),
                          rx.el.p("Recorded purchases add stock. Meals marked as made use it."), class_name="ns-stock-flow-note"),
                class_name="ns-overview-card ns-stock-add-card",
            ),
            rx.el.section(
                rx.el.div(
                    rx.el.div(rx.el.p("On the shelves", class_name="ns-kicker"), rx.el.h2("On hand", class_name="ns-card-title")),
                    rx.icon(InventoryState.category_icon, size=24, aria_hidden="true"),
                    class_name="ns-stock-ledger-heading",
                ),
                rx.el.p(InventoryState.visible_summary, class_name="ns-meta ns-inventory-summary"),
                rx.el.div(*[
                    rx.el.button(label, type="button", aria_pressed=InventoryState.category_filter == key,
                        on_click=InventoryState.filter_category(key),
                        class_name=rx.cond(InventoryState.category_filter == key, "ns-filter-button is-active", "ns-filter-button"))
                    for key, label in [("all", "All"), *CATEGORY_LABELS.items()]
                ], class_name="ns-filter-group ns-inventory-filters", role="group", aria_label="Filter inventory by grocery type"),
                _adjustment(),
                rx.cond(InventoryState.visible_rows.length() > 0,
                    rx.el.ul(rx.foreach(InventoryState.visible_rows, inventory_row), class_name="ns-inventory-list"),
                    rx.el.div(
                        rx.icon("package-open", size=38, aria_hidden="true"),
                        rx.el.h3(rx.cond(InventoryState.rows.length() > 0, "Nothing on this shelf yet.", "A fresh start for your kitchen.")),
                        rx.el.p(rx.cond(InventoryState.rows.length() > 0, "Choose another category or add an item.", "Add a few foods you already have, then plan a meal around them."), class_name="ns-hint"),
                        class_name="ns-inventory-empty",
                    ),
                ), class_name="ns-overview-card ns-stock-ledger",
            ), class_name="ns-inventory-grid",
        ), current="inventory", class_name="ns-workspace-page ns-stock-page",
    )
