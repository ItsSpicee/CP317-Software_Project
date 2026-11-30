"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      forms.py
Purpose:     Shared buttons, links, and form controls.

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


def go(label: str, href: str, kind: str = "ghost") -> rx.Component:
    """Build a navigation link styled as an application button.

    Args:
        label: Visible label for the component or operation.
        href: Destination route or URL.
        kind: Visual button variant or error category.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.link(
        label,
        href=href,
        class_name=f"ns-btn ns-btn-{kind}",
        underline="none",
    )


def press(label: str, kind: str = "primary", **props) -> rx.Component:
    """Build an application button with the requested visual style.

    Args:
        label: Visible label for the component or operation.
        kind: Visual button variant or error category.
        **props: Additional properties passed to the underlying Reflex
            component.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.button(
        label,
        class_name=f"ns-btn ns-btn-{kind}",
        size="3",
        **props,
    )


def actions(left: list[rx.Component], right: list[rx.Component]) -> rx.Component:
    """Arrange left and right groups of form actions.

    Args:
        left: Action components displayed in the left group.
        right: Action components displayed in the right group.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.div(
        rx.el.div(*left, class_name="ns-actions-group"),
        rx.el.div(*right, class_name="ns-actions-group"),
        class_name="ns-actions",
    )


def field(
    label: str,
    control: rx.Component,
    hint: str = "",
    for_id: str = "",
    class_name: str = "",
    error="",
) -> rx.Component:
    """Wrap a control with its label, hint, and validation message.

    Args:
        label: Visible label for the component or operation.
        control: Input component associated with the field label.
        hint: Supporting guidance displayed with the field or progress
            indicator.
        for_id: ID of the input associated with the field label.
        class_name: CSS class names applied to the component.
        error: Validation message; an empty value allows the normal hint to
            appear.

    Returns:
        The assembled Reflex interface component.
    """
    label_props: dict = {"class_name": "ns-label"}
    if for_id:
        label_props["html_for"] = for_id
    children: list[rx.Component] = [
        rx.el.label(label, **label_props),
        control,
    ]
    children.append(
        rx.cond(
            error != "",
            rx.fragment(),
            rx.cond(
                hint == "",
                rx.fragment(),
                rx.el.p(hint, class_name="ns-hint"),
            ),
        )
    )
    children.append(
        rx.cond(
            error != "",
            rx.el.p(error, class_name="ns-error", role="alert"),
            rx.fragment(),
        )
    )
    classes = "ns-field" if not class_name else f"ns-field {class_name}"
    return rx.el.div(*children, class_name=classes)


def entry(**props) -> rx.Component:
    """Build a text input with shared application styling.

    Args:
        **props: Additional properties passed to the underlying Reflex
            component.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.input(
        size="3",
        variant="surface",
        width="100%",
        color_scheme="jade",
        **props,
    )


def menu(options: list[str], **props) -> rx.Component:
    """Build a select menu with shared application styling.

    Args:
        options: Allowed option labels shown in the control.
        **props: Additional properties passed to the underlying Reflex
            component.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.select(
        options,
        size="3",
        variant="surface",
        width="100%",
        color_scheme="jade",
        **props,
    )
