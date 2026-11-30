"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      nutrition.py
Purpose:     Reusable nutrition charts, labels, and summaries.

Description:
    Provides shared interface components for use across the website.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
"""

import reflex as rx


def energy_bar(protein, carbs, fat) -> rx.Component:
    """Build a stacked bar showing macro shares of daily energy.

    Args:
        protein: CSS percentage width for the protein segment.
        carbs: CSS percentage width for the carbohydrate segment.
        fat: CSS percentage width for the fat segment.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.div(
        rx.el.div(class_name="ns-seg ns-p", style={"width": protein}),
        rx.el.div(class_name="ns-seg ns-c", style={"width": carbs}),
        rx.el.div(class_name="ns-seg ns-f", style={"width": fat}),
        class_name="ns-bar",
        role="img",
        aria_label="Share of calories from protein, carbohydrates, and fat",
    )


def macro_line(name, value, note, swatch: str) -> rx.Component:
    """Build a nutrient summary row with a color swatch and note.

    Args:
        name: Name displayed or matched by this operation.
        value: Value to validate, format, or assign.
        note: Supporting text describing the nutrient amount.
        swatch: CSS class identifying the nutrient color.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.div(
        rx.el.span(class_name=f"ns-swatch {swatch}"),
        rx.el.div(
            rx.el.span(name, class_name="ns-macro-name"),
            rx.el.span(note, class_name="ns-macro-note"),
            class_name="ns-macro-copy",
        ),
        rx.el.span(value, class_name="ns-macro-value"),
        class_name="ns-macro",
    )


def illustration(state) -> rx.Component:
    """Build a daily-target preview using live profile-derived values.

    Args:
        state: Reflex state exposing the target or intake display values.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.aside(
        rx.el.div(
            rx.el.p("Your targets", class_name="ns-preview-kicker"),
            rx.el.p("Today", class_name="ns-preview-note"),
            class_name="ns-preview-top",
        ),
        rx.el.p(state.calories, class_name="ns-preview-number"),
        rx.el.p("kcal / day", class_name="ns-unit-label"),
        energy_bar(state.protein_width, state.carbs_width, state.fat_width),
        rx.el.div(
            macro_line("Protein", state.protein, state.protein_note, "ns-p"),
            macro_line("Carbohydrates", state.carbs, state.carbs_note, "ns-c"),
            macro_line("Fat", state.fat, state.fat_note, "ns-f"),
            macro_line("Fiber", state.fiber, "Selected", "ns-fiber"),
            class_name="ns-macro-list",
        ),
        class_name="ns-preview",
        aria_label="Your daily calorie and macro targets",
    )


def macro_donut() -> rx.Component:
    """Build an example donut with 26% protein, 44% carbs, and 30% fat.

    Segment geometry (dasharray / offset / draw) lives in CSS so motions stay
    consistent and Reflex emotion styles do not fight the chart.
    """
    segments = (
        ("p", "Protein", "26%", "M 86 50 A 36 36 0 0 1 47.74 85.93"),
        ("c", "Carbs", "44%", "M 47.74 85.93 A 36 36 0 0 1 38.88 15.76"),
        ("f", "Fat", "30%", "M 38.88 15.76 A 36 36 0 0 1 86 50"),
    )
    return rx.el.div(
        rx.el.svg(
            rx.el.circle(cx="50", cy="50", r="36", class_name="ns-donut-track"),
            *[
                rx.el.g(
                    rx.el.circle(cx="50", cy="50", r="36", class_name=f"ns-donut-seg ns-donut-{key}"),
                    # A real arc gives each slice its own hit area. Dashed full
                    # circles otherwise intercept pointer events in their gaps.
                    rx.el.path(d=arc, class_name="ns-donut-hit"),
                    class_name=f"ns-donut-part ns-donut-part-{key}",
                    tab_index=0, role="img", aria_label=f"{label}: {share} of example calories",
                ) for key, label, share, arc in segments
            ],
            view_box="0 0 100 100",
            class_name="ns-donut-svg",
            role="group",
            aria_label="Example calorie share: protein 26 percent, carbohydrates 44 percent, fat 30 percent",
        ),
        rx.el.div(
            rx.el.div(
                rx.el.span("kcal", class_name="ns-donut-unit"),
                rx.el.span("share", class_name="ns-donut-label"),
                class_name="ns-donut-readout ns-donut-default",
            ),
            *[
                rx.el.div(
                    rx.el.span(share, class_name="ns-donut-unit"),
                    rx.el.span(label, class_name="ns-donut-label"),
                    class_name=f"ns-donut-readout ns-donut-detail ns-donut-detail-{key}",
                ) for key, label, share, _arc in segments
            ],
            class_name="ns-donut-center",
            aria_hidden="true",
        ),
        class_name="ns-donut",
    )


