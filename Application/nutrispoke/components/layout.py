"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      layout.py
Purpose:     Application shell, navigation, and introductory layout.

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

from .forms import go
from .nutrition import macro_donut, macro_legend_item
from .security import protect, lock_button, loading_screen


def page(*children, current: str = "", setup: bool = False, class_name: str = "",
         hide_when_complete: bool = False) -> rx.Component:
    """Wrap page content in the setup or main application shell.

    Args:
        current: Current page key or one-based setup-step number.
        setup: Whether to use the setup shell instead of the main navigation
            shell.
        class_name: CSS class names applied to the component.
        hide_when_complete: Hide the welcome page while its overview redirect is pending.
        *children: Page components placed inside the application shell.

    Returns:
        The assembled Reflex interface component.
    """
    from ..states.navigation import NavigationState

    footer = rx.el.footer(
        rx.el.p("Estimates from a fixed equation. They are not medical advice.", class_name="ns-foot"),
        class_name="ns-hub-footer",
    )
    if setup:
        shell = rx.el.div(
            rx.el.header(
                rx.el.div(
                    rx.el.span("NutriSpoke", class_name="ns-mark"),
                    rx.el.span("Bespoke Nutrition", class_name="ns-brand-tagline"),
                    class_name="ns-brand-lockup",
                ),
                lock_button(),
                class_name="ns-nav",
            ),
            rx.el.main(*children, class_name="ns-main"), footer, class_name="ns-page",
        )
        if hide_when_complete:
            shell = rx.cond(NavigationState.complete,
                            rx.el.div(class_name="ns-security-screen", aria_hidden="true"),
                            shell)
        return protect(shell)

    links = [
        ("Overview", "/overview", "overview", "layout-dashboard"),
        ("Profile", "/profile", "profile", "user-round"),
        ("Preferences", "/preferences", "preferences", "sliders-horizontal"),
        ("Targets", "/targets", "targets", "target"),
        ("Inventory", "/inventory", "inventory", "package"),
        ("Grocery", "/groceries", "groceries", "shopping-basket"),
        ("Meals", "/meals", "meals", "utensils"),
        ("Daily tracking", "/tracking", "tracking", "notebook-pen"),
        ("Progress", "/progress", "progress", "chart-no-axes-combined"),
        ("Settings", "/settings", "settings", "settings"),
    ]

    def navigation_links():
        """Build navigation links with the current page marked active.

        Returns:
            Navigation link components for the desktop and mobile menus.
        """
        return [
            rx.link(
                rx.el.span(rx.icon(icon, size=19, aria_hidden="true"),
                           class_name="ns-sidebar-icon", aria_hidden="true"),
                rx.el.span(label), href=href,
                class_name="ns-sidebar-link is-active" if key == current else "ns-sidebar-link",
                custom_attrs={"aria-current": "page"} if key == current else {}, underline="none",
            ) for label, href, key, icon in links
        ]

    sidebar = rx.el.aside(
        rx.el.div(
            rx.el.div(
                rx.link("NutriSpoke", href="/overview", class_name="ns-mark", underline="none"),
                rx.el.span("Bespoke Nutrition", class_name="ns-sidebar-tagline"),
                class_name="ns-sidebar-brand",
            ),
            rx.el.details(
                rx.el.summary(rx.icon("menu", size=19, aria_hidden="true"), rx.el.span("Menu")),
                rx.el.nav(*navigation_links(), aria_label="Mobile main menu", class_name="ns-mobile-links"),
                class_name="ns-mobile-menu", key=current,
            ), class_name="ns-sidebar-top",
        ),
        rx.el.p("YOUR MENU", class_name="ns-sidebar-caption"),
        rx.el.nav(*navigation_links(), aria_label="Main menu", class_name="ns-sidebar-links ns-desktop-menu"),
        rx.el.p("A little direction for every day.", class_name="ns-sidebar-note"),
        class_name="ns-sidebar",
    )
    return protect(rx.cond(
        NavigationState.complete,
        rx.el.div(sidebar, rx.el.div(
            rx.el.header(lock_button(), class_name="ns-security-bar"),
            rx.el.main(*children, class_name=f"ns-hub-main {class_name}".strip()), footer,
            class_name="ns-hub-content",
        ), class_name="ns-hub"),
        loading_screen(),
    ))


