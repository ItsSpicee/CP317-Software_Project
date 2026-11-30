"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      profile.py
Purpose:     Profile setup and editing, with grouped fields and optional
             guidance.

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

from ..components.forms import actions, entry, field, go, menu, press
from ..components.layout import page, setup_progress
from ..states.profile import ProfileState, SEX, ACTIVITY_LEVELS, HEIGHT_UNITS, WEIGHT_UNITS


def _unit_toggle(options, value, handler, name: str) -> rx.Component:
    """Build unit-selection buttons and the submitted hidden field.

    Args:
        options: Allowed option labels shown in the control.
        value: Value to validate, format, or assign.
        handler: Event handler invoked when the selection changes.
        name: Name displayed or matched by this operation.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.div(
        rx.el.input(type="hidden", name=name, value=value),
        *[
            rx.el.button(
                option, type="button", on_click=handler(option),
                aria_pressed=value == option,
                class_name=rx.cond(value == option, "ns-unit-option is-selected", "ns-unit-option"),
            ) for option in options
        ],
        class_name="ns-profile-unit-toggle", role="group",
        aria_label=name.replace("_", " "),
    )


def _section_heading(icon: str, title: str) -> rx.Component:
    """Build a profile-section heading with an icon.

    Args:
        icon: Lucide icon name displayed by the component.
        title: Heading displayed by the component.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.legend(
        rx.icon(icon, size=17, aria_hidden="true"), rx.el.span(title),
        class_name="ns-profile-section-heading",
    )


