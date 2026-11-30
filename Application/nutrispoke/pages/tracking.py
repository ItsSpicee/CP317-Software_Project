"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      tracking.py
Purpose:     Detailed daily tracker, extending the overview's macro rings.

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

from ..components.forms import entry, field, go, press
from ..components.layout import page, workspace_header
from ..components.nutrition import intake_pie_row
from ..components.tables import report_table
from ..states.tracking import DailyTrackingState, LABELS


def daily_tracking() -> rx.Component:
    """Build the daily meal log and nutrition-to-target comparison page."""
    state = DailyTrackingState
    return page(
        workspace_header("One day, a clearer picture", "Daily tracking",
                         "Open a day in your food journal. See meals made, nutrition totals, and the targets saved for that date.",
                         "notebook-pen", go("View trends", "/progress", "secondary")),
        rx.el.div(
            rx.form(
                field("Date", entry(id="tracking-day", name="day", type="date", default_value=state.day,
                                    max=state.latest_day, required=True, key=state.day), for_id="tracking-day"),
                press("View day", type="submit"), on_submit=state.choose_day, class_name="ns-tracking-date",
            ),
            press("Today", "secondary", on_click=state.show_today),
            rx.el.span(rx.icon("calendar-days", size=16, aria_hidden="true"), "Browse your recorded days", class_name="ns-tracking-toolbar-note"),
            class_name="ns-tracking-controls",
        ),
        rx.cond(state.error != "", rx.el.p(state.error, role="alert", class_name="ns-error")),
        rx.cond(state.error == "", rx.fragment(
            rx.el.section(
                rx.el.div(rx.el.p("Daily nutrition", class_name="ns-kicker"),
                          rx.el.span(rx.icon("calendar-days", size=15, aria_hidden="true"), state.day, class_name="ns-journal-date"),
                          class_name="ns-panel-topline"),
                rx.el.p(state.calorie_left, class_name="ns-overview-calories"),
                rx.el.p(state.calorie_figure, class_name="ns-unit-label"),
                rx.cond(state.has_target, intake_pie_row(state, "ns-intake-grid ns-home-charts-grid")),
                rx.el.p("Totals count full recipes marked as made, not portions eaten. Nutrition values are estimates.", class_name="ns-hint"),
                class_name="ns-overview-card ns-overview-hero ns-home-charts ns-daily-summary",
            ),
            rx.el.section(
                rx.el.h2("Nutrition vs targets", class_name="ns-card-title"),
                rx.el.p("Compared with the last target saved on or before this date. Changes within a day use that day's latest target.", class_name="ns-hint"),
                report_table(["Nutrient", "From meals made", "Dated target", "Remaining / over", "% of target"], state.comparisons,
                    lambda row: rx.el.tr(*[rx.el.td(row[key]) for key in ("name", "amount", "goal", "difference", "percent")])),
                class_name="ns-overview-card ns-overview-progress ns-daily-comparison",
            ),
            rx.el.section(
                rx.el.h2("Meals made", class_name="ns-card-title"),
                rx.cond(state.meal_rows.length() > 0,
                    report_table(["Meal", "kcal", "Protein (g)", "Carbs (g)", "Fat (g)", "Fiber (g)"], state.meal_rows,
                        lambda row: rx.el.tr(*[rx.el.td(row[key]) for key in ("name", *LABELS.keys())])),
                    rx.el.p("No meals recorded for this day. Mark a recipe as made on the Meals page to add it here.", class_name="ns-overview-copy")),
                go("Open meals", "/meals", "secondary"), class_name="ns-overview-card ns-overview-progress ns-daily-meals",
            ),
        )), current="tracking", class_name="ns-workspace-page ns-journal-page",
    )