def workspace_header(eyebrow, title, description, icon: str, *buttons) -> rx.Component:
    """Build a page heading with an icon and optional action buttons.

    Args:
        eyebrow: Short introductory text above the page title.
        title: Heading displayed by the component.
        description: Supporting text beneath the heading.
        icon: Lucide icon name displayed by the component.
        *buttons: Optional action components displayed beside the page heading.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.header(
        rx.el.div(
            rx.el.span(rx.icon(icon, size=24, aria_hidden="true"), class_name="ns-workspace-symbol"),
            rx.el.div(
                rx.el.p(eyebrow, class_name="ns-kicker"),
                rx.el.h1(title, class_name="ns-title"),
                rx.el.p(description, class_name="ns-lede"),
                class_name="ns-workspace-heading-copy",
            ), class_name="ns-workspace-heading",
        ),
        rx.el.div(*buttons, class_name="ns-workspace-header-actions") if buttons else rx.fragment(),
        class_name="ns-workspace-header",
    )


def steps(current: int) -> rx.Component:
    """Build a three-step indicator showing completed and current steps.

    Args:
        current: Current page key or one-based setup-step number.

    Returns:
        The assembled Reflex interface component.
    """
    pips = []
    for number in (1, 2, 3):
        class_name = "ns-pip"
        if number < current:
            class_name += " is-done"
        elif number == current:
            class_name += " is-on"
        pips.append(rx.el.span(class_name=class_name))
    return rx.el.div(
        *pips,
        class_name="ns-steps",
        role="img",
        aria_label=f"Step {current} of 3",
    )


def setup_progress(current: int) -> rx.Component:
    """Build the labeled profile, preferences, and targets setup steps.

    Args:
        current: Current page key or one-based setup-step number.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.ol(
        *[
            rx.el.li(
                rx.el.span(
                    rx.icon("check", size=13) if number < current else str(number),
                    class_name="ns-setup-step-number", aria_hidden="true",
                ),
                rx.el.span(label),
                class_name="is-current" if number == current else "is-complete" if number < current else "",
                custom_attrs={"aria-current": "step"} if number == current else {},
            )
            for number, label in enumerate(("Profile", "Preferences", "Targets"), start=1)
        ],
        class_name="ns-setup-progress",
        aria_label=f"Setup, step {current} of 3",
    )


def home_splash() -> rx.Component:
    """Build the introductory hero with its setup actions and sample chart."""
    return rx.el.section(
        rx.el.div(
            rx.el.p("Your nutrition companion", class_name="ns-kicker ns-splash-brand"),
            rx.el.h1("Plan meals.", rx.el.br(), "See progress.", class_name="ns-display"),
            rx.el.p(
                "NutriSpoke brings your nutrition goals, groceries, and meals together. "
                "Get personalized targets, plan meals from the food you have, "
                "and follow your progress over time.",
                class_name="ns-lede",
            ),
            rx.el.div(
                go("Get Started", "/onboarding", "primary"),
                class_name="ns-hero-actions",
            ),
            rx.el.p("Start with your profile and food preferences.", class_name="ns-setup-note"),
            class_name="ns-splash-copy",
        ),
        rx.el.div(
            macro_donut(),
            rx.el.div(
                rx.el.ul(
                    macro_legend_item("Protein", "26%", "ns-p"),
                    macro_legend_item("Carbs", "44%", "ns-c"),
                    macro_legend_item("Fat", "30%", "ns-f"),
                    class_name="ns-pie-legend",
                ),
                rx.el.p(
                    rx.el.span(class_name="ns-swatch ns-fiber"),
                    "Fiber ",
                    rx.el.strong("30\u00a0g"),
                    " · selected target, not a calorie share",
                    class_name="ns-pie-fiber",
                ),
                rx.el.p("Example calorie split", class_name="ns-hint ns-pie-example"),
                class_name="ns-pie-side",
            ),
            class_name="ns-splash-visual",
        ),
        class_name="ns-splash",
        aria_label="Introducing NutriSpoke",
    )


def process(index: str, title: str, body: str) -> rx.Component:
    """Build one numbered explanation of the setup process.

    Args:
        index: Step number displayed beside the process explanation.
        title: Heading displayed by the component.
        body: Explanation displayed for the process step.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.el.li(
        rx.el.span(index, class_name="ns-index"),
        rx.el.h3(title),
        rx.el.p(body),
    )
