"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      groceries.py
Purpose:     Weekly grocery planner page and its local UI sections.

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

from __future__ import annotations

import reflex as rx

from ..components.forms import actions, field, go, press
from ..components.layout import page, workspace_header
from ..components.nutrition import nut_chip
from ..states.groceries import GroceryState, GroceryItem, SORT_OPTIONS
from ..states.messages import MODEL_UNAVAILABLE_TITLE, MODEL_UNAVAILABLE_BODY


def type_filter(label: str, grocery_type: str) -> rx.Component:
    """Build a grocery-category filter button.

    Args:
        label: Visible label for the component or operation.
        grocery_type: Category identifier: meat, dairy, produce, or dry_goods.

    Returns:
        The assembled Reflex interface component.
    """
    selected = GroceryState.selected_types.contains(grocery_type)
    return rx.el.button(
        label,
        type="button",
        on_click=GroceryState.toggle_type(grocery_type),
        aria_pressed=selected,
        class_name=rx.cond(selected, "ns-filter-button is-active", "ns-filter-button"),
    )


def _row(item: GroceryItem, icon: str) -> rx.Component:
    """Build a grocery row with quantity, preparation, and nutrient labels.

    Args:
        item: Grocery or inventory entry to process.
        icon: Lucide icon name displayed by the component.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.li(
        rx.el.div(
            rx.el.div(
                rx.icon(icon, size=16, class_name="ns-grocery-icon"),
                rx.el.span(item.name, class_name="ns-grocery-name"),
                class_name="ns-grocery-title",
            ),
            rx.el.span(item.quantity_label, class_name="ns-grocery-qty"),
            class_name="ns-grocery-head",
        ),
        rx.el.p(item.preparation, class_name="ns-grocery-prep"),
        rx.el.div(
            rx.el.span(item.calories_label, class_name="ns-nut-chip ns-nut-kcal"),
            nut_chip("ns-p", "P", item.protein_label),
            nut_chip("ns-c", "C", item.carbs_label),
            nut_chip("ns-f", "F", item.fat_label),
            nut_chip("ns-fiber", "Fiber", item.fiber_label),
            class_name="ns-grocery-nuts",
        ),
        class_name="ns-grocery-item",
    )


def grocery_row(item: GroceryItem) -> rx.Component:
    """Build a grocery row with a shopping-basket icon.

    Args:
        item: Grocery or inventory entry to process.

    Returns:
        The assembled Reflex interface component.
    """
    return _row(item, "shopping-basket")


def section_head(icon: str, title: str) -> rx.Component:
    """Build a grocery section heading with an icon.

    Args:
        icon: Lucide icon name displayed by the component.
        title: Heading displayed by the component.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.div(
        rx.icon(icon, size=15, class_name="ns-section-icon"),
        rx.el.h2(title, class_name="ns-section-title"),
        class_name="ns-section-head",
    )


def calorie_stat(icon: str, value, label: str) -> rx.Component:
    """Build a calorie total with its icon and explanatory label.

    Args:
        icon: Lucide icon name displayed by the component.
        value: Value to validate, format, or assign.
        label: Visible label for the component or operation.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.div(
        rx.el.div(
            rx.icon(icon, size=18, class_name="ns-calorie-icon"),
            rx.el.span(label, class_name="ns-calorie-label"),
            class_name="ns-calorie-head",
        ),
        rx.el.p(value, class_name="ns-calorie"),
        rx.el.p("kcal estimated", class_name="ns-unit-label"),
        class_name="ns-calorie-stat",
    )


def total_cell(label: str, value, day_value, icon: str, swatch: str) -> rx.Component:
    """Build weekly and daily nutrient totals with a color swatch.

    Args:
        label: Visible label for the component or operation.
        value: Value to validate, format, or assign.
        day_value: Formatted daily amount corresponding to the weekly total.
        icon: Lucide icon name displayed by the component.
        swatch: CSS class identifying the nutrient color.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.div(
        rx.el.div(
            rx.el.span(class_name=f"ns-swatch {swatch}"),
            rx.icon(icon, size=15, class_name=f"ns-total-icon {swatch}"),
            rx.el.span(label, class_name="ns-total-label"),
            class_name="ns-total-head",
        ),
        rx.el.span(value, class_name=f"ns-total-value {swatch}"),
        rx.el.span(day_value, " / day", class_name="ns-total-day"),
        class_name=f"ns-total {swatch}-tone",
    )