def _explanation(icon: str, title: str, copy: str) -> rx.Component:
    """Build a profile guidance block with an icon.

    Args:
        icon: Lucide icon name displayed by the component.
        title: Heading displayed by the component.
        copy: Supporting text displayed with the heading or option.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.li(
        rx.el.span(rx.icon(icon, size=19, aria_hidden="true"), class_name="ns-profile-note-icon"),
        rx.el.div(rx.el.h3(title), rx.el.p(copy)),
    )


def onboarding(edit: bool = False) -> rx.Component:
    """Build the profile setup or editing page.

    Args:
        edit: Whether to show the existing-user view instead of the setup flow.

    Returns:
        The assembled Reflex interface component.
    """
    return page(
        rx.el.div(
            *([] if edit else [setup_progress(1)]),
            rx.el.header(
                rx.el.p("Your profile" if edit else "Step 1 of 3", class_name="ns-kicker"),
                rx.el.h1("Your profile" if edit else "Let's start with you.", class_name="ns-title"),
                rx.el.p(
                    "Keep your details current. Weight updates are saved to your progress history."
                    if edit else
                    "A few details help us estimate your daily calorie and nutrient targets.",
                    class_name="ns-lede",
                ), class_name="ns-profile-header",
            ),
            rx.el.div(
                rx.form(
                    rx.el.div(
                        rx.el.span("Make it yours", class_name="ns-profile-card-label"),
                        rx.el.span("All fields optional", class_name="ns-profile-optional"),
                        class_name="ns-profile-card-top",
                    ),
                    rx.cond(ProfileState.save_error != "", rx.el.p(ProfileState.save_error, class_name="ns-error", role="alert")),
                    rx.el.fieldset(
                        _section_heading("user-round", "The basics"),
                        field(
                            "Name",
                            entry(name="name", id="name", value=ProfileState.name,
                                  on_change=ProfileState.set_name, placeholder="What should we call you?",
                                  autocomplete="name", max_length=40,
                                  aria_invalid=ProfileState.name_error != ""),
                            "Used to greet you on your overview.", for_id="name", error=ProfileState.name_error,
                        ),
                        rx.el.div(
                            field(
                                "Age",
                                entry(name="age", id="age", type="number", min=13, max=120, step=1,
                                      value=ProfileState.age, on_change=ProfileState.set_age,
                                      input_mode="numeric", placeholder="Years",
                                      aria_invalid=ProfileState.age_error != ""),
                                "13-120 years.", for_id="age", error=ProfileState.age_error,
                            ),
                            field(
                                "Sex",
                                menu(SEX, name="sex", id="sex", value=ProfileState.sex,
                                     on_change=ProfileState.set_sex, placeholder="Select or leave blank",
                                     aria_invalid=ProfileState.sex_error != ""),
                                "Used in the calorie estimate.", for_id="sex", error=ProfileState.sex_error,
                            ), class_name="ns-row",
                        ), class_name="ns-profile-section",
                    ),
                    rx.el.fieldset(
                        _section_heading("ruler", "Your measurements"),
                        rx.el.p("Choose the units you're comfortable with. Values convert when you switch.", class_name="ns-hint"),
                        rx.el.div(
                            field(
                                "Height",
                                rx.el.div(
                                    entry(name="height", id="height", type="number",
                                          min=rx.cond(ProfileState.height_unit == "in", 35.4, 90),
                                          max=rx.cond(ProfileState.height_unit == "in", 98.4, 250), step="any",
                                          value=ProfileState.height, on_change=ProfileState.set_height,
                                          input_mode="decimal", placeholder="Height",
                                          aria_invalid=ProfileState.height_error != ""),
                                    _unit_toggle(HEIGHT_UNITS, ProfileState.height_unit, ProfileState.set_height_unit, "height_unit"),
                                    class_name="ns-profile-measure",
                                ),
                                rx.cond(ProfileState.height_unit == "in", "35.4-98.4 in", "90-250 cm"),
                                for_id="height", error=ProfileState.height_error,
                            ),
                            field(
                                "Weight",
                                rx.el.div(
                                    entry(name="weight", id="weight", type="number",
                                          min=rx.cond(ProfileState.weight_unit == "lb", 66.1, 30),
                                          max=rx.cond(ProfileState.weight_unit == "lb", 661.4, 300), step="any",
                                          value=ProfileState.weight, on_change=ProfileState.set_weight,
                                          input_mode="decimal", placeholder="Weight",
                                          aria_invalid=ProfileState.weight_error != ""),
                                    _unit_toggle(WEIGHT_UNITS, ProfileState.weight_unit, ProfileState.set_weight_unit, "weight_unit"),
                                    class_name="ns-profile-measure",
                                ),
                                rx.cond(ProfileState.weight_unit == "lb", "66.1-661.4 lb", "30-300 kg"),
                                for_id="weight", error=ProfileState.weight_error,
                            ), class_name="ns-row",
                        ), class_name="ns-profile-section",
                    ),
                    rx.el.fieldset(
                        _section_heading("footprints", "Your everyday activity"),
                        field(
                            "Activity level",
                            menu(ACTIVITY_LEVELS, name="activity_level", id="activity_level",
                                 value=ProfileState.activity_level, on_change=ProfileState.set_activity_level,
                                 aria_invalid=ProfileState.activity_error != ""),
                            rx.match(
                                ProfileState.activity_level,
                                ("None", "Mostly seated, with little day-to-day movement."),
                                ("Low", "Light movement or occasional exercise."),
                                ("Medium", "Regular exercise and a moderately active routine."),
                                ("High", "Frequent exercise or an active daily routine."),
                                ("Extreme", "Very intensive exercise or physically demanding days."),
                                "Choose what best describes your usual routine.",
                            ),
                            for_id="activity_level", error=ProfileState.activity_error,
                        ), class_name="ns-profile-section ns-profile-activity",
                    ),
                    rx.el.div(
                        actions([go("Cancel", "/overview")], [press("Save changes", type="submit")])
                        if edit else actions(
                            [go("Back", "/")],
                            [press("Skip for now", "secondary", type="submit"), press("Continue", type="submit")],
                        ),
                        *([] if edit else [rx.el.p("Next: food preferences and goals", class_name="ns-profile-next")]),
                        class_name="ns-profile-form-footer",
                    ),
                    on_submit=ProfileState.submit, no_validate=True,
                    class_name="ns-profile-card",
                ),
                rx.el.aside(
                    rx.el.p("Why we ask", class_name="ns-kicker"),
                    rx.el.h2("A starting point that fits you.", class_name="ns-profile-aside-title"),
                    rx.el.p("Your details give your plan a useful foundation. You can update them at any time.", class_name="ns-profile-aside-copy"),
                    rx.el.ul(
                        _explanation("target", "Daily targets", "Age, size, and activity help estimate your calories and macros."),
                        _explanation("utensils", "Your kind of meals", "Your food preferences help shape grocery lists and meal suggestions."),
                        _explanation("chart-no-axes-combined", "Progress over time", "Weight updates become dated measurements you can revisit in Progress."),
                        class_name="ns-profile-explanations",
                    ),
                    rx.el.p("Prefer to leave something out? Blank fields use default values for the estimate.", class_name="ns-profile-default-note"),
                    class_name="ns-profile-aside", aria_label="How your profile helps",
                ),
                class_name="ns-profile-layout",
            ),
            class_name="ns-sheet ns-profile-page",
        ), current="profile", setup=not edit,
    )
