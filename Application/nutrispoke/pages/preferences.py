"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      preferences.py
Purpose:     Visual preferences setup and editing, using goal tiles and food
             selections.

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

from ..backend.preferences_data import DIETS, FOOD_ALLERGIES, RELIGIOUS_RESTRICTIONS
from ..components.forms import actions, entry, field, go, press
from ..components.layout import page, setup_progress
from ..states.preferences import PreferencesState

GOAL_CHOICES = (
    ("Maintenance", "Keep your baseline", "equal"),
    ("Weight Gain", "Add 200 kcal", "trending-up"),
    ("Weight Loss", "Subtract 200 kcal", "trending-down"),
)
DIET_ICONS = {"Vegetarian": "leaf", "Vegan": "sprout", "Keto": "droplets",
              "Gluten Free": "wheat-off", "Carnivore": "beef", "Animal Based": "utensils"}


def _goal_tile(value: str, copy: str, icon: str) -> rx.Component:
    """Build a selectable calorie-goal tile.

    Args:
        value: Value to validate, format, or assign.
        copy: Supporting text displayed with the heading or option.
        icon: Lucide icon name displayed by the component.

    Returns:
        The assembled Reflex interface component.
    """
    selected = PreferencesState.current_goal == value
    return rx.el.button(
        rx.el.span(rx.icon(icon, size=20, aria_hidden="true"), class_name="ns-pref-goal-icon"),
        rx.el.span(rx.el.strong(value), rx.el.span(copy, class_name="ns-pref-goal-detail"), class_name="ns-pref-goal-copy"),
        rx.el.span(rx.cond(selected, rx.icon("check", size=15, aria_hidden="true")), class_name="ns-pref-goal-check"),
        type="button", on_click=PreferencesState.set_current_goal(value), aria_pressed=selected,
        class_name=rx.cond(selected, "ns-pref-goal is-selected", "ns-pref-goal"),
    )


def _diet_tile(diet: str) -> rx.Component:
    """Build a selectable dietary-pattern tile.

    Args:
        diet: Supported dietary-pattern label.

    Returns:
        The assembled Reflex interface component.
    """
    selected = PreferencesState.diet_types.contains(diet)
    return rx.el.button(
        rx.icon(DIET_ICONS[diet], size=21, aria_hidden="true"),
        rx.el.span(diet),
        rx.el.span(rx.cond(selected, rx.icon("check", size=14, aria_hidden="true")), class_name="ns-pref-tile-check"),
        type="button", aria_pressed=selected,
        on_click=PreferencesState.toggle_diet(diet, ~selected),
        class_name=rx.cond(selected, "ns-pref-diet is-selected", "ns-pref-diet"),
    )


def _food_chip(label: str, selected, handler, tone: str = "green") -> rx.Component:
    """Build a selectable food-preference chip.

    Args:
        label: Visible label for the component or operation.
        selected: Boolean or reactive value indicating whether the option is
            selected.
        handler: Event handler invoked when the selection changes.
        tone: Color variant used to style the preference chip.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.button(
        rx.cond(selected,
                rx.icon("check", size=14, aria_hidden="true"),
                rx.icon("plus", size=14, aria_hidden="true")),
        rx.el.span(label), type="button", aria_pressed=selected,
        on_click=handler(label, ~selected),
        class_name=rx.cond(selected, f"ns-pref-chip ns-pref-chip-{tone} is-selected", f"ns-pref-chip ns-pref-chip-{tone}"),
    )


def _selection_heading(title: str, copy: str, count) -> rx.Component:
    """Build a preference-section heading and selection count.

    Args:
        title: Heading displayed by the component.
        copy: Supporting text displayed with the heading or option.
        count: Number of selected options displayed beside the heading.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.div(
        rx.el.div(rx.el.h3(title), rx.el.p(copy)),
        rx.el.span(count, " selected", class_name="ns-pref-selection-count"),
        class_name="ns-pref-selection-heading",
    )


