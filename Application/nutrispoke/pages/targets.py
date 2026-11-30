"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      targets.py
Purpose:     Expressive target reveal with a live macro wheel and local
             interactions.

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

from ..components.forms import actions, go, press
from ..components.layout import page, setup_progress
from ..states.navigation import NavigationState
from ..states.targets import TargetState

MACROS = (
    ("protein", "Protein", "beef", "A share of your daily energy"),
    ("carbs", "Carbs", "wheat", "A share of your daily energy"),
    ("fat", "Fat", "droplets", "A share of your daily energy"),
    ("fiber", "Fiber", "leaf", "Your separate daily target"),
)


def _wheel_arc(segment):
    """Build an SVG macro segment with its interactive label.

    Args:
        segment: Macro segment data containing its SVG path and display labels.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.cond(
        segment["path"] != "",
        rx.el.g(
            rx.el.path(d=segment["path"], path_length=100, class_name="ns-target-arc"),
            rx.el.path(d=segment["path"], class_name="ns-target-arc-hit"),
            class_name="ns-target-arc-group ns-target-arc-" + segment["key"],
            custom_attrs={"data-target-macro": segment["key"]},
            tab_index=0, role="img", aria_label=segment["label"] + ": " + segment["share"] + " of calories",
        ),
    )


def _wheel() -> rx.Component:
    """Build the live calorie-share wheel and central readout."""
    return rx.el.div(
        rx.el.div(
            rx.el.svg(
                rx.el.circle(cx="50", cy="50", r="47", class_name="ns-target-orbit"),
                rx.el.circle(cx="50", cy="50", r="36", class_name="ns-target-wheel-track"),
                rx.foreach(TargetState.wheel_segments, _wheel_arc),
                view_box="0 0 100 100", role="group", aria_label="Your target calorie split",
                class_name="ns-target-wheel-svg",
            ),
            rx.el.div(
                rx.el.div(
                    rx.icon("sparkles", size=19, aria_hidden="true"),
                    rx.el.span(rx.cond(TargetState.has_energy, "Your mix", "No calorie split")),
                    rx.el.small("DAILY TARGETS"),
                    class_name="ns-target-wheel-readout ns-target-wheel-default",
                ),
                *[
                    rx.el.div(
                        rx.el.strong(getattr(TargetState, key)), rx.el.span(label),
                        rx.el.small(getattr(TargetState, key + "_note") if key != "fiber" else "Separate target"),
                        class_name=f"ns-target-wheel-readout ns-target-wheel-readout-{key}",
                    ) for key, label, _icon, _copy in MACROS
                ],
                class_name="ns-target-wheel-center", aria_hidden="true",
            ),
            class_name="ns-target-wheel",
        ),
        rx.el.p("Explore a segment or a nutrient card.", class_name="ns-target-wheel-hint"),
        class_name="ns-target-wheel-wrap",
    )


def _macro_card(key: str, label: str, icon: str, copy: str) -> rx.Component:
    """Build a daily nutrient target card.

    Args:
        key: Field containing the record identifier.
        label: Visible label for the component or operation.
        icon: Lucide icon name displayed by the component.
        copy: Supporting text displayed with the heading or option.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.article(
        rx.el.div(
            rx.el.span(rx.icon(icon, size=20, aria_hidden="true"), class_name="ns-target-card-icon"),
            rx.el.span(label, class_name="ns-target-card-label"),
            rx.icon("move-up-right", size=15, class_name="ns-target-card-arrow", aria_hidden="true"),
            class_name="ns-target-card-top",
        ),
        rx.el.p(getattr(TargetState, key), class_name="ns-target-card-value"),
        rx.el.p(getattr(TargetState, key + "_note") if key != "fiber" else "Your fiber target", class_name="ns-target-card-share"),
        rx.el.div(
            rx.el.span(class_name="ns-target-card-bar-fill", style={"width": getattr(TargetState, key + "_width")}),
            class_name="ns-target-card-bar", aria_hidden="true",
        ) if key != "fiber" else rx.el.div(
            rx.icon("check", size=13, aria_hidden="true"), rx.el.span("Separate from calorie share"), class_name="ns-target-fiber-badge",
        ),
        rx.el.p(copy, class_name="ns-target-card-copy"),
        class_name=f"ns-target-card ns-target-card-{key}",
        custom_attrs={"data-target-macro": key}, tab_index=0,
        aria_label=label + " target: " + getattr(TargetState, key),
    )


def targets(edit: bool = True) -> rx.Component:
    """Build the target reveal for setup or an existing profile.

    Args:
        edit: Whether to show the existing-user view instead of the setup flow.

    Returns:
        The assembled Reflex interface component.
    """
    return page(
        rx.el.div(
            *([] if edit else [setup_progress(3)]),
            rx.el.header(
                rx.el.p("Your daily plan" if edit else "Step 3 of 3 - Ready when you are", class_name="ns-kicker"),
                rx.el.h1("Your targets, brought to life.", class_name="ns-title"),
                rx.el.p("Daily energy, your macro split, and a separate fiber target. A starting point built around your profile.", class_name="ns-lede"),
                class_name="ns-target-header",
            ),
            rx.el.section(
                rx.el.div(
                    rx.el.p(TargetState.calorie_copy, class_name="ns-target-energy-label"),
                    rx.el.p(
                        rx.el.span(TargetState.calories, class_name="ns-target-count-fallback"),
                        rx.el.span(class_name="ns-target-count-output", aria_hidden="true"),
                        class_name="ns-target-calorie-counter",
                        custom_attrs={"data-count-target": TargetState.calories},
                    ),
                    rx.el.p("kilocalories per day", class_name="ns-target-energy-unit"),
                    rx.el.div(
                        rx.cond(TargetState.detail_line != "", rx.el.span(rx.icon("target", size=14, aria_hidden="true"), TargetState.detail_line, class_name="ns-target-context-chip")),
                        rx.cond(TargetState.profile_line != "", rx.el.span(rx.icon("user-round", size=14, aria_hidden="true"), TargetState.profile_line, class_name="ns-target-context-chip")),
                        class_name="ns-target-context",
                    ),
                    class_name="ns-target-energy",
                ),
                _wheel(), class_name="ns-target-hero", aria_label="Your calorie and macro targets",
            ),
            rx.el.div(
                rx.el.h2("A closer look at your day", class_name="ns-target-section-title"),
                rx.el.span("Hover or focus to explore", class_name="ns-target-explore-hint"),
                class_name="ns-target-section-top",
            ),
            rx.el.div(*[_macro_card(*macro) for macro in MACROS], class_name="ns-target-cards"),
            rx.el.div(
                rx.el.span(rx.icon("compass", size=21, aria_hidden="true"), class_name="ns-target-plan-icon"),
                rx.el.div(rx.el.h2("How your plan comes together"), rx.el.p(TargetState.goal_description)),
                class_name="ns-target-explanation",
            ),
            rx.el.div(
                actions(
                    [go("Edit preferences", "/preferences")] if edit else [go("Back", "/personalize")],
                    [go("Open overview", "/overview", "primary")] if edit else [press("Open my overview", on_click=NavigationState.finish)],
                ), class_name="ns-target-footer",
            ),
            class_name="ns-sheet ns-targets-page",
        ), current="targets", setup=not edit,
    )
