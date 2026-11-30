"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      meals.py
Purpose:     A recipe workspace for meals made from the food already on hand.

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

from ..backend import meal_planner as planner
from ..components.forms import field, go, press
from ..components.layout import page, workspace_header
from ..components.nutrition import nut_chip
from ..states.meals import MealState


def meal_card(meal):
    """Build a suggested meal card with ingredients and completion actions.

    Args:
        meal: Meal record containing recipe and nutrition values.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.article(
        rx.el.div(
            rx.el.span(rx.icon("utensils", size=16, aria_hidden="true"), "From your kitchen", class_name="ns-recipe-eyebrow"),
            rx.cond(meal["made"] == "True", rx.el.span(rx.icon("check", size=14, aria_hidden="true"), "Recorded as made", class_name="ns-recipe-made-badge")),
            class_name="ns-recipe-topline",
        ),
        rx.el.h2(meal["name"], class_name="ns-recipe-title"),
        rx.el.p(meal["summary"], class_name="ns-meal-summary"),
        rx.el.p(meal["description"], class_name="ns-recipe-description"),
        rx.el.div(
            rx.el.span(meal["calories"], class_name="ns-nut-chip ns-nut-kcal"),
            nut_chip("ns-p", "P", meal["protein"]), nut_chip("ns-c", "C", meal["carbs"]),
            nut_chip("ns-f", "F", meal["fat"]), nut_chip("ns-fiber", "Fiber", meal["fiber"]),
            class_name="ns-grocery-nuts",
        ),
        rx.el.p("Estimated nutrition for the full recipe", class_name="ns-hint"),
        rx.el.div(
            rx.el.section(
                rx.el.div(rx.icon("shopping-basket", size=17, aria_hidden="true"), rx.el.h3("Ingredients"), class_name="ns-recipe-section-heading"),
                rx.el.p(meal["ingredients"], style={"whiteSpace": "pre-line"}), class_name="ns-recipe-ingredients",
            ),
            rx.el.section(
                rx.el.div(rx.icon("notebook-pen", size=17, aria_hidden="true"), rx.el.h3("Let's make it"), class_name="ns-recipe-section-heading"),
                rx.el.p(meal["instructions"], style={"whiteSpace": "pre-line"}), class_name="ns-recipe-method",
            ), class_name="ns-meal-details",
        ),
        rx.el.div(
            rx.el.p("Marking a meal as made deducts its ingredients from inventory and adds its nutrition to that day's totals."),
            rx.cond(meal["made"] == "True",
                press("Undo made", "secondary", on_click=MealState.unmark_meal_made(meal["meal_id"]), disabled=MealState.busy),
                press("Mark as made", on_click=MealState.mark_meal_made(meal["meal_id"]), disabled=MealState.busy)),
            class_name="ns-recipe-actions",
        ), class_name="ns-recipe-card",
    )


def history_row(meal):
    """Build a completed-meal row with an undo action.

    Args:
        meal: Meal record containing recipe and nutrition values.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.li(
        rx.el.span(rx.icon("circle-check", size=18, aria_hidden="true"), meal["name"]),
        press("Undo made", "secondary", on_click=MealState.unmark_meal_made(meal["meal_id"]), disabled=MealState.busy),
        class_name="ns-meal-history-row",
    )


def meals() -> rx.Component:
    """Build the meal generation and completion-history page."""
    return page(
        workspace_header("Make something of what you have", "Meals",
                         "One recipe, built around your kitchen. Choose a meal type and see what comes together.",
                         "chef-hat", go("View inventory", "/inventory", "secondary")),
        rx.el.div(
            rx.el.div(
                rx.el.p("What are we making?", class_name="ns-kicker"),
                rx.el.h2("A little inspiration for your next meal."),
                rx.el.p("Suggestions use your current inventory and food preferences. Nutrition values are estimates."),
            ),
            rx.el.div(
                field("Meal type", rx.select(list(planner.MEAL_TYPES), value=MealState.meal_type,
                    on_change=MealState.choose_meal_type, disabled=MealState.busy, id="meal-type", aria_label="Meal type"), for_id="meal-type"),
                press("Generate recipe", on_click=MealState.generate, disabled=MealState.busy),
                class_name="ns-meal-generator-controls",
            ), class_name="ns-meal-generator",
        ),
        rx.cond(MealState.warning != "", rx.el.p(MealState.warning, class_name="ns-notice", role="alert")),
        rx.cond(MealState.error != "", rx.el.p(MealState.error, class_name="ns-error", role="alert")),
        rx.cond(MealState.status != "", rx.el.p(MealState.status, class_name="ns-status", role="status")),
        rx.cond(MealState.busy, rx.el.div(rx.el.span(class_name="ns-spinner", aria_hidden="true"), rx.el.span("Working..."), class_name="ns-loader", role="status")),
        rx.foreach(MealState.cards, meal_card),
        rx.cond((MealState.cards.length() == 0) & ~MealState.busy,
            rx.el.div(
                rx.el.span(rx.icon("cooking-pot", size=39, aria_hidden="true"), class_name="ns-meal-empty-icon"),
                rx.el.h2("Your next recipe starts on the shelf."),
                rx.el.p("Add a few foods to your inventory, choose a meal type, and generate a recipe to try."),
                go("Add ingredients", "/inventory", "secondary"), class_name="ns-meal-empty",
            )),
        rx.cond(MealState.notes != "", rx.el.p(MealState.notes, class_name="ns-callout ns-meal-notes")),
        rx.el.section(
            rx.el.div(
                rx.el.div(rx.el.p("Your kitchen journal", class_name="ns-kicker"), rx.el.h2("Made today", class_name="ns-card-title")),
                rx.el.span(MealState.history.length(), " recorded", class_name="ns-meal-count"),
                class_name="ns-panel-topline",
            ),
            rx.cond(MealState.history.length() > 0,
                rx.el.ul(rx.foreach(MealState.history, history_row), class_name="ns-made-meals"),
                rx.el.p("Meals you mark as made will appear here.", class_name="ns-hint")),
            class_name="ns-meal-history",
        ), current="meals", class_name="ns-workspace-page ns-meals-page",
    )
