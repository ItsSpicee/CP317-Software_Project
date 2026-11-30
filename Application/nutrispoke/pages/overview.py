"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      overview.py
Purpose:     The main overview and its compact data summaries.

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

from ..components.forms import go
from ..components.layout import page, workspace_header
from ..components.nutrition import intake_pie_row
from ..states.intake import MacroIntakeState
from ..states.overview import OverviewState


def category_tiles(counts, label: str) -> rx.Component:
    """Build inventory-category counts with their labels and icons.

    Args:
        counts: Inventory counts keyed by grocery category.
        label: Visible label for the component or operation.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.ul(
        *[
            rx.el.li(
                rx.icon(icon, size=17),
                rx.el.span(name),
                rx.el.strong(counts[key]),
                class_name=f"ns-grocery-category ns-category-{key}",
            )
            for key, name, icon in (
                ("meat", "Meat", "beef"),
                ("dairy", "Dairy", "milk"),
                ("produce", "Produce", "carrot"),
                ("dry_goods", "Dry goods", "wheat"),
            )
        ],
        class_name="ns-grocery-categories",
        aria_label=label,
    )


def overview_meal_row(meal):
    """Build a compact completed-meal summary row.

    Args:
        meal: Meal record containing recipe and nutrition values.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.li(
        rx.match(
            meal["macro"],
            ("protein", rx.icon("beef", size=18, class_name="ns-p", title="Dominant macro: protein")),
            ("carbs", rx.icon("wheat", size=18, class_name="ns-c", title="Dominant macro: carbs")),
            ("fat", rx.icon("droplets", size=18, class_name="ns-f", title="Dominant macro: fat")),
            rx.icon("utensils", size=18, title="Nutrition unavailable"),
        ),
        rx.el.span(meal["name"]),
    )


def overview() -> rx.Component:
    """Build the overview of targets, intake, inventory, and meal history."""
    return page(
        workspace_header("Your day, connected", OverviewState.welcome, OverviewState.intent_line,
                         "layout-dashboard", go("Add food", "/inventory", "secondary"), go("Make a meal", "/meals", "primary")),
        rx.cond(
            OverviewState.has_chips,
            rx.el.ul(
                rx.foreach(
                    OverviewState.chips,
                    lambda chip: rx.el.li(chip, class_name="ns-overview-chip"),
                ),
                class_name="ns-overview-chips",
            ),
        ),
        rx.el.section(
            rx.el.div(rx.el.p("Today's nutrition", class_name="ns-kicker"),
                      go("View targets", "/targets", "ghost"), class_name="ns-panel-topline"),
            rx.el.p(MacroIntakeState.calorie_left, class_name="ns-overview-calories"),
            rx.el.p("From meals made today", class_name="ns-unit-label"),
            intake_pie_row(MacroIntakeState, "ns-intake-grid ns-home-charts-grid"),
            rx.el.p("Totals are for full recipes marked as made today; portions eaten are not tracked.", class_name="ns-hint"),
            go("View daily tracking", "/tracking", "secondary"),
            class_name="ns-overview-card ns-overview-hero ns-home-charts",
        ),
        rx.el.div(
            rx.el.section(
                rx.el.div(rx.icon("shopping-basket", size=23, aria_hidden="true"),
                          rx.el.h2("This week's groceries", class_name="ns-card-title"), class_name="ns-overview-card-heading"),
                rx.cond(
                    OverviewState.has_grocery,
                    rx.fragment(
                        rx.el.p(OverviewState.grocery_summary, class_name="ns-overview-copy"),
                        category_tiles(OverviewState.grocery_counts, "Items to buy by category"),
                    ),
                    rx.el.p("Build a grocery list around your targets and what you already have.", class_name="ns-overview-copy"),
                ),
                go("Open groceries", "/groceries", "secondary"),
                class_name="ns-overview-card ns-overview-shopping-card",
            ),
            rx.el.section(
                rx.el.div(rx.icon("chef-hat", size=23, aria_hidden="true"),
                          rx.el.h2("Meals made today", class_name="ns-card-title"), class_name="ns-overview-card-heading"),
                rx.cond(
                    OverviewState.has_meals,
                    rx.el.ul(
                        rx.foreach(
                            OverviewState.meal_rows,
                            overview_meal_row,
                        ),
                        class_name="ns-overview-meals",
                        tab_index=0,
                        aria_label="Meals made today, with dominant macro icons",
                    ),
                    rx.el.p("Generate a meal from your inventory.", class_name="ns-overview-copy"),
                ),
                go("Open meals", "/meals", "secondary"),
                class_name="ns-overview-card ns-overview-meal-card",
            ),
            rx.el.section(
                rx.el.div(rx.icon("package", size=23, aria_hidden="true"),
                          rx.el.h2("In the kitchen", class_name="ns-card-title"), class_name="ns-overview-card-heading"),
                rx.cond(
                    OverviewState.has_inventory,
                    rx.fragment(
                        rx.el.p(OverviewState.inventory_summary, class_name="ns-overview-copy"),
                        category_tiles(OverviewState.inventory_counts, "Inventory items by category"),
                    ),
                    rx.el.p("Add what you already have.", class_name="ns-overview-copy"),
                ),
                go("Open inventory", "/inventory", "secondary"),
                class_name="ns-overview-card ns-overview-kitchen-card",
            ),
            class_name="ns-overview-actions",
        ),
        rx.el.section(
            rx.el.span(rx.icon("chart-no-axes-combined", size=29, aria_hidden="true"), class_name="ns-overview-progress-icon"),
            rx.el.div(
                rx.el.p("The bigger picture", class_name="ns-kicker"),
                rx.el.h2("See how your days add up.", class_name="ns-card-title"),
                rx.el.p("Explore nutrition, dated targets, and weight over 7, 30, or 90 days.", class_name="ns-overview-copy"),
            ),
            go("View progress", "/progress", "secondary"),
            class_name="ns-overview-card ns-overview-progress ns-overview-progress-banner",
        ),
        current="overview", class_name="ns-workspace-page ns-dashboard-page",
    )