def macro_legend_item(name: str, value: str, swatch: str) -> rx.Component:
    """Build a color-coded macro legend entry.

    Args:
        name: Name displayed or matched by this operation.
        value: Value to validate, format, or assign.
        swatch: CSS class identifying the nutrient color.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.li(
        rx.el.span(class_name=f"ns-swatch {swatch}"),
        rx.el.span(name, class_name="ns-pie-name"),
        rx.el.span(value, class_name="ns-pie-value"),
        class_name=f"ns-pie-item {swatch}-legend",
    )


def intake_ring(
    label: str,
    swatch: str,
    progress,
    figure,
    left,
) -> rx.Component:
    """Build a circular macro-intake progress card.

    Args:
        label: Visible label for the component or operation.
        swatch: CSS class identifying the nutrient color.
        progress: String or reactive value representing the ring fill ratio
            from 0 to 1.
        figure: Formatted intake or intake-to-goal value displayed in the
            chart.
        left: Formatted amount remaining to reach the nutrient goal.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.article(
        rx.el.div(
            rx.el.svg(
                rx.el.circle(cx="50", cy="50", r="36", class_name="ns-ring-track"),
                rx.el.circle(
                    cx="50",
                    cy="50",
                    r="36",
                    class_name=f"ns-ring-fill {swatch}",
                    style={"--ring-p": progress},
                ),
                view_box="0 0 100 100",
                class_name="ns-ring-svg",
                role="img",
                aria_label=label + " intake versus goal",
            ),
            class_name="ns-ring",
        ),
        rx.el.p(label, class_name="ns-ring-name"),
        rx.el.p(figure, class_name="ns-ring-figure"),
        rx.el.p(left, class_name="ns-ring-left"),
        class_name="ns-ring-card",
    )


def intake_pie(
    label: str,
    swatch: str,
    progress,
    figure,
    left,
) -> rx.Component:
    """Build a donut card comparing macro intake with its goal.

    Args:
        label: Visible label for the component or operation.
        swatch: CSS class identifying the nutrient color.
        progress: String or reactive value representing the ring fill ratio
            from 0 to 1.
        figure: Formatted intake or intake-to-goal value displayed in the
            chart.
        left: Formatted amount remaining to reach the nutrient goal.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.article(
        rx.el.div(
            rx.el.svg(
                rx.el.circle(cx="50", cy="50", r="36", class_name="ns-flat-track"),
                rx.el.circle(
                    cx="50",
                    cy="50",
                    r="36",
                    class_name=f"ns-flat-fill {swatch}",
                    style={"--ring-p": progress},
                ),
                rx.el.g(
                    # Arrowhead only, sitting on the ring and pointing clockwise.
                    rx.el.polygon(
                        points="80.2,45.5 91.8,45.5 86,58",
                        class_name=f"ns-flat-tip-head {swatch}",
                    ),
                    class_name="ns-flat-tip",
                    style={"--ring-p": progress},
                ),
                view_box="0 0 100 100",
                class_name="ns-flat-svg",
                role="img",
                aria_label=label + " intake versus goal chart",
            ),
            rx.el.div(
                rx.el.span(figure, class_name="ns-flat-center-figure"),
                class_name="ns-flat-center",
                aria_hidden="true",
            ),
            class_name="ns-flat",
            style={"--ring-p": progress},
        ),
        rx.el.p(label, class_name="ns-flat-name"),
        rx.el.p(left, class_name="ns-flat-left"),
        class_name="ns-flat-card", tab_index=0,
        aria_label=label + ": " + figure + "; " + left,
    )


def intake_pie_row(state, class_name: str = "ns-intake-grid") -> rx.Component:
    """Build intake donut cards for protein, carbs, fat, and fiber.

    Args:
        state: Reflex state exposing the target or intake display values.
        class_name: CSS class names applied to the component.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.div(
        intake_pie(
            "Protein",
            "ns-p",
            state.protein_progress,
            state.protein_figure,
            state.protein_left,
        ),
        intake_pie(
            "Carbs",
            "ns-c",
            state.carbs_progress,
            state.carbs_figure,
            state.carbs_left,
        ),
        intake_pie(
            "Fat",
            "ns-f",
            state.fat_progress,
            state.fat_figure,
            state.fat_left,
        ),
        intake_pie(
            "Fiber",
            "ns-fiber",
            state.fiber_progress,
            state.fiber_figure,
            state.fiber_left,
        ),
        class_name=class_name,
    )