def loader() -> rx.Component:
    """Build the grocery-planning loading indicator."""
    return rx.cond(
        GroceryState.busy,
        rx.el.div(
            rx.el.span(class_name="ns-spinner", aria_hidden="true"),
            rx.el.span("Working…", class_name="ns-spinner-label"),
            class_name="ns-loader",
            role="status",
            aria_live="polite",
        ),
    )


def error_banner() -> rx.Component:
    """Build a grocery error banner from the current error state."""
    return rx.cond(
        GroceryState.error != "",
        rx.cond(
            GroceryState.error_kind == "unavailable",
            rx.el.div(
                rx.el.div(
                    rx.icon("cloud-off", size=22, class_name="ns-notice-icon"),
                    rx.el.div(
                        rx.el.p(MODEL_UNAVAILABLE_TITLE, class_name="ns-notice-title"),
                        rx.el.p(GroceryState.error, class_name="ns-notice-body"),
                        class_name="ns-notice-copy",
                    ),
                    class_name="ns-notice-row",
                ),
                class_name="ns-notice ns-notice-unavailable",
                role="alert",
            ),
            rx.el.p(GroceryState.error, class_name="ns-error", role="alert"),
        ),
    )


def stale_notice() -> rx.Component:
    """Build a notice that inventory has changed since plan generation."""
    return rx.cond(
        GroceryState.inventory_stale,
        rx.el.div(
            rx.el.div(
                rx.icon("refresh-cw", size=22, class_name="ns-notice-icon"),
                rx.el.div(
                    rx.el.p("Your inventory changed", class_name="ns-notice-title"),
                    rx.el.p(
                        "This list was planned around different stock. "
                        "Reload to plan around what you have now.",
                        class_name="ns-notice-body",
                    ),
                    class_name="ns-notice-copy",
                ),
                class_name="ns-notice-row",
            ),
            class_name="ns-notice",
            role="status",
        ),
    )


def plan_view() -> rx.Component:
    """Build the saved grocery plan, totals, filters, and purchase actions."""
    return rx.el.div(
        stale_notice(),
        rx.el.div(
            rx.cond(
                GroceryState.had_inventory,
                rx.el.div(
                    calorie_stat("shopping-basket", GroceryState.calories_additions, "New additions · week"),
                    calorie_stat("package", GroceryState.calories_existing, "Existing inventory · week"),
                    calorie_stat("calendar-days", GroceryState.calories_total, "Combined · week"),
                    class_name="ns-calorie-grid",
                ),
                calorie_stat("calendar-days", GroceryState.calories_total, "Weekly total"),
            ),
            rx.el.div(
                rx.icon("package", size=16, class_name="ns-meta-icon"),
                rx.el.span(GroceryState.item_count),
                class_name="ns-meta ns-meta-row",
            ),
            rx.cond(
                GroceryState.purchased,
                rx.el.p(rx.icon("check", size=14), "Added to inventory", class_name="ns-badge"),
            ),
            class_name="ns-grocery-summary",
        ),
        rx.el.div(
            total_cell("Protein", GroceryState.protein_total, GroceryState.protein_day, "beef", "ns-p"),
            total_cell("Carbs", GroceryState.carbs_total, GroceryState.carbs_day, "wheat", "ns-c"),
            total_cell("Fat", GroceryState.fat_total, GroceryState.fat_day, "droplets", "ns-f"),
            total_cell("Fiber", GroceryState.fiber_total, GroceryState.fiber_day, "leaf", "ns-fiber"),
            class_name="ns-totals",
        ),
        rx.el.p(
            rx.cond(
                GroceryState.had_inventory,
                "Existing inventory totals count the amounts included in this plan. Macros combine existing inventory and new additions.",
                "Nutrition totals cover the groceries listed below.",
            ),
            class_name="ns-hint",
        ),
        rx.el.div(
            rx.el.div(
                section_head("shopping-basket", "To buy"),
                rx.el.div(
                    type_filter("Meat", "meat"),
                    type_filter("Dairy", "dairy"),
                    type_filter("Produce", "produce"),
                    type_filter("Pantry", "dry_goods"),
                    rx.el.button(
                        "Reset",
                        type="button",
                        on_click=GroceryState.reset_types,
                        disabled=GroceryState.selected_types.length() == 0,
                        class_name="ns-filter-reset",
                        aria_label="Show all grocery types",
                    ),
                    role="group",
                    aria_label="Filter grocery list by type",
                    class_name="ns-filter-group",
                ),
                rx.el.div(
                    rx.el.label("Sort", html_for="grocery-sort", class_name="ns-sort-label"),
                    rx.select(
                        SORT_OPTIONS,
                        name="grocery_sort",
                        id="grocery-sort",
                        value=GroceryState.sort_by,
                        on_change=GroceryState.set_sort,
                        size="2",
                        variant="surface",
                        color_scheme="jade",
                        width="11rem",
                        class_name="ns-sort-select",
                        aria_label="Sort grocery list",
                    ),
                    class_name="ns-sort-control",
                ),
                class_name="ns-list-toolbar",
            ),
            rx.cond(
                GroceryState.nothing_to_buy,
                rx.el.p(
                    "Your inventory covers this plan. Nothing to buy this week.",
                    class_name="ns-overview-copy",
                ),
                rx.fragment(
                    rx.el.ul(
                        rx.foreach(GroceryState.display_items, grocery_row),
                        class_name="ns-grocery-list",
                    ),
                    rx.cond(
                        GroceryState.display_items.length() == 0,
                        rx.el.p("No items to buy match the selected types.", class_name="ns-grocery-prep"),
                    ),
                ),
            ),
            class_name="ns-list-block",
        ),
        rx.cond(
            GroceryState.notes != "",
            rx.el.div(rx.el.p(GroceryState.notes), class_name="ns-callout"),
        ),
        field(
            "Revise with feedback",
            rx.text_area(
                placeholder="Example: Replace bananas and add more leafy greens.",
                value=GroceryState.feedback,
                on_change=GroceryState.set_feedback,
                disabled=GroceryState.busy,
                rows="3",
                width="100%",
                class_name="ns-textarea",
                aria_label="Feedback for revising the grocery plan",
            ),
            "The current list is revised and saved when this succeeds.",
        ),
        loader(),
        rx.el.p("Record purchase adds the To buy list to your inventory.", class_name="ns-hint"),
        actions(
            [
                go("Overview", "/overview"),
                press(
                    rx.cond(GroceryState.purchased, "In inventory", "Record purchase"),
                    "secondary",
                    type="button",
                    on_click=GroceryState.record_purchase,
                    disabled=GroceryState.busy | GroceryState.purchased | GroceryState.nothing_to_buy,
                ),
            ],
            [
                press(
                    "Revise plan",
                    "secondary",
                    type="button",
                    on_click=GroceryState.revise_plan,
                    disabled=GroceryState.busy,
                ),
                press(
                    "Reload",
                    "primary",
                    type="button",
                    on_click=GroceryState.generate_plan,
                    disabled=GroceryState.busy,
                ),
            ],
        ),
        class_name="ns-stack ns-grocery-body",
    )


