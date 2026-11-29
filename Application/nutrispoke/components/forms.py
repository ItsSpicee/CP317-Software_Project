"""Shared buttons, links, and form controls."""

import reflex as rx


def go(label: str, href: str, kind: str = "ghost") -> rx.Component:
    return rx.link(
        label,
        href=href,
        class_name=f"ns-btn ns-btn-{kind}",
        underline="none",
    )


def press(label: str, kind: str = "primary", **props) -> rx.Component:
    return rx.button(
        label,
        class_name=f"ns-btn ns-btn-{kind}",
        size="3",
        **props,
    )


def actions(left: list[rx.Component], right: list[rx.Component]) -> rx.Component:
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
    return rx.input(
        size="3",
        variant="surface",
        width="100%",
        color_scheme="jade",
        **props,
    )


def menu(options: list[str], **props) -> rx.Component:
    return rx.select(
        options,
        size="3",
        variant="surface",
        width="100%",
        color_scheme="jade",
        **props,
    )
