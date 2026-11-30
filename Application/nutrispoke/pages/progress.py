"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      progress.py
Purpose:     A calm trend explorer with real dated nutrition, weight, and
             purchase data.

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
from ..components.tables import report_table
from ..states.tracking import ProgressState, METRICS

METRIC_ICONS = {"calories": "flame", "protein": "beef", "carbs": "wheat", "fat": "droplets", "fiber": "leaf", "weight": "scale"}


def progress() -> rx.Component:
    """Build the historical nutrition, weight, and purchase explorer."""
    state = ProgressState
    return page(
        workspace_header("Patterns, at your own pace", "Progress",
                         "See your recorded days in context. Explore nutrition against dated targets, or follow your weight over time.",
                         "chart-no-axes-combined", go("Open daily tracking", "/tracking", "secondary")),
        rx.el.div(
            rx.el.span(rx.icon("calendar-range", size=17, aria_hidden="true"), "A window into your habits", class_name="ns-progress-window-label"),
            rx.el.div(*[
                rx.el.button(label, type="button", on_click=state.choose_span(value), aria_pressed=state.span == value,
                    class_name=rx.cond(state.span == value, "ns-filter-button is-active", "ns-filter-button"))
                for value, label in (("7", "7 days"), ("30", "30 days"), ("90", "90 days"))
            ], class_name="ns-filter-group ns-progress-range", role="group", aria_label="Time span ending today"),
            class_name="ns-progress-window",
        ),
        rx.cond(state.error != "", rx.el.p(state.error, class_name="ns-error", role="alert")),
        rx.cond(state.error == "", rx.fragment(
            rx.el.section(
                rx.el.div(*[
                    rx.el.button(rx.icon(METRIC_ICONS[key], size=16, aria_hidden="true"), label,
                        type="button", on_click=state.choose_nutrient(key), aria_pressed=state.nutrient == key,
                        class_name=rx.cond(state.nutrient == key, "ns-metric-tab is-active", "ns-metric-tab"))
                    for key, label in METRICS.items()
                ], class_name="ns-progress-metrics", role="group", aria_label="Nutrition metric"),
                rx.el.div(
                    rx.el.div(rx.el.p("Your selected measure", class_name="ns-kicker"), rx.el.h2(state.metric_label, class_name="ns-card-title")),
                    rx.el.span(state.metric_unit, class_name="ns-progress-unit"), class_name="ns-progress-chart-heading",
                ),
                rx.el.div(
                    rx.el.div(rx.el.p(rx.cond(state.nutrient == "weight", "Average recorded weight", "Daily average - recorded days"), class_name="ns-hint"), rx.el.strong(state.average), class_name="ns-progress-stat-primary"),
                    rx.el.div(rx.el.p(rx.cond(state.nutrient == "weight", "Change in this period", "Today's target"), class_name="ns-hint"), rx.el.strong(state.target)),
                    class_name="ns-progress-stats",
                ),
                rx.el.p(state.summary, class_name="ns-meta"),
                rx.el.div(
                    rx.recharts.composed_chart(
                        rx.recharts.cartesian_grid(stroke_dasharray="3 5", vertical=False, stroke="#e5e1e9"),
                        rx.recharts.x_axis(data_key="date", min_tick_gap=32, tick_line=False, axis_line=False, font_size=11),
                        rx.recharts.y_axis(width=52, tick_line=False, axis_line=False, font_size=11),
                        rx.recharts.graphing_tooltip(), rx.recharts.legend(),
                        rx.cond(state.nutrient == "weight",
                            rx.recharts.line(data_key="Recorded", name="Recorded weight", stroke=state.metric_color, stroke_width=2,
                                dot=True, connect_nulls=True, unit="kg", is_animation_active=False),
                            rx.recharts.bar(data_key="Recorded", name="From meals made", fill=state.metric_color,
                                radius=4, unit=state.metric_unit, is_animation_active=False)),
                        rx.cond(state.nutrient != "weight",
                            rx.recharts.line(data_key="Target", name="Target that day", stroke="#a45c48", stroke_dasharray="6 4",
                                type_="stepAfter", dot=False, unit=state.metric_unit, is_animation_active=False)),
                        data=state.chart, width="100%", height=310,
                    ), class_name="ns-progress-plot", role="region", aria_label=state.metric_label + " over the last " + state.span + " days",
                ),
                rx.cond(~state.has_meals, rx.el.div(
                    rx.icon("chart-no-axes-combined", size=22, aria_hidden="true"),
                    rx.el.p(rx.cond(state.nutrient == "weight", "No weight measurements in this period. Save a weight in Profile to start tracking.",
                                   "No meals recorded in this period. Mark a meal as made to start seeing your trends.")),
                    class_name="ns-progress-empty",
                )),
                rx.el.details(
                    rx.el.summary(rx.icon("info", size=15, aria_hidden="true"), "About these numbers"),
                    rx.el.p(rx.cond(state.nutrient == "weight",
                        "Points are weights saved in Profile, in kg. The latest measurement each day is shown; lines connect measurements. Blank weights are not estimated.",
                        "Bars count full recipes marked as made, not portions eaten. Gaps mean no meal records; averages use recorded days only. The dashed line uses dated targets, carried forward until the next change. Dates before the first target snapshot have no target line.")),
                    class_name="ns-chart-notes",
                ),
                rx.cond(state.nutrient == "weight", go("Record a weight in Profile", "/profile", "secondary")),
                class_name="ns-overview-card ns-progress-chart-card", style={"--metric-color": state.metric_color},
            ),
            rx.el.section(
                rx.el.div(
                    rx.el.div(rx.el.p("Beyond the plate", class_name="ns-kicker"), rx.el.h2("Your shopping journal", class_name="ns-card-title")),
                    go("Open groceries", "/groceries", "secondary"), class_name="ns-panel-topline",
                ),
                rx.el.p(state.purchase_summary, class_name="ns-meta"),
                rx.el.p("Purchase dates, items, and weights. Prices are not recorded, so monetary spending totals are unavailable.", class_name="ns-hint"),
                rx.cond(state.purchase_rows.length() > 0,
                    report_table(["Date", "Items", "Weight", "Groceries"], state.purchase_rows,
                        lambda row: rx.el.tr(*[rx.el.td(row[key]) for key in ("date", "items", "quantity", "names")])),
                    rx.el.div(rx.icon("shopping-basket", size=26, aria_hidden="true"),
                              rx.el.p("No purchases recorded in this period. Lists you mark as purchased will appear here."),
                              class_name="ns-shopping-empty")),
                class_name="ns-overview-card ns-overview-progress ns-purchase-journal",
            ),
        )), current="progress", class_name="ns-workspace-page ns-trends-page",
    )