def personalize(edit: bool = False) -> rx.Component:
    """Build the dietary preferences setup or editing page.

    Args:
        edit: Whether to show the existing-user view instead of the setup flow.

    Returns:
        The assembled Reflex interface component.
    """
    return page(
        rx.el.div(
            *([] if edit else [setup_progress(2)]),
            rx.el.header(
                rx.el.p("Your preferences" if edit else "Step 2 of 3", class_name="ns-kicker"),
                rx.el.h1("Make it your kind of food.", class_name="ns-title"),
                rx.el.p(
                    "Set a direction, choose the foods that suit you, and fine-tune your daily targets.",
                    class_name="ns-lede",
                ), class_name="ns-pref-header",
            ),
            rx.form(
                rx.cond(PreferencesState.save_error != "", rx.el.p(PreferencesState.save_error, class_name="ns-error", role="alert")),
                rx.el.section(
                    rx.el.div(
                        rx.el.h2("Choose your direction", class_name="ns-pref-section-title"),
                        rx.el.span("You can change this later", class_name="ns-pref-soft-label"),
                        class_name="ns-pref-section-top",
                    ),
                    rx.el.input(type="hidden", name="current_goal", value=PreferencesState.current_goal),
                    rx.el.div(
                        *[_goal_tile(value, copy, icon) for value, copy, icon in GOAL_CHOICES],
                        class_name="ns-pref-goal-grid", role="group", aria_label="Nutrition goal",
                    ),
                    rx.el.p(
                        rx.cond(
                            PreferencesState.calories != "",
                            "Your calorie target below takes priority over these adjustments.",
                            "Adjustments use your estimated maintenance calories. Leave the calorie field blank to use this estimate.",
                        ), class_name="ns-pref-goal-note",
                    ),
                    rx.cond(PreferencesState.goal_error != "", rx.el.p(PreferencesState.goal_error, class_name="ns-error", role="alert")),
                    class_name="ns-pref-direction",
                ),
                rx.el.div(
                    rx.el.section(
                        rx.el.div(rx.icon("sliders-horizontal", size=18, aria_hidden="true"), rx.el.h2("Fine-tune your targets"), class_name="ns-pref-panel-heading"),
                        field(
                            "Daily calories",
                            rx.el.div(
                                entry(name="calories", id="calories", type="number", min=0, max=10000, step=1,
                                      value=PreferencesState.calories, on_change=PreferencesState.set_calories,
                                      input_mode="numeric", placeholder="Use my estimate",
                                      aria_invalid=PreferencesState.calories_error != ""),
                                rx.el.span("kcal / day", class_name="ns-pref-calorie-unit"),
                                class_name="ns-pref-calorie-input",
                            ),
                            "Optional. Enter 0-10,000 kcal to replace the estimate.",
                            for_id="calories", error=PreferencesState.calories_error,
                        ),
                        rx.el.div(
                            rx.el.div(
                                rx.el.label("Muscle Gain", html_for="muscle_gain"),
                                rx.el.p("A modest protein boost within your calorie goal."),
                            ),
                            rx.switch(id="muscle_gain", checked=PreferencesState.muscle_gain,
                                      on_change=PreferencesState.set_muscle_gain),
                            class_name=rx.cond(PreferencesState.muscle_gain, "ns-pref-muscle is-on", "ns-pref-muscle"),
                        ), class_name="ns-pref-calorie-panel",
                    ),
                    rx.el.section(
                        rx.el.div(rx.icon("wheat", size=18, aria_hidden="true"), rx.el.h2("Your daily fiber target"), class_name="ns-pref-panel-heading"),
                        rx.el.div(
                            rx.el.span(PreferencesState.fiber_label, class_name="ns-pref-fiber-number"),
                            rx.el.span("g / day", class_name="ns-pref-fiber-unit"),
                            class_name="ns-pref-fiber-value", aria_live="off",
                        ),
                        rx.slider(id="fiber", name="fiber", value=[PreferencesState.fiber], min=0, max=100,
                                  step=1, color_scheme="jade", on_change=PreferencesState.set_fiber,
                                  aria_label="Daily fiber target in grams"),
                        rx.el.div(rx.el.span("0 g"), rx.el.span("100 g"), class_name="ns-pref-slider-scale", aria_hidden="true"),
                        rx.el.p("Choose the amount that fits your plan. Fiber is set by you, rather than estimated from your profile.", class_name="ns-pref-fiber-copy"),
                        class_name="ns-pref-fiber-panel",
                    ), class_name="ns-pref-tuning",
                ),
                rx.el.section(
                    rx.el.div(
                        rx.el.div(
                            rx.el.p("Personalize your plate", class_name="ns-kicker"),
                            rx.el.h2("Food that fits your life.", class_name="ns-pref-section-title"),
                        ),
                        rx.el.span("Choose any that apply", class_name="ns-pref-soft-label"),
                        class_name="ns-pref-section-top",
                    ),
                    rx.el.div(
                        _selection_heading("Eating styles", "Select the ways you like to eat.", PreferencesState.diet_types.length()),
                        rx.el.div(*[_diet_tile(diet) for diet in DIETS], class_name="ns-pref-diet-grid", role="group", aria_label="Diet types"),
                        class_name="ns-pref-selection-group",
                    ),
                    rx.el.div(
                        _selection_heading("Allergies", "Select the ingredients your plan should avoid.", PreferencesState.allergies.length()),
                        rx.el.div(*[
                            _food_chip(allergy, PreferencesState.allergies.contains(allergy), PreferencesState.toggle_allergy, "warm")
                            for allergy in FOOD_ALLERGIES
                        ], class_name="ns-pref-chip-list", role="group", aria_label="Food allergies"),
                        class_name="ns-pref-selection-group",
                    ),
                    rx.el.div(
                        _selection_heading("Religious food practices", "Choose the food practices you follow.", PreferencesState.religious_restrictions.length()),
                        rx.el.div(*[
                            _food_chip(option, PreferencesState.religious_restrictions.contains(option), PreferencesState.toggle_religious_restriction)
                            for option in RELIGIOUS_RESTRICTIONS
                        ], class_name="ns-pref-chip-list", role="group", aria_label="Religious food practices"),
                        rx.el.p("Check product labels and certification where required.", class_name="ns-hint"),
                        class_name="ns-pref-selection-group",
                    ), class_name="ns-pref-food-section",
                ),
                rx.el.div(
                    rx.el.p("Keep the defaults if you're unsure. You can update your preferences later.", class_name="ns-pref-footer-copy"),
                    actions([go("Cancel", "/overview")], [press("Save changes", type="submit")])
                    if edit else actions([go("Back", "/onboarding")], [press("Skip for now", "secondary", type="submit"), press("View targets", type="submit")]),
                    class_name="ns-pref-footer",
                ),
                on_submit=PreferencesState.submit, no_validate=True, class_name="ns-pref-form",
            ),
            class_name="ns-sheet ns-preferences-page",
        ), current="preferences", setup=not edit,
    )