def intake_vs_goal(state) -> rx.Component:
    """Build the home-page section comparing intake with daily goals.

    Args:
        state: Reflex state exposing the target or intake display values.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.section(
        rx.el.div(
            rx.el.p("Today", class_name="ns-kicker"),
            rx.el.h2("Intake vs goal", class_name="ns-intake-title"),
            rx.el.p(
                "Daily targets from your profile; intake from meals you have selected.",
                class_name="ns-lede ns-lede-tight",
            ),
            class_name="ns-intake-intro",
        ),
        intake_pie_row(state),
        class_name="ns-intake ns-intake-bottom",
        aria_label="Macro intake versus daily goals",
    )


def protein_track(
    label: str,
    intake,
    goal,
    left,
    width,
    hint: str,
) -> rx.Component:
    """Build a protein progress bar with intake and remaining amounts.

    Args:
        label: Visible label for the component or operation.
        intake: Consumed nutrient amount used for the comparison.
        goal: Target amount in the same units as intake.
        left: Formatted amount remaining to reach the nutrient goal.
        width: CSS percentage width used to fill the progress bar.
        hint: Supporting guidance displayed with the field or progress
            indicator.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.article(
        rx.el.p(label, class_name="ns-protein-label"),
        rx.el.div(
            rx.el.span(intake, class_name="ns-protein-intake"),
            rx.el.span("of ", goal, class_name="ns-protein-goal"),
            class_name="ns-protein-figures",
        ),
        rx.el.div(
            rx.el.div(
                class_name="ns-protein-fill",
                style={"width": width},
            ),
            class_name="ns-protein-bar",
            role="img",
            aria_label=label + " protein progress",
        ),
        rx.el.p(
            rx.el.span("Left ", class_name="ns-protein-left-label"),
            rx.el.span(left, class_name="ns-protein-left-value"),
            class_name="ns-protein-left",
        ),
        rx.el.p(hint, class_name="ns-protein-hint"),
        class_name="ns-protein-card",
    )


def protein_progress(state) -> rx.Component:
    """Build daily and weekly protein progress cards.

    Args:
        state: Reflex state exposing the target or intake display values.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.section(
        rx.el.div(
            rx.el.p("Protein", class_name="ns-kicker"),
            rx.el.h2("Intake vs goal", class_name="ns-protein-title"),
            rx.el.p(
                "From your daily target and meals you have selected.",
                class_name="ns-lede ns-lede-tight",
            ),
            class_name="ns-protein-intro",
        ),
        rx.el.div(
            protein_track(
                "Today",
                state.daily_intake,
                state.daily_goal,
                state.daily_left,
                state.daily_width,
                "Daily protein target from your profile.",
            ),
            protein_track(
                "This week",
                state.weekly_intake,
                state.weekly_goal,
                state.weekly_left,
                state.weekly_width,
                "Weekly goal is seven times your daily target.",
            ),
            class_name="ns-protein-grid",
        ),
        class_name="ns-protein",
        aria_label="Protein progress for today and this week",
    )


def nut_chip(swatch: str, prefix: str, value) -> rx.Component:
    """Build a compact nutrient label with a color swatch.

    Args:
        swatch: CSS class identifying the nutrient color.
        prefix: Introductory text displayed before the amount or status.
        value: Value to validate, format, or assign.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.span(
        rx.el.span(class_name=f"ns-swatch {swatch}"),
        rx.el.span(prefix, class_name="ns-nut-prefix"),
        rx.el.span(value, class_name="ns-nut-value"),
        class_name="ns-nut-chip",
    )