def empty_view() -> rx.Component:
    """Build the grocery planner's initial state and generation action."""
    return rx.el.section(
        rx.el.div(
            rx.el.span(rx.icon("shopping-basket", size=34, aria_hidden="true"), class_name="ns-grocery-empty-symbol"),
            rx.el.p("Your next shopping list starts here", class_name="ns-kicker"),
            rx.el.h2("Plan the week. Use what you have."),
            rx.el.p("Get a grocery list shaped by your nutrition targets and food preferences, with existing inventory taken into account."),
            rx.el.div(
                rx.el.span(rx.icon("target", size=16, aria_hidden="true"), "Your targets"),
                rx.el.span(rx.icon("package", size=16, aria_hidden="true"), "Your inventory"),
                rx.el.span(rx.icon("calendar-days", size=16, aria_hidden="true"), "Seven days"),
                class_name="ns-grocery-empty-features",
            ),
            rx.el.p(GroceryState.inventory_hint, class_name="ns-hint"),
            class_name="ns-grocery-empty-copy",
        ),
        loader(),
        actions([go("Add food first", "/inventory", "secondary")],
                [press("Generate weekly plan", type="button", on_click=GroceryState.generate_plan, disabled=GroceryState.busy)]),
        rx.el.p("Nutrition values are estimates. Review the list before recording a purchase.", class_name="ns-hint"),
        class_name="ns-grocery-empty ns-grocery-body",
    )


def grocery() -> rx.Component:
    """Build the grocery planner page."""
    return page(
        workspace_header(
            "A week worth planning", "Groceries",
            "Build a seven-day list around your targets, preferences, and the food already in your kitchen.",
            "shopping-basket", go("View inventory", "/inventory", "secondary"),
            press("New weekly plan", type="button", on_click=GroceryState.generate_plan, disabled=GroceryState.busy),
        ),
        error_banner(),
        rx.cond(GroceryState.status != "", rx.el.p(GroceryState.status, class_name="ns-status", role="status")),
        rx.cond(GroceryState.has_plan, plan_view(), empty_view()),
        current="groceries", class_name="ns-workspace-page ns-groceries-page",
    )
