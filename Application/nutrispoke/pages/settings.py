"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      settings.py
Purpose:     Useful profile shortcuts and a clearly separated, explicit reset
             area.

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

from ..components.forms import press
from ..components.layout import page, workspace_header
from ..states.groceries import GroceryState
from ..states.meals import MealState
from ..states.navigation import NavigationState
from ..components.security import encryption_settings


def _shortcut(icon: str, title: str, description: str, href: str) -> rx.Component:
    """Build a settings shortcut to a related application page.

    Args:
        icon: Lucide icon name displayed by the component.
        title: Heading displayed by the component.
        description: Supporting text beneath the heading.
        href: Destination route or URL.

    Returns:
        The assembled Reflex interface component.
    """
    return rx.link(
        rx.el.span(rx.icon(icon, size=22, aria_hidden="true"), class_name="ns-settings-shortcut-icon"),
        rx.el.div(rx.el.h2(title), rx.el.p(description)),
        rx.icon("chevron-right", size=17, aria_hidden="true"),
        href=href, underline="none", class_name="ns-settings-shortcut",
    )


def settings() -> rx.Component:
    """Build the settings page with profile links and reset confirmation."""
    busy = GroceryState.busy | MealState.busy
    return page(
        workspace_header("A little housekeeping", "Settings",
                         "Keep your details current, revisit your preferences, or choose a fresh start.", "settings-2"),
        rx.el.div(
            _shortcut("user-round", "Your profile", "Update measurements and everyday activity.", "/profile"),
            _shortcut("sliders-horizontal", "Food preferences", "Review goals, eating styles, and allergies.", "/preferences"),
            _shortcut("target", "Daily targets", "See the numbers behind your plan.", "/targets"),
            class_name="ns-settings-shortcuts",
        ),
        encryption_settings(),
        rx.el.section(
            rx.el.span(rx.icon("hard-drive", size=24, aria_hidden="true"), class_name="ns-settings-storage-icon"),
            rx.el.div(rx.el.h2("Ready for your next visit."),
                      rx.el.p("Your profile and records are saved between visits. Resetting removes the saved plan and history.")),
            class_name="ns-settings-storage",
        ),
        rx.el.section(
            rx.el.div(
                rx.el.span(rx.icon("rotate-ccw", size=22, aria_hidden="true"), class_name="ns-reset-icon"),
                rx.el.div(rx.el.p("A fresh start", class_name="ns-kicker"), rx.el.h2("Reset saved data")),
                class_name="ns-reset-heading",
            ),
            rx.el.p("Delete your saved profile, preferences, weight and target history, grocery purchases and plans, inventory, meal history, and encryption settings. Then return to the intro page with encryption disabled.", class_name="ns-reset-description"),
            rx.cond(busy, rx.el.p("Wait for grocery or meal generation to finish before resetting.", class_name="ns-hint")),
            rx.cond(
                NavigationState.reset_confirmation,
                rx.el.div(
                    rx.el.strong("Delete all saved data?"),
                    rx.el.p("This cannot be undone."),
                    rx.el.div(
                        press("Keep my data", "secondary", on_click=NavigationState.cancel_reset),
                        press("Delete data and restart", on_click=NavigationState.reset_profile, disabled=busy),
                        class_name="ns-actions-group",
                    ), class_name="ns-danger-confirm", role="alert",
                ),
                press("Reset saved data", "secondary", on_click=NavigationState.ask_reset, disabled=busy),
            ),
            rx.cond(NavigationState.reset_error != "", rx.el.p(NavigationState.reset_error, class_name="ns-error", role="alert")),
            class_name="ns-settings-reset",
        ), current="settings", class_name="ns-workspace-page ns-settings-page",
    )
